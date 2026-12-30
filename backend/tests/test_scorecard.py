"""Your rule's scorecard: the shared card logic (scorecard.py) and
POST /jobs/scorecard end to end, on fakes and synthetic stored prices."""

import json
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd
import pytest
from firebase_admin import firestore

import data
import jobs
import scorecard
import validation_allowance
from api import core
from api.routes import scans as scans_route
from api.routes import scorecard as route
from costs import cost_sensitivity
from tests.test_routes import AUTH, FREE, PRO, SUSPENDED, FakeDoc, api  # noqa: F401 — the fixture
from tests.test_scan import HISTORY, history, scanning  # noqa: F401 — the fixtures

FIXTURE = Path(__file__).parent / "fixtures" / "verdict_cases.json"
RULE = {
    "direction": "long",
    "entry": {"all": [{"left": {"ind": "rsi", "n": 14}, "op": "<", "right": {"value": 30}}]},
    "exit": {"all": [{"left": {"ind": "rsi", "n": 14}, "op": ">", "right": {"value": 55}}]},
}
BODY = {"ticker": "AAA.NS", "start": "2020-01-01", "end": "2026-01-01", "strategy": "rules", "rule": RULE,
        "cost_model": "auto", "permutation_trials": 100, "mode": "single"}
SCAN_LINE = {"universe": str, "universe_title": str, "universe_as_of": str, "beats_holding": int,
             "tested_against_holding": int, "ran": int, "skipped": int, "unpriced": int,
             "expected_by_chance": float, "survives_correction": int}


# ── the verdict card: one fixture for Python and VerdictCard.jsx (AC25) ────

CASES = json.loads(FIXTURE.read_text())["cases"]


@pytest.mark.parametrize("case", CASES, ids=[c["name"] for c in CASES])
def test_the_verdict_card_counts_as_the_validation_tab_does(case):
    assert scorecard.verdict_card(case["payload"]) == case["expected"]


def test_the_fixture_covers_every_case_the_brief_names():
    badges = {c["expected"]["badge"] for c in CASES}
    assert {"Not proven", "Mixed", "Holds up", "Nothing to judge"} <= badges
    assert any("Overfit odds" in c["expected"]["checks"] and len(c["expected"]["checks"]) == 6 for c in CASES)
    assert any(c["payload"]["strategy"] == "rules" and c["expected"]["counted"] == 5 for c in CASES)
    assert any("faint" in c["expected"]["checks"].values() for c in CASES)


def test_checks_keep_the_pages_order_and_rule_names():
    d = CASES[1]["payload"]
    assert [n for _, n, _ in scorecard.read_checks(d)] == [
        "Unseen data", "Every split", "Search correction", "Overfit odds", "Whole grid", "Timing vs luck"]
    rule = {**d, "strategy": "rules"}
    assert [n for _, n, _ in scorecard.read_checks(rule)] == [
        "Unseen data", "Every split", "Above zero", "Overfit odds", "Against holding", "Timing vs luck"]


def test_earlier_and_later_are_the_walk_forwards_two_parts():
    d = {"walk_forward": {"best_in_sample": {"total_return": 2.05571}, "best_out_of_sample": {"total_return": -0.00661}}}
    assert scorecard.earlier_later(d) == {"earlier": 2.0557, "later": -0.0066}
    assert scorecard.earlier_later({}) == {"earlier": None, "later": None}


# ── the cost line, every status (AC26) ─────────────────────────────────────

def _market(n=500, drift=0.001, seed=3):
    idx = pd.bdate_range("2020-01-01", periods=n)
    rng = np.random.default_rng(seed)
    return pd.Series(rng.normal(drift, 0.01, n), index=idx)


def test_the_cost_line_for_a_rule_that_makes_money():
    r = _market()
    pos = pd.Series(np.where(np.arange(len(r)) % 40 < 30, 1.0, 0.0), index=r.index)
    line = scorecard.cost_line(cost_sensitivity(pos, r, 0.001312))
    assert line["status"] == "measured" and line["assumed"] == 0.001312
    assert line["breakeven"] > line["assumed"] and line["headroom"] == pytest.approx(
        line["breakeven"] / line["assumed"], rel=1e-3)


def test_the_cost_line_for_a_rule_that_loses_before_costs():
    r = _market(drift=-0.002)
    pos = pd.Series(np.where(np.arange(len(r)) % 40 < 30, 1.0, 0.0), index=r.index)
    line = scorecard.cost_line(cost_sensitivity(pos, r, 0.001312))
    assert line == {"assumed": 0.001312, "breakeven": 0.0, "headroom": None, "status": "unprofitable"}


