"""End-of-day alerts: the routes (api/routes/alerts.py) and the evening run
(alerts.py), on fakes only."""

from datetime import date

import pandas as pd
import pytest

# test_routes first: it sets the environment the app needs before any app
# module is imported (CI has no backend/.env).
from tests.test_routes import AUTH, api  # noqa: F401, I001 — the fixture
from tests.test_scan import scanning  # noqa: F401 — the fixture

import alerts  # noqa: E402
from api.routes import alerts as alert_routes  # noqa: E402

# Long above 105, flat again below 95: easy to steer with made-up closes.
RULE = {
    "direction": "long",
    "entry": {"all": [{"left": {"ind": "close"}, "op": ">", "right": {"value": 105}}]},
    "exit": {"all": [{"left": {"ind": "close"}, "op": "<", "right": {"value": 95}}]},
}
LAST = date(2026, 11, 27)  # a Friday


def closes(*tail, n=30):
    """n flat closes at 100, then `tail`, on business days ending LAST."""
    values = [100.0] * n + list(tail)
    idx = pd.bdate_range(end=LAST, periods=len(values))
    return pd.DataFrame({"Close": values}, index=idx)


# ---------------------------------------------------------------- the check


def test_only_a_change_of_position_at_the_last_close_is_an_event():
    assert alerts.event(closes(106.0)["Close"], RULE) == {"kind": "entry", "date": "2026-11-27", "close": 106.0}
    assert alerts.event(closes(106.0, 94.0)["Close"], RULE)["kind"] == "exit"
    # Still in, still out, or in between: nothing changed today, nothing to say.
    assert alerts.event(closes(106.0, 107.0)["Close"], RULE) is None
    assert alerts.event(closes(101.0)["Close"], RULE) is None
    assert alerts.event(closes(106.0, 100.0)["Close"], RULE) is None
    short = {**RULE, "direction": "short"}
    assert alerts.event(closes(106.0)["Close"], short)["kind"] == "entry"


def test_an_event_is_reported_once_and_only_for_a_recent_close():
    frames = {"AAA": closes(106.0), "OLD": closes(106.0).iloc[:-6]}
    alert = {"lastBars": {}}
    events, seen = alerts.check_alert(alert, RULE, ["AAA", "OLD", "GONE"], frames, today=LAST)
    assert [e["ticker"] for e in events] == ["AAA"]  # OLD's last close is over a week old; GONE has none
    assert seen["AAA"] == "2026-11-27"
    again, _ = alerts.check_alert({"lastBars": seen}, RULE, ["AAA"], frames, today=LAST)
    assert again == []  # the same close is not reported twice


def test_the_email_states_facts_and_never_advice():
    subject, body = alerts.compose([{
        "rule": "Breakout", "list": "Banks", "direction": "long", "token": "t" * 32,
        "events": [{"ticker": "SBIN.NS", "kind": "entry", "date": "2026-11-27", "close": 812.5},
                   {"ticker": "HDFCBANK.NS", "kind": "exit", "date": "2026-11-27", "close": 1601.0}],
    }])
    assert subject == "Finertia: your rules at the 27 Nov 2026 close"
    assert "“Breakout” on your list “Banks”" in body
    assert "Entry conditions met; the rule opened a position:\n    SBIN.NS, close 812.5 on 27 Nov 2026" in body
    assert "HDFCBANK.NS, close 1601 on 27 Nov 2026" in body
    assert f"/api/v1/alerts/off/{'t' * 32}" in body
    assert "not registered with SEBI" in body and "not advice" in body
    for word in ("buy signal", "sell signal", "recommend you", "will rise", "will fall", "target"):
        assert word not in body.lower()


def test_sending_is_off_until_smtp_is_set(monkeypatch):
    monkeypatch.delenv("ALERT_SMTP_URL", raising=False)
    assert alerts.smtp_sender() is None
    monkeypatch.setenv("ALERT_SMTP_URL", "smtps://u:p@smtp.example.com:465")
    assert alerts.smtp_sender() is None  # no From address yet
    monkeypatch.setenv("ALERT_FROM", "Finertia <alerts@example.com>")
    assert callable(alerts.smtp_sender())
    monkeypatch.setenv("ALERT_SMTP_URL", "http://nope")
    with pytest.raises(ValueError):
        alerts.smtp_sender()


