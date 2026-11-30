"""Watchlists: a user's own named lists of stocks, to re-scan in one click.

`watchlists/{id}` holds `{uid, name, tickers, createdAt, updatedAt}`. A list
holds only stocks the nightly load stores (the tracked indexes, universes/),
so scanning one never calls Yahoo and never skips a stock for missing
prices. At most MAX_LISTS per user and MAX_TICKERS per list: a scan of a full
list costs a tenth of an S&P 500 scan. Listing filters on uid only and sorts
in Python, so no composite index is needed.

Part of the user's data: exported and deleted with the account (account.py).
"""

import uuid
from datetime import datetime, timezone
from typing import Optional

from fastapi import APIRouter, Header, HTTPException
from google.cloud.firestore_v1.base_query import FieldFilter
from pydantic import BaseModel, Field, field_validator

from api import core
from api.core import inject_user
from schemas import MAX_TICKER_LEN, TICKER_PUNCTUATION
import universes

router = APIRouter()

COLLECTION = "watchlists"
MAX_LISTS = 20
MAX_TICKERS = 50
FIELDS = ("id", "name", "tickers", "createdAt", "updatedAt")


def _clean_name(v: str) -> str:
    v = " ".join(v.split())
    if not v:
        raise ValueError("Give the list a name.")
    return v


def _clean_tickers(v: list[str]) -> list[str]:
    """Upper-cased, duplicates dropped (first kept), and every one tracked."""
    cleaned = list(dict.fromkeys(t.strip().upper() for t in v if t and t.strip()))
    if not cleaned:
        raise ValueError("Add at least one stock.")
    if len(cleaned) > MAX_TICKERS:
        raise ValueError(f"A list holds up to {MAX_TICKERS} stocks.")
    bad = [t for t in cleaned if len(t) > MAX_TICKER_LEN or not all(c.isalnum() or c in TICKER_PUNCTUATION for c in t)]
    if bad:
        raise ValueError(f"Not a ticker: {', '.join(bad)}.")
    unknown = [t for t in cleaned if not universes.is_tracked(t)]
    if unknown:
        named = ", ".join(
            f"{t} (did you mean {t}.NS?)" if universes.is_tracked(f"{t}.NS") else t for t in unknown
        )
        raise ValueError(
            f"Not in the tracked indexes: {named}. A list holds stocks from the S&P 500, "
            "Nasdaq-100, Nifty 50 and Nifty Next 50, whose prices are stored each night."
        )
    return cleaned


class WatchlistIn(BaseModel):
    name: str = Field(..., min_length=1, max_length=60)
    # The cap is checked after duplicates are dropped, in _clean_tickers.
    tickers: list[str] = Field(..., min_length=1, max_length=200)

    @field_validator("name")
    @classmethod
    def _name(cls, v: str) -> str:
        return _clean_name(v)

    @field_validator("tickers")
    @classmethod
    def _tickers(cls, v: list[str]) -> list[str]:
        return _clean_tickers(v)


class WatchlistPatch(BaseModel):
    name: Optional[str] = Field(None, min_length=1, max_length=60)
    tickers: Optional[list[str]] = Field(None, min_length=1, max_length=200)

    @field_validator("name")
    @classmethod
    def _name(cls, v):
        return None if v is None else _clean_name(v)

    @field_validator("tickers")
    @classmethod
    def _tickers(cls, v):
        return None if v is None else _clean_tickers(v)


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _mine(db, uid: str) -> list[dict]:
    q = db.collection(COLLECTION).where(filter=FieldFilter("uid", "==", uid))
    out = [{"id": s.id, **(s.to_dict() or {})} for s in q.stream()]
    out.sort(key=lambda w: w.get("updatedAt") or "", reverse=True)
    return [{k: w[k] for k in FIELDS if k in w} for w in out]


def owned(db, uid: str, watchlist_id: str) -> tuple:
    """(reference, document) of the caller's own list; anyone else's is a 404."""
    ref = db.collection(COLLECTION).document(watchlist_id)
    snap = ref.get()
    # Someone else's list reads as missing, not forbidden: an id says nothing.
    if not snap.exists or (snap.to_dict() or {}).get("uid") != uid:
        raise HTTPException(status_code=404, detail="Watchlist not found")
    return ref, snap.to_dict()


def _taken(db, uid: str, name: str) -> bool:
    return any(w["name"].lower() == name.lower() for w in _mine(db, uid))


@router.get("/watchlists")
def list_watchlists(authorization: Optional[str] = Header(None)):
    user = inject_user(authorization)
    return {"watchlists": _mine(core.get_db(), user["uid"]), "max": MAX_LISTS, "max_tickers": MAX_TICKERS}


@router.post("/watchlists", status_code=201)
def save_watchlist(body: WatchlistIn, authorization: Optional[str] = Header(None)):
    user = inject_user(authorization)
    db = core.get_db()
    existing = _mine(db, user["uid"])
    if any(w["name"].lower() == body.name.lower() for w in existing):
        raise HTTPException(status_code=409, detail=f"You already have a list called “{body.name}”.")
    if len(existing) >= MAX_LISTS:
        raise HTTPException(
            status_code=400,
            detail=f"You can keep up to {MAX_LISTS} lists. Delete one to save another.",
        )
    watchlist_id = uuid.uuid4().hex
    now = _now()
    doc = {"uid": user["uid"], "name": body.name, "tickers": body.tickers, "createdAt": now, "updatedAt": now}
    db.collection(COLLECTION).document(watchlist_id).set(doc)
    return {"id": watchlist_id, **{k: doc[k] for k in FIELDS[1:]}}


@router.patch("/watchlists/{watchlist_id}")
def update_watchlist(watchlist_id: str, body: WatchlistPatch, authorization: Optional[str] = Header(None)):
    user = inject_user(authorization)
    db = core.get_db()
    ref, current = owned(db, user["uid"], watchlist_id)
    changes = {k: v for k, v in body.model_dump().items() if v is not None}
    if "name" in changes and changes["name"].lower() != current["name"].lower():
        if _taken(db, user["uid"], changes["name"]):
            raise HTTPException(status_code=409, detail=f"You already have a list called “{changes['name']}”.")
    changes["updatedAt"] = _now()
    ref.set(changes, merge=True)
    merged = {**current, **changes}
    return {"id": watchlist_id, **{k: merged[k] for k in FIELDS[1:]}}


@router.delete("/watchlists/{watchlist_id}", status_code=204)
def delete_watchlist(watchlist_id: str, authorization: Optional[str] = Header(None)):
    user = inject_user(authorization)
    db = core.get_db()
    ref, _ = owned(db, user["uid"], watchlist_id)
    from api.routes import alerts  # noqa: PLC0415 — alerts imports this module

    alerts.remove_for(db, user["uid"], watchlist_id=watchlist_id)
    ref.delete()
