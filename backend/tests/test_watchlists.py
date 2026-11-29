"""Watchlists (api/routes/watchlists.py): save, list, edit, delete, limits,
and scanning one (api/routes/scans.py)."""

import pytest

import universes
from api.routes import watchlists
from tests.test_routes import AUTH, api  # noqa: F401 — the fixture
from tests.test_scan import BODY, TICKERS, scanning  # noqa: F401 — the fixture


def save(client, name="Banks", tickers=("HDFCBANK.NS", "ICICIBANK.NS")):
    return client.post("/api/watchlists", json={"name": name, "tickers": list(tickers)}, headers=AUTH)


def test_a_list_is_saved_tidied_and_listed(api):  # noqa: F811
    client, state = api
    r = save(client, "  My   banks ", [" hdfcbank.ns", "ICICIBANK.NS", "HDFCBANK.NS"])
    assert r.status_code == 201, r.text
    saved = r.json()
    assert saved["name"] == "My banks"
    assert saved["tickers"] == ["HDFCBANK.NS", "ICICIBANK.NS"]  # upper-cased, duplicate dropped
    listed = client.get("/api/watchlists", headers=AUTH).json()
    assert (listed["max"], listed["max_tickers"]) == (watchlists.MAX_LISTS, watchlists.MAX_TICKERS)
    assert [w["id"] for w in listed["watchlists"]] == [saved["id"]]
    assert state["db"].store[f"watchlists/{saved['id']}"]["uid"] == "u1"


def test_only_tracked_stocks_are_accepted_with_a_hint_for_a_missing_suffix(api):  # noqa: F811
    client, _ = api
    r = save(client, tickers=["RELIANCE", "NOTREAL", "AAPL"])
    assert r.status_code == 422
    detail = r.json()["detail"][0]["msg"]
    assert "RELIANCE (did you mean RELIANCE.NS?)" in detail and "NOTREAL" in detail
    assert "AAPL" not in detail  # tracked, so not named
    assert save(client, tickers=["BAD TICKER"]).status_code == 422
    assert save(client, tickers=[" "]).status_code == 422
    assert save(client, name="  ").status_code == 422


def test_a_list_holds_at_most_max_tickers(api, monkeypatch):  # noqa: F811
    client, _ = api
    monkeypatch.setattr(watchlists, "MAX_TICKERS", 2)
    r = save(client, tickers=["AAPL", "MSFT", "NVDA"])
    assert r.status_code == 422 and "up to 2 stocks" in r.text
    assert save(client, tickers=["AAPL", "MSFT", "AAPL"]).status_code == 201  # two once repeats go


def test_names_are_unique_per_user_and_the_lists_are_capped(api, monkeypatch):  # noqa: F811
    client, state = api
    monkeypatch.setattr(watchlists, "MAX_LISTS", 2)
    assert save(client, "a").status_code == 201
    assert save(client, "A").status_code == 409
    assert save(client, "b").status_code == 201
    r = save(client, "c")
    assert r.status_code == 400 and "up to 2 lists" in r.json()["detail"]
    state["uid"] = "u2"  # someone else has their own allowance and names
    assert save(client, "a").status_code == 201


def test_a_list_is_edited_and_deleted_only_by_its_owner(api):  # noqa: F811
    client, state = api
    wid = save(client).json()["id"]
    assert save(client, "Tech", ["AAPL"]).status_code == 201

    r = client.patch(f"/api/watchlists/{wid}", json={"tickers": ["sbin.ns"]}, headers=AUTH)
    assert r.status_code == 200 and r.json()["tickers"] == ["SBIN.NS"] and r.json()["name"] == "Banks"
    assert client.patch(f"/api/watchlists/{wid}", json={"name": "tech"}, headers=AUTH).status_code == 409
    assert client.patch(f"/api/watchlists/{wid}", json={"name": "BANKS"}, headers=AUTH).status_code == 200

    state["uid"] = "u2"
    assert client.patch(f"/api/watchlists/{wid}", json={"name": "Mine"}, headers=AUTH).status_code == 404
    assert client.delete(f"/api/watchlists/{wid}", headers=AUTH).status_code == 404
    state["uid"] = "u1"
    assert client.delete(f"/api/watchlists/{wid}", headers=AUTH).status_code == 204
    assert [w["name"] for w in client.get("/api/watchlists", headers=AUTH).json()["watchlists"]] == ["Tech"]


def test_signed_out_is_refused(api):  # noqa: F811
    client, _ = api
    assert client.get("/api/watchlists").status_code == 401


# Scanning a list


@pytest.fixture
def tracked_fakes(monkeypatch):
    """The scan fixture's made-up NSE stocks count as tracked."""
    real = universes.is_tracked
    monkeypatch.setattr(universes, "is_tracked", lambda t: t.upper() in TICKERS or real(t))


def test_a_list_is_scanned_like_an_index(scanning, tracked_fakes):  # noqa: F811
    client, _ = scanning
    wid = save(client, "Two of mine", ["BBB.NS", "AAA.NS"]).json()["id"]
    r = client.post("/api/scan", json={**BODY, "universe": "watchlist", "watchlist_id": wid}, headers=AUTH)
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["universe"] == "watchlist" and body["universe_title"] == "Two of mine"
    assert [row["ticker"] for row in body["rows"]] == ["BBB.NS", "AAA.NS"]
    assert body["summary"]["ran"] == 2

    # The same stock gives the same row as in the index scan.
    index = client.post("/api/scan", json=BODY, headers=AUTH).json()
    assert next(x for x in index["rows"] if x["ticker"] == "AAA.NS") == body["rows"][1]


def test_scanning_someone_elses_or_no_list_is_refused(scanning, tracked_fakes):  # noqa: F811
    client, state = scanning
    wid = save(client, "Mine", ["AAA.NS"]).json()["id"]
    assert client.post("/api/scan", json={**BODY, "universe": "watchlist"}, headers=AUTH).status_code == 422
    state["uid"] = "u2"
    r = client.post("/api/scan", json={**BODY, "universe": "watchlist", "watchlist_id": wid}, headers=AUTH)
    assert r.status_code == 404