# ---------------------------------------------------------------- the routes


def setup_alert(client):
    rule = client.post("/api/rules", json={"name": "Breakout", "rule": RULE}, headers=AUTH).json()
    wl = client.post("/api/watchlists", json={"name": "Two", "tickers": ["AAPL", "MSFT"]}, headers=AUTH).json()
    r = client.post("/api/alerts", json={"rule_id": rule["id"], "watchlist_id": wl["id"]}, headers=AUTH)
    return rule, wl, r


def test_an_alert_is_made_listed_paused_and_deleted(api):  # noqa: F811
    client, state = api
    rule, wl, r = setup_alert(client)
    assert r.status_code == 201, r.text
    made = r.json()
    assert (made["rule_name"], made["watchlist_name"], made["active"]) == ("Breakout", "Two", True)
    assert "token" not in made and "uid" not in made  # the stop link's token stays out of the API
    stored = state["db"].store[f"alerts/{made['id']}"]
    assert stored["uid"] == "u1" and len(stored["token"]) == 32 and "email" not in stored

    listed = client.get("/api/alerts", headers=AUTH).json()
    assert [a["id"] for a in listed["alerts"]] == [made["id"]]
    assert listed["max"] == alert_routes.MAX_ALERTS and listed["emails"] is False

    again = client.post("/api/alerts", json={"rule_id": rule["id"], "watchlist_id": wl["id"]}, headers=AUTH)
    assert again.status_code == 409
    off = client.patch(f"/api/alerts/{made['id']}", json={"active": False}, headers=AUTH)
    assert off.status_code == 200 and off.json()["active"] is False

    state["uid"] = "u2"
    assert client.patch(f"/api/alerts/{made['id']}", json={"active": True}, headers=AUTH).status_code == 404
    assert client.delete(f"/api/alerts/{made['id']}", headers=AUTH).status_code == 404
    state["uid"] = "u1"
    assert client.delete(f"/api/alerts/{made['id']}", headers=AUTH).status_code == 204
    assert client.get("/api/alerts", headers=AUTH).json()["alerts"] == []


def test_only_your_own_rule_and_list_and_a_cap(api, monkeypatch):  # noqa: F811
    client, state = api
    rule, wl, _ = setup_alert(client)
    state["uid"] = "u2"
    r = client.post("/api/alerts", json={"rule_id": rule["id"], "watchlist_id": wl["id"]}, headers=AUTH)
    assert r.status_code == 404
    state["uid"] = "u1"
    monkeypatch.setattr(alert_routes, "MAX_ALERTS", 1)
    other = client.post("/api/watchlists", json={"name": "One", "tickers": ["NVDA"]}, headers=AUTH).json()
    r = client.post("/api/alerts", json={"rule_id": rule["id"], "watchlist_id": other["id"]}, headers=AUTH)
    assert r.status_code == 400 and "up to 1 alerts" in r.json()["detail"]
    assert client.get("/api/alerts").status_code == 401


def test_deleting_the_rule_or_the_list_deletes_its_alerts(api):  # noqa: F811
    client, state = api
    rule, wl, r = setup_alert(client)
    assert client.delete(f"/api/watchlists/{wl['id']}", headers=AUTH).status_code == 204
    assert client.get("/api/alerts", headers=AUTH).json()["alerts"] == []
    wl2 = client.post("/api/watchlists", json={"name": "Again", "tickers": ["AAPL"]}, headers=AUTH).json()
    client.post("/api/alerts", json={"rule_id": rule["id"], "watchlist_id": wl2["id"]}, headers=AUTH)
    assert client.delete(f"/api/rules/{rule['id']}", headers=AUTH).status_code == 204
    assert not any(k.startswith("alerts/") for k in state["db"].store)


