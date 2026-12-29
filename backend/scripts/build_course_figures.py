"""Write the numbers the guided course at /learn/judge-a-trading-rule quotes.

The course walks a reader through one stock and a few simple rules, and tells
them what they should see at each step. Those expected numbers are produced
here, by the same functions the API calls (backtest `_compute`, validation
`_validate_single`, and the scan's `scan_one` + `summarise`), so the page can
never describe a result the engine does not give.

    cd backend && PYTHONPATH=. .venv/bin/python scripts/build_course_figures.py          # rewrite the JSON
    cd backend && PYTHONPATH=. .venv/bin/python scripts/build_course_figures.py --check  # exit 1 if it would change

Prices come from the local price cache / Yahoo through `api.core.fetch_ohlcv`,
like a live run, so this is not run in CI (prices are not committed). A Yahoo
revision can move a figure slightly; re-run, look at the diff, and commit.
Output: frontend/src/lib/courseFigures.json, read by
frontend/src/pages/learn/course.jsx.
"""

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import universes  # noqa: E402
from api import core  # noqa: E402
from api.routes.backtests import _compute  # noqa: E402
from api.routes.validations import _validate_single  # noqa: E402
from scan import scan_one, summarise  # noqa: E402
from schemas import BacktestRequest, ScanRequest, ValidateRequest  # noqa: E402

OUT = Path(__file__).resolve().parents[2] / "frontend" / "src" / "lib" / "courseFigures.json"

TICKER = "RELIANCE.NS"
SETUP = dict(start="2015-01-01", end="2024-12-31", strategy="rules", cost_model="auto", slippage_bps=2, sizing="fixed")


def _side(left, op, right):
    return {"all": [{"left": left, "op": op, "right": right}]}


CLOSE = {"ind": "close"}
RULES = {
    "sma200": {
        "label": "200-day average",
        "rule": {"direction": "long", "entry": _side(CLOSE, ">", {"ind": "sma", "n": 200}),
                 "exit": _side(CLOSE, "<", {"ind": "sma", "n": 200})},
        "scan": True, "validate": True,
    },
    "rsi_dip": {
        "label": "Buy the dip",
        "rule": {"direction": "long", "entry": _side({"ind": "rsi", "n": 14}, "<", {"value": 30}),
                 "exit": _side({"ind": "rsi", "n": 14}, ">", {"value": 50})},
        "scan": True, "validate": True,
    },
    "breakout": {
        "label": "Breakout",
        "rule": {"direction": "long", "entry": _side(CLOSE, ">=", {"ind": "highest", "n": 50}),
                 "exit": _side(CLOSE, "<=", {"ind": "lowest", "n": 20})},
        "scan": True, "validate": True,
    },
    "rsi_fast": {
        "label": "Fast dip (RSI 2 days)",
        "rule": {"direction": "long", "entry": _side({"ind": "rsi", "n": 2}, "<", {"value": 10}),
                 "exit": _side({"ind": "rsi", "n": 2}, ">", {"value": 70})},
        "scan": False, "validate": False,
    },
}

# VerdictCard.jsx: each check's verdict -> tone. Only "gain" counts as passed,
# "faint" is not counted at all.
TONES = {
    "wf": {"held_up": "gain", "weakened": "warn", "overfit": "loss", "failed": "loss", "inconclusive": "faint"},
    "rolling": {"consistent": "gain", "regime_dependent": "warn", "failed": "loss"},
    "deflated": {"significant": "gain", "marginal": "warn", "not_significant": "loss", "noise": "loss",
                 "inconclusive": "faint"},
    "snooping": {"grid_beats_benchmark": "gain", "weak_evidence": "warn", "no_evidence": "loss"},
}


def verdict_card(d):
    """The count and badge VerdictCard.jsx shows for a user's own rule."""
    wf = d["walk_forward"]
    tones = {"Unseen data": TONES["wf"].get(wf.get("verdict"), "faint")}
    r = d.get("rolling_walk_forward")
    if r and r.get("computable") is not False:
        tones["Every split"] = TONES["rolling"].get(r["verdict"], "faint")
    if (wf.get("deflated") or {}).get("computable"):
        tones["Above zero"] = TONES["deflated"].get(wf["deflated"]["verdict"], "faint")
    if (wf.get("snooping") or {}).get("computable"):
        tones["Against holding"] = TONES["snooping"].get(wf["snooping"]["verdict"], "faint")
    if d.get("permutation"):
        tones["Timing vs luck"] = "gain" if d["permutation"]["significant"] else "loss"
    counted = [t for t in tones.values() if t != "faint"]
    passed = counted.count("gain")
    failed = counted.count("loss")
    if tones["Unseen data"] == "loss" or failed * 2 >= len(counted):
        badge = "Not proven"
    elif failed or counted.count("warn"):
        badge = "Mixed"
    else:
        badge = "Holds up"
    return {"passed": passed, "counted": len(counted), "badge": badge, "checks": tones}


