"""The index scan: scan.py's maths and POST /api/scan end to end (fakes only)."""

from datetime import datetime, timezone

import numpy as np
import pandas as pd
import pytest

import data
import scan
import universes
from price_store import MemoryPriceStore
from tests.test_data import _bars
from tests.test_routes import AUTH, PRO, api  # noqa: F401 — the fixture

NOW = datetime(2026, 9, 14, 12, 0, tzinfo=timezone.utc)
TICKERS = ["AAA.NS", "BBB.NS", "CCC.NS", "DDD.NS"]
BODY = {"universe": "nifty50", "start": "2020-01-01", "end": "2026-01-01", "strategy": "momentum"}


@pytest.fixture
def scanning(api, monkeypatch):  # noqa: F811
    """The api fixture with a tiny 'nifty50' whose prices sit in the store,
    except DDD.NS, which the nightly load never stored."""
    client, state = api
    store = MemoryPriceStore()
    data.configure_store(store)
    data._cache.clear()
    from api.routes import scans as scans_route

    scans_route._closes.clear()
    monkeypatch.setattr(data, "_now", lambda: NOW)
    for seed, t in enumerate(TICKERS[:3]):
        df = _bars("2005-01-01", "2026-09-14", seed=seed)
        store.put_many(data.docs_for(t, df, 2005, 2026, now=NOW))
    real = universes.load
    monkeypatch.setattr(
        universes, "load",
        lambda name: {**real(name), "tickers": TICKERS} if name == "nifty50" else real(name),
    )

    def no_yahoo(*a):
        raise AssertionError("a scan must never call the provider")

    monkeypatch.setattr(data, "_download", no_yahoo)
    yield client, state
    data.configure_store(None)
    data._cache.clear()


def test_a_scan_runs_every_stored_stock_and_skips_the_rest(scanning):
    client, state = scanning
    r = client.post("/api/scan", json=BODY, headers=AUTH)
    assert r.status_code == 200, r.text
    body = r.json()
    rows = {row["ticker"]: row for row in body["rows"]}
    assert [rows[t]["status"] for t in TICKERS] == ["ok", "ok", "ok", "skipped"]
    assert "no stored prices" in rows["DDD.NS"]["reason"]
    s = body["summary"]
    assert (s["stocks"], s["ran"], s["skipped"]) == (4, 3, 1)
    assert s["expected_by_chance"] == pytest.approx(0.05 * s["tested_against_holding"], abs=0.01)
    assert body["universe_title"] == "Nifty 50"
    for k in ("sharpe_ratio", "max_drawdown", "excess_return", "p_value"):
        assert k in rows["AAA.NS"]


def test_a_scan_row_matches_the_backtest_of_that_stock(scanning, monkeypatch):
    """Same pipeline: the scan's number for a stock is the backtest's number."""
    client, state = scanning
    from api import core

    monkeypatch.setattr(core, "fetch_ohlcv", lambda t, s, e: data.cached_ohlcv(t, s, e))
    row = next(r for r in client.post("/api/scan", json=BODY, headers=AUTH).json()["rows"] if r["ticker"] == "BBB.NS")
    bt = client.post("/api/backtest", json={**BODY, "ticker": "BBB.NS"}, headers=AUTH).json()
    assert row["sharpe_ratio"] == bt["metrics"]["sharpe_ratio"]
    assert row["total_return"] == bt["metrics"]["total_return"]


def test_a_scan_counts_as_one_run_and_is_rate_limited(scanning):
    client, state = scanning
    state["profile"] = dict(PRO)
    codes = [client.post("/api/scan", json=BODY, headers=AUTH).status_code for _ in range(4)]
    assert codes == [200, 200, 200, 429]
    # One run per scan, not one per stock: the fake profile reads 0 each
    # time, so every scan writes 0 + 1.
    assert state["db"].store["users/u1"]["runsThisPeriod"] == 1


def test_only_the_scannable_indexes_are_accepted(scanning):
    client, _ = scanning
    r = client.post("/api/scan", json={**BODY, "universe": "ftse100"}, headers=AUTH)
    assert r.status_code == 422 and "Scans cover" in r.text and "sp500" in r.text