def test_the_cost_line_for_a_rule_that_never_trades():
    r = _market()
    line = scorecard.cost_line(cost_sensitivity(pd.Series(0.0, index=r.index), r, 0.001312))
    assert line == {"assumed": 0.001312, "breakeven": None, "headroom": None, "status": "no_trades"}


# ── the scan's rows (AC24, AC26) ───────────────────────────────────────────

def test_todays_list_is_one_row_per_stock_over_the_whole_range():
    tasks, unpriced = scorecard.scan_tasks({"tickers": ["A.NS", "B.NS"]}, "2020-01-01", "2026-01-01")
    assert tasks == [("A.NS", None, None), ("B.NS", None, None)] and unpriced == []


def test_members_at_the_time_are_one_row_per_spell_clipped_to_the_range():
    tasks, unpriced = scorecard.scan_tasks(HISTORY, "2020-01-01", "2026-01-01")
    assert tasks == [
        ("AAA.NS", "2020-01-01", "2022-06-30"),   # left in 2022: limited to its spell
        ("BBB.NS", "2021-01-01", "2026-01-01"),   # joined in 2021
        ("CCC.NS", "2020-01-01", "2021-03-31"),   # left and came back: two rows
        ("CCC.NS", "2023-09-29", "2026-01-01"),
    ]
    # Unpriced: named with its spell, not run; before the range: not there.
    assert unpriced == [{"ticker": "EEE.NS", "name": "Merged away",
                         "member_from": "2020-01-01", "member_to": "2023-07-13"}]


def test_the_scan_line_counts_tested_rows_and_unpriced_members():
    body = {"universe": "nifty50_history", "universe_title": "Nifty 50, members at the time",
            "universe_as_of": "2026-12-23", "unpriced": [{"ticker": "X"}, {"ticker": "Y"}],
            "summary": {"beats_holding": 0, "tested_against_holding": 70, "ran": 74, "skipped": 8,
                        "expected_by_chance": 3.5, "survives_correction": 0}}
    line = scorecard.scan_line(body)
    assert line["tested_against_holding"] == 70 and line["ran"] == 74 and line["unpriced"] == 2
    assert {k: type(v) for k, v in line.items()} == SCAN_LINE


def test_the_course_script_and_the_scan_route_use_the_shared_pieces():
    """AC24: neither keeps its own copy of the verdict card or the rows."""
    root = Path(__file__).resolve().parents[1]
    script = (root / "scripts" / "build_course_figures.py").read_text()
    scans = (root / "api" / "routes" / "scans.py").read_text()
    for text in (script, scans):
        assert "scan_tasks" in text and "for a, b in c[\"spells\"]" not in text
    assert "def verdict_card" not in script and "TONES" not in script
    assert "verdict_card" in script and "cost_line" in script


# ── the job (AC16, AC18–AC21, AC23) ────────────────────────────────────────

@pytest.fixture
def carding(history, monkeypatch):  # noqa: F811
    """The scan fixtures (stored prices, a tiny Nifty 50 and its members at
    the time, no provider), the stock itself read from the same store, and
    a database that applies Firestore's increments so counters can be read."""
    client, state = history
    monkeypatch.setattr(core, "fetch_ohlcv", lambda t, s, e: data.cached_ohlcv(t, s, e))

    real_set = FakeDoc.set

    def counting_set(self, payload, merge=False):
        old = self._store.get(self._path, {}) if merge else {}
        out = {}
        for k, v in payload.items():
            if isinstance(v, firestore.Increment):
                out[k] = (old.get(k) or 0) + v.value
            elif isinstance(v, firestore.ArrayUnion):
                out[k] = list(old.get(k) or []) + [x for x in v.values if x not in (old.get(k) or [])]
            else:
                out[k] = v
        real_set(self, out, merge)

    monkeypatch.setattr(FakeDoc, "set", counting_set)
    base = {"profile": dict(FREE)}
    monkeypatch.setattr(core, "get_user_profile",
                        lambda uid: {**base["profile"], **state["db"].store.get(f"users/{uid}", {})})
    state["base"] = base

    def reserve(db, uid, allowance, now=None):
        doc = db.store.setdefault(f"users/{uid}", {})
        used = doc.get("validationsThisPeriod", 0)
        if used >= allowance:
            return None
        doc.update(validationPeriod=core.current_period(), validationsThisPeriod=used + 1)
        return {"period": doc["validationPeriod"], "used": used + 1}

    def release(db, uid, period):
        db.store[f"users/{uid}"]["validationsThisPeriod"] -= 1

    monkeypatch.setattr(validation_allowance, "reserve", reserve)
    monkeypatch.setattr(validation_allowance, "release", release)
    monkeypatch.setattr(core, "FREE_VALIDATIONS_PER_MONTH", 10)
    return client, state