def test_the_stop_link_asks_first_then_switches_the_alert_off(api):  # noqa: F811
    client, state = api
    _, _, r = setup_alert(client)
    token = state["db"].store[f"alerts/{r.json()['id']}"]["token"]
    page = client.get(f"/api/v1/alerts/off/{token}")
    assert page.status_code == 200 and "Stop the alert" in page.text
    assert state["db"].store[f"alerts/{r.json()['id']}"]["active"] is True  # opening it changes nothing
    done = client.post(f"/api/v1/alerts/off/{token}")
    assert done.status_code == 200 and "Alert stopped" in done.text
    assert state["db"].store[f"alerts/{r.json()['id']}"]["active"] is False
    assert "This alert is off" in client.get(f"/api/v1/alerts/off/{token}").text
    assert client.post("/api/v1/alerts/off/" + "0" * 32).status_code == 404
    assert "not found" in client.get("/api/v1/alerts/off/bad-token!").text


# ---------------------------------------------------------------- the run


def test_the_evening_run_saves_results_and_emails_each_user_once(api):  # noqa: F811
    client, state = api
    _, _, r = setup_alert(client)
    alert_id = r.json()["id"]
    db = state["db"]
    frames = {"AAPL": closes(106.0), "MSFT": closes(101.0)}
    sent = []

    def run(**kw):
        return alerts.run(db, today=LAST, read_prices=lambda t, s, e: frames,
                          lookup_user=lambda uid: (f"{uid}@example.com", True),
                          send=lambda *a: sent.append(a), **kw)

    assert run(dry_run=True)["events"] == 1
    assert "lastRun" not in db.store[f"alerts/{alert_id}"] and sent == []  # a dry run writes and sends nothing

    summary = run()
    assert (summary["events"], summary["emails"]) == (1, 1)
    to, subject, body, unsubscribe = sent[0]
    assert to == "u1@example.com" and "AAPL" in body and "MSFT" not in body
    assert unsubscribe.endswith(db.store[f"alerts/{alert_id}"]["token"])
    last = client.get("/api/alerts", headers=AUTH).json()["alerts"][0]["lastRun"]
    assert last["date"] == "2026-11-27" and last["emailed"] is True
    assert [e["ticker"] for e in last["events"]] == ["AAPL"]

    # The next evening, with no new close, says nothing and sends nothing.
    assert run()["emails"] == 0 and len(sent) == 1


def test_unverified_addresses_and_paused_alerts_get_no_email(api):  # noqa: F811
    client, state = api
    _, _, r = setup_alert(client)
    db, sent = state["db"], []
    frames = {"AAPL": closes(106.0), "MSFT": closes(106.0)}
    summary = alerts.run(db, today=LAST, read_prices=lambda t, s, e: frames,
                         lookup_user=lambda uid: ("u1@example.com", False), send=lambda *a: sent.append(a))
    assert summary["skipped_unverified"] == 1 and sent == []
    # The result is still saved and shown on the site.
    assert len(db.store[f"alerts/{r.json()['id']}"]["lastRun"]["events"]) == 2

    client.patch(f"/api/alerts/{r.json()['id']}", json={"active": False}, headers=AUTH)
    assert alerts.run(db, today=LAST, read_prices=lambda t, s, e: frames,
                      lookup_user=lambda uid: ("u1@example.com", True), send=lambda *a: sent.append(a))["alerts"] == 0


def test_an_alert_whose_rule_is_gone_is_removed(api):  # noqa: F811
    client, state = api
    _, _, r = setup_alert(client)
    db = state["db"]
    rule_id = db.store[f"alerts/{r.json()['id']}"]["rule_id"]
    del db.store[f"rules/{rule_id}"]  # gone without the route's clean-up
    summary = alerts.run(db, today=LAST, read_prices=lambda t, s, e: {}, lookup_user=None, send=None)
    assert summary["removed"] == 1 and f"alerts/{r.json()['id']}" not in db.store


