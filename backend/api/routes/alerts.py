"""End-of-day alerts: "tell me each evening when this saved rule changes
position on any stock in this watchlist" (alerts.py does the checking).

`alerts/{id}` holds `{uid, rule_id, watchlist_id, active, token, createdAt,
updatedAt, lastRun, lastBars}`. `token` is a random id used only by the
email's "stop this alert" link, which works without signing in. At most
MAX_ALERTS per user. Listing filters on uid only, so no composite index is
needed; the evening run filters on `active` only.

Part of the user's data: exported and deleted with the account (account.py),
and removed with the rule or list it points at.
"""

import html
import os
import uuid
from datetime import datetime, timezone
from typing import Optional

from fastapi import APIRouter, Header, HTTPException
from fastapi.responses import HTMLResponse
from google.cloud.firestore_v1.base_query import FieldFilter
from pydantic import BaseModel, Field

from api import core
from api.core import inject_user
from api.routes import saved_rules, watchlists

router = APIRouter()

COLLECTION = "alerts"
MAX_ALERTS = 10
FIELDS = ("id", "rule_id", "watchlist_id", "active", "createdAt", "updatedAt", "lastRun")


def emails_on() -> bool:
    """Whether the evening run emails (set with the job's SMTP settings)."""
    return os.environ.get("ALERT_EMAILS", "off").lower() == "on"


class AlertIn(BaseModel):
    rule_id: str = Field(..., min_length=1, max_length=64)
    watchlist_id: str = Field(..., min_length=1, max_length=64)


class AlertPatch(BaseModel):
    active: bool


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _mine(db, uid: str) -> list[dict]:
    q = db.collection(COLLECTION).where(filter=FieldFilter("uid", "==", uid))
    out = [{"id": s.id, **(s.to_dict() or {})} for s in q.stream()]
    out.sort(key=lambda a: a.get("createdAt") or "", reverse=True)
    return out


def _public(a: dict, rules: dict, lists: dict) -> dict:
    out = {k: a[k] for k in FIELDS if k in a}
    out["rule_name"] = rules.get(a.get("rule_id"), "")
    out["watchlist_name"] = lists.get(a.get("watchlist_id"), "")
    return out


def _names(db, uid: str) -> tuple[dict, dict]:
    rules = {r["id"]: r["name"] for r in saved_rules._mine(db, uid)}
    lists = {w["id"]: w["name"] for w in watchlists._mine(db, uid)}
    return rules, lists


def _owned(db, uid: str, alert_id: str):
    ref = db.collection(COLLECTION).document(alert_id)
    snap = ref.get()
    if not snap.exists or (snap.to_dict() or {}).get("uid") != uid:
        raise HTTPException(status_code=404, detail="Alert not found")
    return ref, snap.to_dict()


def remove_for(db, uid: str, *, rule_id: str | None = None, watchlist_id: str | None = None) -> None:
    """Delete the user's alerts on a rule or list that is being deleted."""
    for a in _mine(db, uid):
        if (rule_id and a.get("rule_id") == rule_id) or (watchlist_id and a.get("watchlist_id") == watchlist_id):
            db.collection(COLLECTION).document(a["id"]).delete()


@router.get("/alerts")
def list_alerts(authorization: Optional[str] = Header(None)):
    user = inject_user(authorization)
    db = core.get_db()
    rules, lists = _names(db, user["uid"])
    return {
        "alerts": [_public(a, rules, lists) for a in _mine(db, user["uid"])],
        "max": MAX_ALERTS,
        "emails": emails_on(),
    }