def _wait(client, job):
    import time

    for _ in range(1200):
        if job["status"] not in ("queued", "running"):
            return job
        time.sleep(0.05)
        job = client.get(f"/api/jobs/{job['id']}", headers=AUTH).json()
    raise AssertionError("the scorecard job never finished")


def _user(state):
    return state["db"].store.get("users/u1", {})


def _jobs(state):
    return [k for k in state["db"].store if k.startswith("jobs/")]


def _check_types(card):
    assert {k: type(v) for k, v in card["holding"].items()} == {
        "rule_total_return": float, "holding_total_return": float, "trades": int}
    v = card["verdict"]
    assert isinstance(v["passed"], int) and isinstance(v["counted"], int)
    assert v["badge"] in ("Holds up", "Mixed", "Not proven", "Nothing to judge")
    assert set(v["checks"].values()) <= {"gain", "warn", "loss", "faint"}
    assert all(isinstance(v[k], (float, type(None))) for k in ("earlier", "later"))
    for line in (card["today"], card["members"]):
        assert {k: type(x) for k, x in line.items()} == SCAN_LINE
    c = card["cost"]
    assert c["status"] in ("measured", "unprofitable", "no_trades") and isinstance(c["assumed"], float)
    assert isinstance(card["duration_ms"], int) and "detail" not in card


@pytest.mark.parametrize("mode", ["sync", "thread"])
def test_a_card_arrives_with_every_field_in_the_contract(carding, monkeypatch, mode):
    client, state = carding
    monkeypatch.setenv("JOB_QUEUE", mode)
    r = client.post("/api/v1/jobs/scorecard", json=BODY, headers=AUTH)
    assert r.status_code == 202, r.text
    job = _wait(client, r.json())
    assert job["kind"] == "scorecard" and job["status"] == "done", job
    card = job["result"]
    assert (card["ticker"], card["start"], card["end"], card["strategy"]) == (
        "AAA.NS", BODY["start"], BODY["end"], "rules")
    assert card["rule"]["direction"] == "long"
    _check_types(card)
    assert card["today"]["universe"] == "nifty50" and card["members"]["universe"] == "nifty50_history"
    # Today's list: DDD.NS was never stored. Members: EEE.NS cannot be priced.
    assert (card["today"]["ran"], card["today"]["skipped"], card["today"]["unpriced"]) == (3, 1, 0)
    assert (card["members"]["ran"], card["members"]["unpriced"]) == (4, 1)
    assert card["free_validations_remaining"] == 9


def test_the_card_is_the_same_numbers_as_the_runs_it_stands_for(carding, monkeypatch):
    """Each line is the backtest's, the validation's or the scan's own figure."""
    client, state = carding
    state["base"]["profile"] = dict(PRO)
    card = client.post("/api/jobs/scorecard", json=BODY, headers=AUTH).json()["result"]
    bt = client.post("/api/backtest", json=BODY, headers=AUTH).json()
    assert card["holding"]["rule_total_return"] == round(bt["metrics"]["total_return"], 4)
    assert card["holding"]["trades"] == bt["metrics"]["num_trades"]
    assert card["cost"] == scorecard.cost_line(bt["cost_sensitivity"])
    v = client.post("/api/validate", json=BODY, headers=AUTH).json()
    assert {k: card["verdict"][k] for k in ("passed", "counted", "badge", "checks")} == scorecard.verdict_card(v)
    scan_body = {k: v for k, v in BODY.items() if k not in ("ticker", "permutation_trials", "mode")}
    for which, key in (("nifty50", "today"), ("nifty50_history", "members")):
        s = client.post("/api/scan", json={**scan_body, "universe": which}, headers=AUTH).json()
        assert card[key] == scorecard.scan_line(s)
    assert "free_validations_remaining" not in card  # no free slot taken on an unlimited account