def test_the_run_reads_the_price_store_and_never_yahoo(scanning, monkeypatch):  # noqa: F811
    """The default reader is the scan's: stored closes only (the fixture's
    _download raises if anything reaches the provider)."""
    import universes

    from tests.test_scan import TICKERS

    real = universes.is_tracked
    monkeypatch.setattr(universes, "is_tracked", lambda t: t.upper() in TICKERS or real(t))
    client, state = scanning
    rule = client.post("/api/rules", json={"name": "Breakout", "rule": RULE}, headers=AUTH).json()
    wl = client.post("/api/watchlists", json={"name": "Two", "tickers": ["AAA.NS", "BBB.NS"]}, headers=AUTH).json()
    a = client.post("/api/alerts", json={"rule_id": rule["id"], "watchlist_id": wl["id"]}, headers=AUTH).json()
    summary = alerts.run(state["db"], today=date(2026, 9, 14), lookup_user=None, send=None)
    assert summary["alerts"] == 1
    assert state["db"].store[f"alerts/{a['id']}"]["lastBars"] == {"AAA.NS": "2026-09-11", "BBB.NS": "2026-09-11"}


def test_the_smtp_sender_logs_in_and_sends_with_a_one_click_stop(monkeypatch):
    seen = {}

    class FakeSMTP:
        def __init__(self, host, port, **kw):
            seen["at"] = (host, port)

        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

        def login(self, user, password):
            seen["login"] = (user, password)

        def send_message(self, msg):
            seen["msg"] = msg

    monkeypatch.setattr(alerts.smtplib, "SMTP_SSL", FakeSMTP)
    monkeypatch.setenv("ALERT_SMTP_URL", "smtps://apikey:s%40cret@smtp.example.com:465")
    monkeypatch.setenv("ALERT_FROM", "Finertia <alerts@example.com>")
    alerts.smtp_sender()("me@example.com", "Subject", "Body", "https://x/api/v1/alerts/off/t")
    assert seen["at"] == ("smtp.example.com", 465) and seen["login"] == ("apikey", "s@cret")
    msg = seen["msg"]
    assert (msg["To"], msg["From"], msg["Subject"]) == ("me@example.com", "Finertia <alerts@example.com>", "Subject")
    assert msg["List-Unsubscribe"] == "<https://x/api/v1/alerts/off/t>"
    assert msg["List-Unsubscribe-Post"] == "List-Unsubscribe=One-Click"
    assert msg["Reply-To"] == "support@hulage.in"


def test_a_run_sends_no_more_than_the_daily_cap(api, monkeypatch):  # noqa: F811
    client, state = api
    setup_alert(client)
    frames = {"AAPL": closes(106.0), "MSFT": closes(106.0)}
    monkeypatch.setattr(alerts, "MAX_EMAILS", 0)
    sent = []
    summary = alerts.run(state["db"], today=LAST, read_prices=lambda t, s, e: frames,
                         lookup_user=lambda uid: ("u1@example.com", True), send=lambda *a: sent.append(a))
    assert (summary["emails"], summary["over_cap"], sent) == (0, 1, [])
    # Still saved for the site, and marked as not emailed.
    last = client.get("/api/alerts", headers=AUTH).json()["alerts"][0]["lastRun"]
    assert len(last["events"]) == 2 and last["emailed"] is False


def test_the_test_email_is_marked_as_a_test_and_needs_sending_set_up(monkeypatch, capsys):
    monkeypatch.delenv("ALERT_SMTP_URL", raising=False)
    assert alerts.main(["--test-to", "me@example.com"]) == 1
    sent = []
    monkeypatch.setattr(alerts, "smtp_sender", lambda: lambda *a: sent.append(a))
    assert alerts.main(["--test-to", "me@example.com"]) == 0
    to, subject, body, _ = sent[0]
    assert to == "me@example.com" and subject.startswith("[Test] Finertia:")
    assert "made up" in body and alerts.NOT_ADVICE in body
    assert '"sent": true' in capsys.readouterr().out
