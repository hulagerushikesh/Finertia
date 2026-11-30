"""alerts.run against the Firestore emulator: the `active` filter, the
token lookup and the merged writes behave as the fakes say.

Skipped unless FIRESTORE_EMULATOR_HOST is set; CI runs it inside
`firebase emulators:exec` in the E2E job.
"""

import os
import uuid

import pytest

pytestmark = pytest.mark.skipif(
    not os.environ.get("FIRESTORE_EMULATOR_HOST"), reason="needs the Firestore emulator"
)

from tests.test_alerts import LAST, RULE, closes  # noqa: E402


@pytest.fixture
def db():
    from google.auth.credentials import AnonymousCredentials
    from google.cloud import firestore

    return firestore.Client(project=f"demo-{uuid.uuid4().hex[:10]}", credentials=AnonymousCredentials())


def seed(db, uid, active=True):
    db.collection("rules").document(f"{uid}-rule").set({"uid": uid, "name": "Breakout", "rule": RULE})
    db.collection("watchlists").document(f"{uid}-list").set({"uid": uid, "name": "Two", "tickers": ["AAPL", "MSFT"]})
    token = uuid.uuid4().hex
    db.collection("alerts").document(f"{uid}-alert").set({
        "uid": uid, "rule_id": f"{uid}-rule", "watchlist_id": f"{uid}-list", "active": active,
        "token": token, "createdAt": "2026-11-01T00:00:00+00:00",
    })
    return token


def test_the_evening_run_on_real_firestore(db):
    import alerts

    seed(db, "alice")
    seed(db, "bob", active=False)
    sent = []
    frames = {"AAPL": closes(106.0), "MSFT": closes(101.0)}
    summary = alerts.run(db, today=LAST, read_prices=lambda t, s, e: frames,
                         lookup_user=lambda uid: (f"{uid}@example.com", True), send=lambda *a: sent.append(a))
    assert (summary["alerts"], summary["events"], summary["emails"]) == (1, 1, 1)  # bob's is paused
    doc = db.collection("alerts").document("alice-alert").get().to_dict()
    assert doc["lastRun"]["emailed"] is True and [e["ticker"] for e in doc["lastRun"]["events"]] == ["AAPL"]
    assert doc["lastBars"] == {"AAPL": "2026-11-27", "MSFT": "2026-11-27"}
    assert doc["token"] and doc["rule_id"] == "alice-rule"  # merged, not replaced
    assert "lastRun" not in db.collection("alerts").document("bob-alert").get().to_dict()


def test_the_stop_link_finds_the_alert_by_its_token(db, monkeypatch):
    from fastapi.testclient import TestClient

    import main
    from api import core

    token = seed(db, "carol")
    monkeypatch.setattr(core, "get_db", lambda: db)
    client = TestClient(main.app)
    assert "Stop the alert" in client.get(f"/api/v1/alerts/off/{token}").text
    assert client.post(f"/api/v1/alerts/off/{token}").status_code == 200
    assert db.collection("alerts").document("carol-alert").get().to_dict()["active"] is False