def test_one_card_is_one_validation_and_one_run(carding, monkeypatch):
    """AC18: +1 validation, +1 run (not 2 or 3), +1 total, today active; the
    scans inside record nothing."""
    client, state = carding
    period = core.current_period()
    state["db"].store["users/u1"] = {"quotaPeriod": period, "runsThisPeriod": 4, "totalRuns": 9,
                                    "validationPeriod": period, "validationsThisPeriod": 2}
    calls = []
    real = core.record_run
    monkeypatch.setattr(route, "record_run", lambda *a, **k: calls.append("card") or real(*a, **k))
    monkeypatch.setattr(scans_route, "record_run", lambda *a, **k: calls.append("scan") or real(*a, **k))
    job = client.post("/api/jobs/scorecard", json=BODY, headers=AUTH).json()
    assert job["status"] == "done", job
    u = _user(state)
    assert (u["validationsThisPeriod"], u["runsThisPeriod"], u["totalRuns"]) == (3, 5, 10)
    assert datetime.now(timezone.utc).strftime("%Y-%m-%d") in u["activeDays"]
    assert calls == ["card"]
    assert job["result"]["free_validations_remaining"] == 7


def test_an_unlimited_account_still_counts_one_run(carding):
    client, state = carding
    state["base"]["profile"] = dict(PRO)
    job = client.post("/api/jobs/scorecard", json=BODY, headers=AUTH).json()
    assert job["status"] == "done"
    assert _user(state)["runsThisPeriod"] == 1 and "validationsThisPeriod" not in _user(state)


def _fail_at(monkeypatch, where):
    from fastapi import HTTPException

    def boom(*a, **k):
        raise HTTPException(status_code=503, detail=f"{where} fell over")

    if where == "validation":
        monkeypatch.setattr(route, "_validate_single", boom)
    else:
        real = route.compute_scan
        monkeypatch.setattr(route, "compute_scan",
                            lambda req, uid: boom() if req.universe == where else real(req, uid))


@pytest.mark.parametrize("where", ["validation", "nifty50", "nifty50_history"])
def test_a_card_that_fails_anywhere_gives_the_validation_back_and_counts_no_run(carding, monkeypatch, where):
    """AC19: the validation, either scan."""
    client, state = carding
    _fail_at(monkeypatch, where)
    job = client.post("/api/jobs/scorecard", json=BODY, headers=AUTH).json()
    assert job["status"] == "failed" and job["error_status"] == 503 and where in job["error"]
    assert "result" not in job
    u = _user(state)
    assert u.get("validationsThisPeriod") == 0 and "runsThisPeriod" not in u and "totalRuns" not in u


def test_no_stored_prices_for_a_list_fails_the_card_and_charges_nothing(carding, monkeypatch):
    client, state = carding
    real = universes_load = scans_route.universes.load
    monkeypatch.setattr(scans_route.universes, "load",
                        lambda name: {**real(name), "tickers": ["NOPE.NS"]} if name == "nifty50" else universes_load(name))
    job = client.post("/api/jobs/scorecard", json=BODY, headers=AUTH).json()
    assert job["status"] == "failed" and job["error_status"] == 503
    assert job["error"] == "No stored prices for this index and range yet."
    assert _user(state).get("validationsThisPeriod") == 0 and "runsThisPeriod" not in _user(state)


def test_too_little_history_fails_with_a_400_and_charges_nothing(carding, monkeypatch):
    client, state = carding
    short = data.cached_ohlcv("AAA.NS", "2020-01-01", "2026-01-01").iloc[:30]
    monkeypatch.setattr(core, "fetch_ohlcv", lambda t, s, e: short)
    job = client.post("/api/jobs/scorecard", json=BODY, headers=AUTH).json()
    assert job["status"] == "failed" and job["error_status"] == 400
    assert _user(state).get("validationsThisPeriod") == 0 and "runsThisPeriod" not in _user(state)


def _counters(state):
    u = _user(state)
    return {k: u.get(k) for k in ("validationsThisPeriod", "runsThisPeriod", "totalRuns")}


def test_a_us_stock_is_refused_with_the_contracts_message(carding):
    client, state = carding
    r = client.post("/api/jobs/scorecard", json={**BODY, "ticker": "AAPL"}, headers=AUTH)
    assert r.status_code == 400
    assert r.json()["detail"] == "The scorecard is for Indian stocks only (symbols ending .NS or .BO)."
    assert not _jobs(state) and _counters(state) == {"validationsThisPeriod": None, "runsThisPeriod": None,
                                                     "totalRuns": None}
    # .BO is Indian too: admitted.
    assert client.post("/api/jobs/scorecard", json={**BODY, "ticker": "aaa.bo"}, headers=AUTH).status_code == 202


@pytest.mark.parametrize("case", ["no_token", "bad_token", "suspended", "bad_body", "validation_off",
                                  "validations_used", "runs_used", "contended", "queue_down"])