@router.post("/alerts", status_code=201)
def save_alert(body: AlertIn, authorization: Optional[str] = Header(None)):
    user = inject_user(authorization)
    db = core.get_db()
    uid = user["uid"]
    # Both must be the caller's own; anyone else's reads as missing (404).
    _, rule = saved_rules._owned(db, uid, body.rule_id)
    _, wl = watchlists.owned(db, uid, body.watchlist_id)
    existing = _mine(db, uid)
    if any(a.get("rule_id") == body.rule_id and a.get("watchlist_id") == body.watchlist_id for a in existing):
        raise HTTPException(status_code=409, detail=f"You already have this alert: “{rule['name']}” on “{wl['name']}”.")
    if len(existing) >= MAX_ALERTS:
        raise HTTPException(status_code=400, detail=f"You can keep up to {MAX_ALERTS} alerts. Delete one to add another.")
    alert_id, now = uuid.uuid4().hex, _now()
    doc = {
        "uid": uid, "rule_id": body.rule_id, "watchlist_id": body.watchlist_id, "active": True,
        "token": uuid.uuid4().hex, "createdAt": now, "updatedAt": now,
    }
    db.collection(COLLECTION).document(alert_id).set(doc)
    return _public({"id": alert_id, **doc}, {body.rule_id: rule["name"]}, {body.watchlist_id: wl["name"]})


@router.patch("/alerts/{alert_id}")
def update_alert(alert_id: str, body: AlertPatch, authorization: Optional[str] = Header(None)):
    user = inject_user(authorization)
    db = core.get_db()
    ref, current = _owned(db, user["uid"], alert_id)
    changes = {"active": body.active, "updatedAt": _now()}
    ref.set(changes, merge=True)
    rules, lists = _names(db, user["uid"])
    return _public({"id": alert_id, **current, **changes}, rules, lists)


@router.delete("/alerts/{alert_id}", status_code=204)
def delete_alert(alert_id: str, authorization: Optional[str] = Header(None)):
    user = inject_user(authorization)
    db = core.get_db()
    ref, _ = _owned(db, user["uid"], alert_id)
    ref.delete()


# ------------------------------------------------- the email's "stop" link
#
# No sign-in: the link has to work from any mail app. The token is 128 random
# bits and only switches one alert off. Opening the link shows a button rather
# than acting, because mail scanners open links; the button (and a mail app's
# own one-click unsubscribe, RFC 8058) sends the POST.

_PAGE = """<!doctype html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><meta name="robots" content="noindex">
<title>Finertia alert</title><style>body{{font:16px/1.5 system-ui,sans-serif;max-width:32rem;margin:4rem auto;
padding:0 1rem;color:#222;background:#fbfaf7}}button{{font:inherit;padding:.5rem 1rem;border:1px solid #222;
border-radius:6px;background:#fff;cursor:pointer}}a{{color:#2b4c7e}}</style></head><body>{body}</body></html>"""


def _alert_by_token(token: str):
    if not (8 <= len(token) <= 64) or not token.isalnum():
        return None
    q = core.get_db().collection(COLLECTION).where(filter=FieldFilter("token", "==", token))
    snaps = list(q.limit(1).stream())
    return snaps[0] if snaps else None


@router.get("/alerts/off/{token}", response_class=HTMLResponse)
def alert_off_page(token: str):
    snap = _alert_by_token(token)
    if snap is None:
        body = "<h1>Alert not found</h1><p>It may already be deleted.</p>"
    elif not (snap.to_dict() or {}).get("active"):
        body = "<h1>This alert is off</h1><p>No more emails for it.</p>"
    else:
        body = (
            "<h1>Stop this alert?</h1><p>You will get no more emails for it. You can turn it back on from the "
            f'<a href="/scan">Scan page</a>.</p><form method="post" action="/api/v1/alerts/off/{html.escape(token)}">'
            "<button type=\"submit\">Stop the alert</button></form>"
        )
    return HTMLResponse(_PAGE.format(body=body))


@router.post("/alerts/off/{token}", response_class=HTMLResponse)
def alert_off(token: str):
    snap = _alert_by_token(token)
    if snap is None:
        return HTMLResponse(_PAGE.format(body="<h1>Alert not found</h1><p>It may already be deleted.</p>"), status_code=404)
    core.get_db().collection(COLLECTION).document(snap.id).set({"active": False, "updatedAt": _now()}, merge=True)
    return HTMLResponse(_PAGE.format(
        body='<h1>Alert stopped</h1><p>No more emails for it. Turn it back on from the <a href="/scan">Scan page</a>.</p>'
    ))