def test_a_rule_can_be_scanned(scanning):
    client, _ = scanning
    rule = {
        "direction": "long",
        "entry": {"all": [{"left": {"ind": "rsi", "n": 14}, "op": "<", "right": {"value": 30}}]},
        "exit": {"all": [{"left": {"ind": "rsi", "n": 14}, "op": ">", "right": {"value": 55}}]},
    }
    r = client.post("/api/scan", json={**BODY, "strategy": "rules", "rule": rule}, headers=AUTH)
    assert r.status_code == 200 and r.json()["summary"]["ran"] == 3


def test_nothing_stored_is_a_503(scanning, monkeypatch):
    client, _ = scanning
    data.configure_store(MemoryPriceStore())
    data._cache.clear()
    assert client.post("/api/scan", json=BODY, headers=AUTH).status_code == 503


# ── the maths ───────────────────────────────────────────────────────────────

def test_benjamini_hochberg_matches_the_textbook_example():
    # Benjamini & Hochberg (1995)-style: with these ten p-values at 5%, the
    # largest k with p(k) <= k/10 * 0.05 is k = 2.
    p = [0.001, 0.008, 0.039, 0.041, 0.042, 0.06, 0.074, 0.205, 0.212, 0.216]
    keep = scan.benjamini_hochberg(p)
    assert keep == [True, True] + [False] * 8
    assert scan.benjamini_hochberg([]) == []


def test_pure_noise_beats_holding_about_as_often_as_chance_says():
    rng = np.random.default_rng(7)
    rows = []
    for i in range(400):
        p = float(rng.uniform())
        rows.append({"ticker": str(i), "status": "ok", "total_return": 0.1, "excess_return": 0.0,
                     "sharpe_ratio": 0.5, "p_value": p, "sharpe_vs_hold": float(rng.normal())})
    s = scan.summarise(rows)
    # Under the null about α × N "beat" by luck; correction leaves ~none.
    assert abs(s["beats_holding"] - s["expected_by_chance"]) < 12
    assert s["survives_correction"] <= 2


def test_a_losing_strategy_never_counts_as_beating_holding():
    rows = [{"ticker": "X", "status": "ok", "total_return": -0.5, "excess_return": -1.0,
             "sharpe_ratio": -1.0, "p_value": 0.0001, "sharpe_vs_hold": -2.0}]
    s = scan.summarise(rows)
    assert s["beats_holding"] == 0 and s["survives_correction"] == 0


def test_a_scan_keeps_its_own_cache_and_leaves_the_backtests_alone(scanning, monkeypatch):
    """A 500-stock scan must not push every backtest's frame out of L1, and a
    repeat scan must not read the store again."""
    client, state = scanning
    state["profile"] = dict(PRO)
    assert client.post("/api/scan", json=BODY, headers=AUTH).status_code == 200
    assert len(data._cache) == 0

    store = data._get_store()
    reads = []
    real = store.get_many
    monkeypatch.setattr(store, "get_many", lambda t, y: reads.append(t) or real(t, y))
    again = client.post("/api/scan", json=BODY, headers=AUTH).json()
    assert again["summary"]["ran"] == 3
    assert reads == ["DDD.NS"]  # only the stock that was missing is asked for again


def test_the_sp500_is_scannable(scanning, monkeypatch):
    client, _ = scanning
    real = universes.load
    monkeypatch.setattr(
        universes, "load",
        lambda name: {**real(name), "tickers": TICKERS[:3]} if name == "sp500" else real(name),
    )
    r = client.post("/api/scan", json={**BODY, "universe": "sp500"}, headers=AUTH)
    assert r.status_code == 200 and r.json()["universe_title"] == "S&P 500"


def test_many_tickers_are_read_together_and_match_one_by_one(scanning):
    out = data.cached_ohlcv_many(TICKERS, "2020-01-01", "2026-01-01")
    assert isinstance(out["DDD.NS"], data.NotCachedError)
    for t in TICKERS[:3]:
        one = data.cached_ohlcv(t, "2020-01-01", "2026-01-01", remember=False)
        assert out[t]["Close"].equals(one["Close"])