def test_every_refusal_makes_no_job_and_changes_no_counter(carding, monkeypatch, case):
    """AC20: each row of the contract's error table."""
    client, state = carding
    headers, body = AUTH, BODY
    period = core.current_period()
    expect = {"no_token": 401, "bad_token": 401, "suspended": 403, "bad_body": 422, "validation_off": 402,
              "validations_used": 402, "runs_used": 402, "contended": 409, "queue_down": 503}[case]
    if case == "no_token":
        headers = {}
    elif case == "bad_token":
        headers = {"Authorization": "Basic nope"}
    elif case == "suspended":
        state["base"]["profile"] = dict(SUSPENDED)
    elif case == "bad_body":
        body = {**BODY, "start": "2026-01-01", "end": "2020-01-01"}
    elif case == "validation_off":
        monkeypatch.setattr(core, "FREE_VALIDATIONS_PER_MONTH", 0)
    elif case == "validations_used":
        state["db"].store["users/u1"] = {"validationPeriod": period, "validationsThisPeriod": 10}
    elif case == "runs_used":
        state["db"].store["users/u1"] = {"quotaPeriod": period, "runsThisPeriod": 100}
    elif case == "contended":
        def contended(db, uid, allowance, now=None):
            raise validation_allowance.Contended(uid)
        monkeypatch.setattr(validation_allowance, "reserve", contended)
    elif case == "queue_down":
        monkeypatch.setenv("JOB_QUEUE", "cloudtasks")
        monkeypatch.setattr(jobs, "_cloud_task", lambda job_id: (_ for _ in ()).throw(RuntimeError("down")))
    before = _counters(state)
    r = client.post("/api/jobs/scorecard", json=body, headers=headers)
    assert r.status_code == expect, r.text
    if case == "queue_down":
        # The job was made, then failed at once and gave its slot back.
        (key,) = _jobs(state)
        assert state["db"].store[key]["status"] == "failed"
        assert _counters(state) == {**before, "validationsThisPeriod": 0}
    else:
        assert not _jobs(state)
        assert _counters(state) == before
    if case == "validation_off":
        assert "switched off" in r.json()["detail"]
    if case == "runs_used":
        assert "100 runs" in r.json()["detail"]
    if case == "contended":
        assert r.headers.get("Retry-After")


def test_one_submit_is_one_validation_token_and_no_scan_token(carding, monkeypatch):
    """AC21: the sixth within a minute is a 429 with Retry-After."""
    client, state = carding
    state["base"]["profile"] = dict(PRO)
    monkeypatch.setitem(jobs.HANDLERS, "scorecard", lambda d, uid: {"stub": True})
    seen = []
    real_check = core._check_limit
    monkeypatch.setattr(core, "_check_limit", lambda lim, key, cost=1: seen.append((lim.name, cost)) or real_check(lim, key, cost))
    codes = [client.post("/api/jobs/scorecard", json=BODY, headers=AUTH) for _ in range(6)]
    assert [r.status_code for r in codes] == [202] * 5 + [429]
    assert codes[-1].headers.get("Retry-After")
    assert seen == [("validate", 1)] * 6


def test_the_scans_never_call_the_price_provider(carding, monkeypatch):
    """AC23: the stock's own run may use the provider; the two scans read
    the stored copy only (the fixture makes the provider raise)."""
    client, state = carding
    fetched = []
    monkeypatch.setattr(core, "fetch_ohlcv", lambda t, s, e: fetched.append(t) or data.cached_ohlcv(t, s, e))
    job = client.post("/api/jobs/scorecard", json=BODY, headers=AUTH).json()
    assert job["status"] == "done"
    assert set(fetched) == {"AAA.NS"}


def test_extra_keys_such_as_mode_are_ignored(carding):
    client, _ = carding
    assert client.post("/api/jobs/scorecard", json={**BODY, "mode": "portfolio", "foo": 1}, headers=AUTH).status_code == 202


def test_the_scan_requests_carry_the_runs_settings():
    from schemas import ValidateRequest

    req = ValidateRequest(**{**BODY, "stop_loss": 0.1, "slippage_bps": 5, "split_ratio": 0.8})
    s = route.scan_request(req, "nifty50_history")
    assert (s.universe, s.strategy, s.rule, s.start, s.end) == ("nifty50_history", "rules", req.rule, req.start, req.end)
    assert (s.stop_loss, s.cost_model, s.slippage_bps, s.sides) == (0.1, "auto", 5, req.sides)
    assert s.cost_for("AAA.NS") == req.transaction_cost  # an NSE member pays what the stock does