def scan(rule, which, frames):
    req = ScanRequest(universe=which, rule=rule, **SETUP)
    u = universes.load(which)
    tasks, unpriced = [(t, None, None) for t in u["tickers"]], []
    if "companies" in u:  # members at the time: one task per membership spell (api/routes/scans.py)
        tasks = []
        for c in u["companies"]:
            for a, b in c["spells"]:
                lo, hi = max(a, req.start), min(b or req.end, req.end)
                if lo >= hi:
                    continue
                if not c["priced"]:
                    unpriced.append(c["ticker"])
                    continue
                tasks.append((c["ticker"], lo, hi))
    rows = []
    for t, lo, hi in tasks:
        try:
            if t not in frames:
                frames[t] = core.fetch_ohlcv(t, req.start, req.end)[["Close"]].copy()
        except Exception as e:  # noqa: BLE001 — the scan skips an unpriced ticker the same way
            rows.append({"ticker": t, "status": "skipped", "reason": str(e)})
            continue
        rows.append(scan_one(req, t, frames[t], lo, hi))
    rows += [{"ticker": x, "status": "skipped", "reason": "unpriced"} for x in unpriced]
    s = summarise(rows)
    keep = ("stocks", "ran", "skipped", "made_money", "ahead_of_holding", "tested_against_holding",
            "beats_holding", "expected_by_chance", "survives_correction", "median_sharpe")
    out = {k: (round(s[k], 4) if isinstance(s[k], float) else s[k]) for k in keep}
    out["beat"] = sorted(r["ticker"] for r in rows if r.get("status") == "ok" and r.get("beats_holding"))
    return out


def r4(x):
    return None if x is None else round(float(x), 4)


def r6(x):  # costs are fractions of a trade; six places keep whole basis points exact
    return None if x is None else round(float(x), 6)


def build():
    frames, out = {}, {"ticker": TICKER, **{k: SETUP[k] for k in ("start", "end", "cost_model", "slippage_bps")},
                       "rules": {}}
    prices = core.fetch_ohlcv(TICKER, SETUP["start"], SETUP["end"])
    for key, spec in RULES.items():
        rule = spec["rule"]
        req = BacktestRequest(ticker=TICKER, rule=rule, **SETUP)
        m, full = _compute(req, prices)
        cs = full["cost_sensitivity"]
        entry = {
            "label": spec["label"], "rule": rule,
            "total_return": r4(m["total_return"]), "trades": m["num_trades"], "max_drawdown": r4(m["max_drawdown"]),
            "cost": {"assumed": r6(cs["assumed_cost"]), "breakeven": r6(cs.get("breakeven_cost")),
                     "headroom": r4(cs.get("headroom")),
                     "status": cs["status"]},
        }
        if spec["validate"]:
            v = _validate_single(ValidateRequest(ticker=TICKER, rule=rule, **SETUP))
            wf, rw = v["walk_forward"], v["rolling_walk_forward"]
            entry["validation"] = {
                **verdict_card(v),
                "earlier": r4(wf["best_in_sample"]["total_return"]),
                "later": r4(wf["best_out_of_sample"]["total_return"]),
                "splits_held": rw.get("verdict_counts", {}).get("held_up", 0), "splits": rw.get("n_folds"),
                "vs_holding_a_year": r4(wf["snooping"]["best"]["excess_return_annualised"]),
                "timing_p": r4(v["permutation"]["p_value"]),
            }
        if spec["scan"]:
            entry["today"] = scan(rule, "nifty50", frames)
            entry["members"] = scan(rule, "nifty50_history", frames)
        out["rules"][key] = entry
    first, last = float(prices["Close"].iloc[0]), float(prices["Close"].iloc[-1])
    # Holding, as the backtest reports it (same bars, no costs on a buy-and-hold).
    out["holding_total_return"] = r4(full["equity_curve"][-1]["benchmark"] / full["equity_curve"][0]["benchmark"] - 1) \
        if full.get("equity_curve") and "benchmark" in full["equity_curve"][0] else r4(last / first - 1)
    return out


def main():
    data = build()
    text = json.dumps(data, indent=1, sort_keys=True) + "\n"
    if "--check" in sys.argv:
        same = OUT.exists() and OUT.read_text() == text
        print("courseFigures.json up to date" if same else "courseFigures.json would change")
        sys.exit(0 if same else 1)
    OUT.write_text(text)
    print(f"wrote {OUT}")


if __name__ == "__main__":
    main()
