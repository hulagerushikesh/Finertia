"""End-of-day alerts: after the nightly price load, check each saved rule on
each of the user's chosen watchlists and say where it changed position.

    python -m alerts                 # the evening run (nightly_prices calls it)
    python -m alerts --dry-run       # work it out, write and send nothing
    python -m alerts --test-to ADDR  # one sample email, to check sending

An alert is `alerts/{id}`: `{uid, rule_id, watchlist_id, active, token,
createdAt, updatedAt, lastRun, lastBars}` (api/routes/alerts.py). Each run:

1. For every active alert, read its rule and its list. A rule or list that is
   gone takes the alert with it.
2. Read each stock's closes from the price store only — the list holds
   tracked stocks, so the nightly load has just written them; this never
   calls Yahoo.
3. Run the rule (rules.rule_state) and compare its state at the last two
   closes. A change is an event: "entry" when it goes from flat to a
   position, "exit" when it goes back to flat. A rule that stays in, or stays
   out, says nothing — the alert is about changes, not about conditions that
   have been true for weeks.
4. Report an event once: only for a close newer than the one last checked
   for that stock (`lastBars`), and only when that close is recent (a stock
   that stopped trading says nothing).
5. Save the result on the alert, so the Scan page shows it, and send each
   user one email for all their alerts when sending is set up and their
   address is verified.

Every word of the email is about what the user's own rule did on past
prices. It never says buy, sell, or what a price will do: Finertia gives no
advice and is not registered with SEBI or as an investment adviser
(planning/PRODUCT-PLAN.md section 6).

Sending is plain SMTP, so any provider works. It is off until
ALERT_SMTP_URL (smtps://user:password@host:465 or smtp://…:587 for
STARTTLS) and ALERT_FROM are set; until then the results are saved and shown
on the site, and nothing is emailed.
"""

from __future__ import annotations

import argparse
import json
import logging
import os
import smtplib
import ssl
import sys
from collections import defaultdict
from datetime import date, datetime, timedelta, timezone
from email.message import EmailMessage
from typing import Callable
from urllib.parse import unquote, urlparse

import pandas as pd

import data
from rules import RuleError, rule_state

log = logging.getLogger("finertia.alerts")

COLLECTION = "alerts"
SITE = os.environ.get("PUBLIC_SITE_URL", "https://finertia.hulage.in").rstrip("/")
# Enough history for any rule's warm-up (rules.MAX_WINDOW is 400 bars) and for
# its state to settle; the state machine depends on where it starts only until
# the first exit.
HISTORY_YEARS = 5
# A last close older than this many days is not "today's" (a holiday is at most
# a long weekend; a stock that stopped trading never is).
FRESH_DAYS = 4
# Replies go to the support inbox, never to the sending address (which
# receives nothing).
REPLY_TO = os.environ.get("ALERT_REPLY_TO", "support@hulage.in")
# At most this many emails a run, which bounds what sending can cost
# (planning/ALERT-EMAILS.md). Anyone over the cap still sees the result on
# the site.
MAX_EMAILS = int(os.environ.get("ALERT_MAX_EMAILS", "90"))

NOT_ADVICE = (
    "These are facts about past prices, worked out by the rule you wrote. They are not advice, "
    "a tip or a recommendation to buy or sell anything, and say nothing about what prices will do "
    "next. Finertia is a free personal project, not registered with SEBI or as an investment adviser."
)


# ---------------------------------------------------------------- the check


def event(close: pd.Series, rule: dict) -> dict | None:
    """The rule's change of position at the last close, or None.

    {"kind": "entry" | "exit", "date": "YYYY-MM-DD", "close": float}.
    """
    close = close.dropna()
    if len(close) < 2:
        return None
    state = rule_state(close, rule)
    before, now = float(state.iloc[-2]), float(state.iloc[-1])
    if before == now:
        return None
    # A rule has one direction, so the state is 0 or that side: any change
    # is flat → in (entry) or in → flat (exit).
    kind = "exit" if now == 0 else "entry"
    return {"kind": kind, "date": close.index[-1].strftime("%Y-%m-%d"), "close": round(float(close.iloc[-1]), 4)}


