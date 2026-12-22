"""Study 5: do Finertia's luck checks catch luck? Graded on made-up stocks.

    cd backend && .venv/bin/python scripts/overfit_study.py           # the run; writes the results
    cd backend && .venv/bin/python scripts/overfit_study.py --check   # re-run, exit 1 if a saved rate moved

Every rule here is fixed in planning/research/overfit-plan.md, committed before
the first run. Output: planning/research/overfit.json.

Made-up stocks are built from real daily returns of the 2011 Nifty 50, drawn
in random order, so no timing rule has an edge on them unless one is planted.
On each, the product's own walk_forward and permutation_test run unchanged,
and the study counts how often each check passes. With no edge every pass is
a false pass; with a planted edge a pass is a detection.
"""

from __future__ import annotations

import json
import math
import os
import sys
import time
from multiprocessing import Pool
from pathlib import Path

import numpy as np
import pandas as pd

os.environ["PRICE_CACHE"] = "off"  # never read or write the production price store
sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from engine import compute_returns  # noqa: E402
from strategies import build_positions  # noqa: E402
from validation import _segment_metrics, permutation_test, walk_forward  # noqa: E402

START, END = "2011-01-01", "2026-01-01"
DAYS = 3750
PER_WORLD = 500
SEED = 2026
TREND_DAYS = 60
WORLDS = {
    # name: (keep drift, planted Sharpe)
    "A0": (False, 0.0),
    "A1": (True, 0.0),
    "B1": (True, 0.5),
    "B2": (True, 1.0),
}
STRATEGIES = ("momentum", "macd", "bollinger")
SIDES = ("long", "both")  # long-only is graded; long-and-short is reported beside it
COST = 0.001
SHUFFLES, SHUFFLE_SEED = 500, 42
CHECKS = ("unseen", "dsr", "pbo", "grid", "t1", "t2", "survives")
OUT = Path(__file__).resolve().parents[2] / "planning" / "research" / "overfit.json"
# How far a re-run rate may move before --check fails: Yahoo revises adjusted
# closes a little, which shifts the raw material, and a borderline stock can
# flip. Rates are out of 500 (or 1,500 pooled), so 0.02 is 10 stocks.
TOLERANCE = 0.02

_RAW: list[np.ndarray] = []


def raw_returns() -> tuple[list[np.ndarray], list[str]]:
    """Daily returns of every 2011 Nifty 50 stock with Yahoo history."""
    import offline_api  # noqa: F401  (fresh download, never production Firestore)
    from data import fetch_ohlcv
    from nifty_universe import START_2011

    out, names = [], []
    for symbol, _, _ in START_2011:
        try:
            close = fetch_ohlcv(symbol, START, END)["Close"]
        except Exception:
            continue
        r = close.pct_change().dropna().to_numpy()
        if len(r) > 250:
            out.append(r)
            names.append(symbol)
    return out, names


def made_up_stock(world: str, i: int) -> pd.Series:
    """One made-up stock's closes. Deterministic in (world, i)."""
    keep_drift, target = WORLDS[world]
    rng = np.random.default_rng([SEED, list(WORLDS).index(world), i])
    source = _RAW[rng.integers(len(_RAW))]
    b = rng.choice(source, size=DAYS, replace=True)
    if not keep_drift:
        b = b - b.mean()
    if target > 0:
        a = target / math.sqrt(252) * b.std()
        r = np.empty(DAYS)
        trailing = 0.0  # sum of the previous TREND_DAYS returns
        for t in range(DAYS):
            push = a * np.sign(trailing) if t >= TREND_DAYS else 0.0
            r[t] = max(b[t] + push, -0.99)
            trailing += r[t]
            if t >= TREND_DAYS:
                trailing -= r[t - TREND_DAYS]
        b = r
    index = pd.bdate_range("2011-01-03", periods=DAYS)
    return pd.Series(100 * np.cumprod(1 + b), index=index)


def _holding_sharpe(returns: pd.Series) -> float:
    return _segment_metrics(pd.Series(1.0, index=returns.index), returns, 0.0)["sharpe_ratio"]


def grade_one(close: pd.Series, strategy: str, sides: str, seed: int) -> dict:
    """Every check on one made-up stock, as the product computes it."""
    base = {"long_only": sides == "long"}
    returns = compute_returns(close)
    wf = walk_forward(close, COST, strategy, base_params=base, seed=seed)
    b = wf["boundary"]
    is_sl, oos_sl = slice(0, b["is_end"]), slice(b["oos_start"], len(close))

    hold_is = _holding_sharpe(returns.iloc[is_sl])
    hold_oos = _holding_sharpe(returns.iloc[oos_sl])
    pick_is = wf["best_in_sample"]["sharpe_ratio"]
    pick_oos = wf["best_out_of_sample"]["sharpe_ratio"]
    dsr = wf["deflated"].get("deflated_sharpe_ratio")
    pbo = wf["overfitting"].get("pbo")

    # T1: what the product runs today, the strategy's default settings over
    # the whole period. T2: the walk-forward's pick, unseen years only.
    default_pos = build_positions(close, strategy, base)
    t1 = permutation_test(default_pos, returns, COST, SHUFFLES, SHUFFLE_SEED)["p_value"]
    pick_pos = build_positions(close, strategy, {**base, **wf["best_params"]})
    t2 = permutation_test(
        pick_pos.iloc[oos_sl], returns.iloc[oos_sl], COST, SHUFFLES, SHUFFLE_SEED
    )["p_value"]

    passes = {
        "unseen": pick_oos > hold_oos,
        "dsr": dsr is not None and dsr > 0.95,
        "pbo": pbo is not None and pbo < 0.5,
        "grid": wf["snooping"].get("verdict") == "grid_beats_benchmark",
        "t1": t1 < 0.05,
        "t2": t2 < 0.05,
    }
    passes["survives"] = (
        pick_is > hold_is and passes["unseen"] and passes["t2"] and passes["dsr"] and passes["pbo"]
    )
    return {
        "passes": passes,
        "pick_oos": pick_oos,
        "hold_oos": hold_oos,
        "pbo": pbo,
        "dsr_computable": dsr is not None,
        "pbo_computable": pbo is not None,
    }