def test_auto_costs_price_each_scanned_stock_by_its_market(scanning, monkeypatch):
    """The scan's placeholder ticker must not decide the cost: an NSE stock
    scanned under "auto" pays India's, matching its own backtest."""
    client, _ = scanning
    from api import core

    monkeypatch.setattr(core, "fetch_ohlcv", lambda t, s, e: data.cached_ohlcv(t, s, e))
    body = {**BODY, "cost_model": "auto"}
    row = next(r for r in client.post("/api/scan", json=body, headers=AUTH).json()["rows"] if r["ticker"] == "AAA.NS")
    bt = client.post("/api/backtest", json={**BODY, "ticker": "AAA.NS", "cost_model": "india"}, headers=AUTH).json()
    assert row["total_return"] == bt["metrics"]["total_return"]


# ── as a queued job (jobs.py) ────────────────────────────────────────────────

def _wait(client, job):
    import time

    for _ in range(600):
        if job["status"] not in ("queued", "running"):
            return job
        time.sleep(0.05)
        job = client.get(f"/api/jobs/{job['id']}", headers=AUTH).json()
    raise AssertionError("the scan job never finished")


def test_a_scan_job_gives_the_scans_own_answer_and_counts_one_run(scanning, monkeypatch):
    client, state = scanning
    timeless = lambda d: {k: v for k, v in d.items() if k != "duration_ms"}  # noqa: E731
    direct = client.post("/api/scan", json=BODY, headers=AUTH).json()
    state["db"].store.pop("users/u1", None)
    for mode in ("sync", "thread"):
        monkeypatch.setenv("JOB_QUEUE", mode)
        r = client.post("/api/jobs/scan", json=BODY, headers=AUTH)
        assert r.status_code == 202, r.text
        job = _wait(client, r.json())
        assert job["status"] == "done", job
        assert timeless(job["result"]) == timeless(direct)
    assert state["db"].store["users/u1"]["runsThisPeriod"] == 1  # counted when the work is done


def test_a_scan_job_is_refused_like_a_scan_before_any_job_is_made(scanning, monkeypatch):
    client, state = scanning
    monkeypatch.setenv("JOB_QUEUE", "thread")
    r = client.post("/api/jobs/scan", json={**BODY, "universe": "watchlist", "watchlist_id": "someone-elses"}, headers=AUTH)
    assert r.status_code == 404
    state["profile"] = dict(PRO)
    codes = [client.post("/api/jobs/scan", json=BODY, headers=AUTH).status_code for _ in range(4)]
    assert codes[-1] == 429  # the same three-a-minute limit
    assert client.post("/api/jobs/scan", json=BODY).status_code == 401


def test_when_the_queue_is_down_the_scan_says_so(scanning, monkeypatch):
    import jobs

    client, _ = scanning
    monkeypatch.setenv("JOB_QUEUE", "cloudtasks")
    monkeypatch.setattr(jobs, "_cloud_task", lambda job_id: (_ for _ in ()).throw(RuntimeError("down")))
    r = client.post("/api/jobs/scan", json=BODY, headers=AUTH)
    assert r.status_code == 503


# ── members at the time (nifty50_history) ───────────────────────────────────

HISTORY = {
    "name": "nifty50_history", "title": "Nifty 50, members at the time", "source": "test", "as_of": "2026-12-23",
    "count": 3, "tickers": ["AAA.NS", "BBB.NS", "CCC.NS"],
    "companies": [
        {"ticker": "AAA.NS", "name": "Left in 2022", "priced": True, "spells": [["2015-01-01", "2022-06-30"]]},
        {"ticker": "BBB.NS", "name": "Joined in 2021", "priced": True, "spells": [["2021-01-01", None]]},
        {"ticker": "CCC.NS", "name": "Left and came back", "priced": True,
         "spells": [["2015-01-01", "2021-03-31"], ["2023-09-29", None]]},
        {"ticker": "EEE.NS", "name": "Merged away", "priced": False, "spells": [["2015-01-01", "2023-07-13"]]},
        {"ticker": "FFF.NS", "name": "Before the range", "priced": True, "spells": [["2015-01-01", "2018-01-01"]]},
    ],
}


@pytest.fixture
def history(scanning, monkeypatch):
    real = universes.load
    monkeypatch.setattr(universes, "load", lambda name: HISTORY if name == "nifty50_history" else real(name))
    return scanning