def check_alert(alert: dict, rule: dict, tickers: list[str], frames: dict, *, today: date) -> tuple[list[dict], dict]:
    """(new events, updated lastBars) for one alert."""
    seen = dict(alert.get("lastBars") or {})
    events = []
    oldest = (today - timedelta(days=FRESH_DAYS)).isoformat()
    for t in tickers:
        df = frames.get(t)
        if df is None or isinstance(df, Exception) or df.empty:
            continue
        last = df.index[-1].strftime("%Y-%m-%d")
        if last <= seen.get(t, "") or last < oldest:
            seen[t] = max(last, seen.get(t, ""))
            continue
        seen[t] = last
        try:
            e = event(df["Close"], rule)
        except RuleError:
            return [], seen
        if e:
            events.append({"ticker": t, **e})
    return events, seen


# ---------------------------------------------------------------- the email


def _day(iso: str) -> str:
    d = date.fromisoformat(iso)
    return f"{d.day} {d.strftime('%b %Y')}"


def compose(items: list[dict]) -> tuple[str, str]:
    """(subject, plain-text body) for one user's events.

    `items`: [{"rule": name, "list": name, "direction": "long"|"short",
    "events": [...], "token": str}], only the alerts with events.
    """
    dates = sorted({e["date"] for it in items for e in it["events"]})
    subject = f"Finertia: your rules at the {_day(dates[-1])} close"
    lines = ["Your saved rules, checked against the latest closing prices.", ""]
    for it in items:
        opened = "opened a short position" if it["direction"] == "short" else "opened a position"
        lines.append(f"“{it['rule']}” on your list “{it['list']}”")
        for kind, said in (("entry", f"Entry conditions met; the rule {opened}"), ("exit", "Exit conditions met; the rule went back to flat")):
            hits = [e for e in it["events"] if e["kind"] == kind]
            if hits:
                lines.append(f"  {said}:")
                lines += [f"    {e['ticker']}, close {e['close']:g} on {_day(e['date'])}" for e in hits]
        lines.append(f"  Stop this alert: {SITE}/api/v1/alerts/off/{it['token']}")
        lines.append("")
    lines += [NOT_ADVICE, "", f"See or change your alerts on the Scan page: {SITE}/scan"]
    return subject, "\n".join(lines)


def smtp_sender() -> Callable[..., None] | None:
    """send(to, subject, body, unsubscribe_url=None), or None when not set up.
    Without an unsubscribe address (the author's daily report, digest.py) the
    one-click headers are left off."""
    url, sender = os.environ.get("ALERT_SMTP_URL"), os.environ.get("ALERT_FROM")
    if not url or not sender:
        return None
    u = urlparse(url)
    if u.scheme not in ("smtp", "smtps") or not u.hostname:
        raise ValueError("ALERT_SMTP_URL must look like smtps://user:password@host:465")

    def send(to: str, subject: str, body: str, unsubscribe: str | None = None) -> None:
        msg = EmailMessage()
        msg["From"], msg["To"], msg["Subject"] = sender, to, subject
        if REPLY_TO:
            msg["Reply-To"] = REPLY_TO
        if unsubscribe:
            # One-click unsubscribe (RFC 8058): mail apps show their own button.
            msg["List-Unsubscribe"] = f"<{unsubscribe}>"
            msg["List-Unsubscribe-Post"] = "List-Unsubscribe=One-Click"
        msg.set_content(body)
        ctx = ssl.create_default_context()
        if u.scheme == "smtps":
            server = smtplib.SMTP_SSL(u.hostname, u.port or 465, context=ctx, timeout=30)
        else:
            server = smtplib.SMTP(u.hostname, u.port or 587, timeout=30)
            server.starttls(context=ctx)
        with server:
            if u.username:
                server.login(unquote(u.username), unquote(u.password or ""))
            server.send_message(msg)

    return send


# ---------------------------------------------------------------- the run


def _doc(db, collection: str, doc_id: str) -> dict | None:
    snap = db.collection(collection).document(doc_id).get()
    return snap.to_dict() if snap.exists else None