def _init(raw: list[np.ndarray]) -> None:
    global _RAW
    _RAW = raw


def _task(job: tuple[str, int]) -> tuple[str, int, dict]:
    world, i = job
    close = made_up_stock(world, i)
    out = {}
    for sides in SIDES:
        for strategy in STRATEGIES:
            out[f"{sides}/{strategy}"] = grade_one(close, strategy, sides, seed=i)
    return world, i, out


def wilson(k: int, n: int, z: float = 1.96) -> list[float]:
    if n == 0:
        return [float("nan"), float("nan")]
    p = k / n
    centre = (p + z * z / (2 * n)) / (1 + z * z / n)
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / (1 + z * z / n)
    return [round(centre - half, 4), round(centre + half, 4)]


def rate(rows: list[dict], check: str) -> dict:
    k = sum(r["passes"][check] for r in rows)
    n = len(rows)
    return {"passed": k, "of": n, "rate": round(k / n, 4), "ci95": wilson(k, n)}


def summarise(results: dict) -> dict:
    """Pass rates for every world × sides × strategy (and pooled), per check."""
    table = {}
    for world in WORLDS:
        for sides in SIDES:
            pooled = []
            for strategy in STRATEGIES:
                rows = [results[world][i][f"{sides}/{strategy}"] for i in range(PER_WORLD)]
                pooled += rows
                table[f"{world}/{sides}/{strategy}"] = _block(rows)
            table[f"{world}/{sides}/all"] = _block(pooled)
    return table


def _block(rows: list[dict]) -> dict:
    pbos = [r["pbo"] for r in rows if r["pbo"] is not None]
    return {
        **{c: rate(rows, c) for c in CHECKS},
        "median_pick_oos_sharpe": round(float(np.median([r["pick_oos"] for r in rows])), 4),
        "median_holding_oos_sharpe": round(float(np.median([r["hold_oos"] for r in rows])), 4),
        "median_pbo": round(float(np.median(pbos)), 4) if pbos else None,
        "dsr_not_computable": sum(not r["dsr_computable"] for r in rows),
        "pbo_not_computable": sum(not r["pbo_computable"] for r in rows),
    }


def readings(table: dict) -> dict:
    """The plan's rules, word for word, applied to the long-only run."""
    scopes = (*STRATEGIES, "all")
    out = {"too_lenient": [], "dsr_too_lenient_in_A0": [], "survives_letting_noise_through": []}
    for world in ("A0", "A1"):
        for scope in scopes:
            block = table[f"{world}/long/{scope}"]
            for check in ("t1", "t2", "grid"):
                if block[check]["ci95"][0] > 0.05:
                    out["too_lenient"].append(f"{check} {world} {scope}")
            if block["survives"]["ci95"][0] > 0.01:
                out["survives_letting_noise_through"].append(f"{world} {scope}")
    for scope in scopes:
        if table[f"A0/long/{scope}"]["dsr"]["ci95"][0] > 0.05:
            out["dsr_too_lenient_in_A0"].append(scope)
    pbo_a0 = table["A0/long/all"]["pbo"]["rate"]
    out["pbo_A0_pass_rate"] = pbo_a0
    out["pbo_not_a_test_on_its_own"] = pbo_a0 >= 0.30
    return out


def study(raw: list[np.ndarray], workers: int) -> dict:
    jobs = [(w, i) for w in WORLDS for i in range(PER_WORLD)]
    results: dict = {w: {} for w in WORLDS}
    with Pool(workers, initializer=_init, initargs=(raw,)) as pool:
        for world, i, out in pool.imap_unordered(_task, jobs, chunksize=4):
            results[world][i] = out
    table = summarise(results)
    return {"table": table, "readings": readings(table)}


def _rates(d: dict) -> dict:
    return {
        f"{key}/{c}": block[c]["rate"]
        for key, block in d["table"].items()
        for c in CHECKS
    }


def main() -> int:
    check = "--check" in sys.argv
    t0 = time.time()
    raw, names = raw_returns()
    workers = os.cpu_count() or 4
    result = study(raw, workers)
    payload = {
        "plan": "planning/research/overfit-plan.md",
        "raw_material": {"stocks": len(names), "symbols": names, "start": START, "end": END},
        "settings": {
            "days": DAYS, "per_world": PER_WORLD, "seed": SEED, "trend_days": TREND_DAYS,
            "worlds": {w: {"keep_drift": d, "planted_sharpe": s} for w, (d, s) in WORLDS.items()},
            "cost": COST, "shuffles": SHUFFLES, "shuffle_seed": SHUFFLE_SEED,
        },
        **result,
    }
    print(f"{len(names)} stocks of raw material, {time.time() - t0:.0f}s")
    print(json.dumps(result["readings"], indent=2))

    if not check:
        OUT.write_text(json.dumps(payload, indent=1) + "\n")
        print(f"wrote {OUT}")
        return 0

    saved = _rates(json.loads(OUT.read_text()))
    fresh = _rates(payload)
    moved = {k: (saved[k], fresh.get(k)) for k in saved if abs(saved[k] - fresh.get(k, -9)) > TOLERANCE}
    if moved:
        print(f"{len(moved)} rates moved more than {TOLERANCE}: {moved}")
        return 1
    print(f"all {len(saved)} rates within {TOLERANCE} of the saved run")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