def test_a_point_in_time_scan_tests_each_company_only_while_it_was_a_member(history):
    client, _ = history
    body = client.post("/api/scan", json={**BODY, "universe": "nifty50_history"}, headers=AUTH).json()
    assert body["membership"] == "point_in_time"
    ok = sorted((r["ticker"], r["member_from"], r["member_to"]) for r in body["rows"] if r["status"] == "ok")
    assert ok == [
        ("AAA.NS", "2020-01-01", "2022-06-30"),
        ("BBB.NS", "2021-01-01", "2026-01-01"),
        ("CCC.NS", "2020-01-01", "2021-03-31"),
        ("CCC.NS", "2023-09-29", "2026-01-01"),
    ]
    # A company that cannot be priced is named, not silently dropped; one
    # whose membership ended before the range is not part of the scan at all.
    assert body["unpriced"] == [{"ticker": "EEE.NS", "name": "Merged away",
                                 "member_from": "2020-01-01", "member_to": "2023-07-13"}]
    eee = next(r for r in body["rows"] if r["ticker"] == "EEE.NS")
    assert eee["status"] == "skipped" and "no longer priced" in eee["reason"]
    assert not any(r["ticker"] == "FFF.NS" for r in body["rows"])


def test_a_member_row_scores_only_the_member_days(history):
    """Holding the stock is measured from the close before it joined to its
    last close as a member; the strategy's days outside are not scored."""
    client, _ = history
    body = client.post("/api/scan", json={**BODY, "universe": "nifty50_history"}, headers=AUTH).json()
    row = next(r for r in body["rows"] if r["ticker"] == "BBB.NS")
    close = data.cached_ohlcv("BBB.NS", "2020-01-01", "2026-01-01", remember=False)["Close"]
    before = close[close.index < "2021-01-01"].iloc[-1]
    assert row["hold_total_return"] == pytest.approx(close.iloc[-1] / before - 1, abs=1e-6)
    assert row["bars"] == int((close.index >= "2021-01-01").sum())


def test_todays_list_scans_say_so(scanning):
    client, _ = scanning
    body = client.post("/api/scan", json=BODY, headers=AUTH).json()
    assert body["membership"] == "todays_list" and body["unpriced"] == []


def test_the_history_list_is_the_papers_membership():
    u = universes.load("nifty50_history")
    assert len(u["companies"]) == 87 and u["count"] == len(u["tickers"])
    assert set(u["tickers"]) == {c["ticker"] for c in u["companies"] if c["priced"]}
    hdfc = next(c for c in u["companies"] if c["ticker"] == "HDFC.NS")
    assert hdfc["priced"] is False and hdfc["spells"] == [["2015-01-01", "2023-07-13"]]
    today = {c["ticker"] for c in u["companies"] if any(b is None for _, b in c["spells"])}
    assert len(today) == 50


def test_the_next_50_history_list_is_the_papers_membership():
    u = universes.load("niftynext50_history")
    assert u["title"] == "Nifty Next 50, members at the time"
    assert len(u["companies"]) == 151 and u["count"] == len(u["tickers"])
    assert set(u["tickers"]) == {c["ticker"] for c in u["companies"] if c["priced"]}
    today = {c["ticker"] for c in u["companies"] if any(b is None for _, b in c["spells"])}
    assert len(today) == 50
    # A recent listing with months of prices is priced, not dropped.
    assert next(c for c in u["companies"] if c["ticker"] == "VAML.NS")["priced"] is True


def test_todays_lists_are_the_reconstructions_members_on_their_date():
    """Today's Nifty 50 and Next 50 must be the members the history lists end
    with (the reconstruction checked against official lists); the old Next 50
    copy from Wikipedia had fallen five changes behind."""
    for today_name, history_name in (("nifty50", "nifty50_history"), ("niftynext50", "niftynext50_history")):
        today = universes.load(today_name)
        members = {
            c["ticker"] for c in universes.load(history_name)["companies"]
            if any(a <= today["as_of"] and (b is None or today["as_of"] < b) for a, b in c["spells"])
        }
        assert set(today["tickers"]) == members, today_name


def test_the_next_50_history_list_is_scannable(scanning):
    client, _ = scanning
    r = client.post("/api/scan", json={**BODY, "universe": "niftynext50_history"}, headers=AUTH)
    # Accepted (not a 422); the test store holds none of its prices.
    assert r.status_code == 503 and "No stored prices" in r.json()["detail"], r.text