def run(db, *, today: date | None = None, send=None, lookup_user=None, read_prices=None,
        dry_run: bool = False) -> dict:
    """Check every active alert, save what it found, email each user once.

    `lookup_user(uid) -> (email, verified)`; `read_prices(tickers, start, end)`
    is data.cached_ohlcv_many. Both are parameters so tests use fakes.
    """
    today = today or datetime.now(timezone.utc).date()
    read_prices = read_prices or data.cached_ohlcv_many
    start = date(today.year - HISTORY_YEARS, 1, 1).isoformat()
    end = (today + timedelta(days=1)).isoformat()
    stamp = datetime.now(timezone.utc).isoformat(timespec="seconds")

    from google.cloud.firestore_v1.base_query import FieldFilter  # noqa: PLC0415

    alerts = [(s.id, s.to_dict() or {}) for s in
              db.collection(COLLECTION).where(filter=FieldFilter("active", "==", True)).stream()]
    by_user: dict[str, list[dict]] = defaultdict(list)
    results: list[tuple[str, dict, dict]] = []
    summary = {"date": today.isoformat(), "alerts": len(alerts), "events": 0, "emails": 0,
               "removed": 0, "skipped_unverified": 0, "send_failed": 0, "over_cap": 0}

    for alert_id, alert in alerts:
        rule = _doc(db, "rules", alert.get("rule_id", ""))
        wl = _doc(db, "watchlists", alert.get("watchlist_id", ""))
        uid = alert.get("uid")
        if not rule or not wl or rule.get("uid") != uid or wl.get("uid") != uid:
            summary["removed"] += 1
            if not dry_run:
                db.collection(COLLECTION).document(alert_id).delete()
            continue
        tickers = list(wl.get("tickers") or [])
        frames = read_prices(tickers, start, end)
        events, seen = check_alert(alert, rule["rule"], tickers, frames, today=today)
        summary["events"] += len(events)
        last_run = {"date": today.isoformat(), "checkedAt": stamp, "events": events, "emailed": False}
        results.append((alert_id, last_run, seen))
        if events:
            by_user[uid].append({
                "rule": rule.get("name", ""), "list": wl.get("name", ""),
                "direction": rule["rule"].get("direction", "long"), "events": events,
                "token": alert.get("token", ""), "last_run": last_run,
            })

    if dry_run:
        return summary
    if send:
        for uid, items in by_user.items():
            if summary["emails"] >= MAX_EMAILS:
                summary["over_cap"] += 1
                continue
            email, verified = lookup_user(uid)
            if not email or not verified:
                summary["skipped_unverified"] += 1
                continue
            subject, body = compose(items)
            try:
                send(email, subject, body, f"{SITE}/api/v1/alerts/off/{items[0]['token']}")
            except Exception:  # noqa: BLE001 — one bad address must not stop the rest
                log.exception("alert email failed for %s", uid)
                summary["send_failed"] += 1
                continue
            summary["emails"] += 1
            for it in items:
                it["last_run"]["emailed"] = True
    # Written after sending, so "emailed" on the site is what really happened.
    for alert_id, last_run, seen in results:
        db.collection(COLLECTION).document(alert_id).set({"lastRun": last_run, "lastBars": seen}, merge=True)
    return summary


def firebase_user(uid: str) -> tuple[str, bool]:
    """(email, verified) from Firebase Auth: the address is never copied into
    the alert, so a changed email is the one used."""
    from firebase_admin import auth  # noqa: PLC0415

    from firebase_admin_init import _get_app  # noqa: PLC0415

    _get_app()
    try:
        user = auth.get_user(uid)
    except auth.UserNotFoundError:
        return "", False
    return user.email or "", bool(user.email_verified)


def run_evening(*, dry_run: bool = False) -> dict:
    """The production run: Firestore, the store, SMTP when set up."""
    from firebase_admin_init import get_db  # noqa: PLC0415

    summary = run(get_db(), send=smtp_sender(), lookup_user=firebase_user, dry_run=dry_run)
    summary["sending"] = smtp_sender() is not None
    print(json.dumps({"message": "alerts", **summary}))
    return summary


def send_test(to: str) -> int:
    """One sample email through the real sender, to check the setup. Reads
    no alerts and writes nothing. 0 when the provider accepted it."""
    send = smtp_sender()
    if send is None:
        print(json.dumps({"message": "alert test", "sent": False, "why": "ALERT_SMTP_URL or ALERT_FROM is not set"}))
        return 1
    subject, body = compose([{
        "rule": "Sample rule", "list": "Sample list", "direction": "long", "token": "sample",
        "events": [{"ticker": "SAMPLE", "kind": "entry", "date": date.today().isoformat(), "close": 100.0}],
    }])
    body = "This is a test of Finertia's alert emails. The rule, list and stock below are made up.\n\n" + body
    send(to, f"[Test] {subject}", body, f"{SITE}/scan")
    print(json.dumps({"message": "alert test", "sent": True}))
    return 0


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--dry-run", action="store_true", help="work it out, write and send nothing")
    ap.add_argument("--test-to", metavar="ADDRESS", help="send one sample email to ADDRESS and stop")
    args = ap.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    if args.test_to:
        return send_test(args.test_to)
    run_evening(dry_run=args.dry_run)
    return 0


if __name__ == "__main__":
    sys.exit(main())
