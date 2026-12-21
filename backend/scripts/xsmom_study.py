"""Study 3: 12–1 month momentum ranking on the 2011 Nifty 50.

    cd backend && .venv/bin/python scripts/xsmom_study.py           # the run; writes the results
    cd backend && .venv/bin/python scripts/xsmom_study.py --check   # re-run, exit 1 if a saved figure moved

Every rule here is fixed in planning/research/xsmom-plan.md, committed before
the first run. Output: planning/research/xsmom.json.

Monthly, at the month-end close: rank every stock with 12 months of history
by its return from 12 months back to 1 month back, buy the top third in equal
weight, hold to the next month end. Compared with all rankable stocks in
equal weight. India's per-side charges are paid on turnover by every
portfolio.
"""

from __future__ import annotations

import json
import math
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))

import offline_api  # noqa: E402,F401  (sets PRICE_CACHE=off before data is imported)
from nifty_universe import START_2011  # noqa: E402

from data import fetch_ohlcv  # noqa: E402
from fees import per_side  # noqa: E402

START, END = "2011-01-01", "2026-01-01"
COST = per_side("india", 2.0)
LOOKBACKS = (12, 9, 6)  # 12 is the test; 6 and 9 are the robustness check
NW_LAGS = 3
BOOT_BLOCK, BOOT_N, SEED = 6, 2000, 2026
HALVES = (("2012-01-01", "2018-12-31"), ("2019-01-01", "2025-12-31"))
OUT = Path(__file__).resolve().parents[2] / "planning" / "research" / "xsmom.json"
# How far a re-run figure may move before --check fails: Yahoo revises
# adjusted closes a little when a new dividend is paid.
TOLERANCE = 0.01


def month_end_closes() -> tuple[pd.DataFrame, list[dict]]:
    closes, missing = {}, []
    for symbol, name, note in START_2011:
        if symbol is None:
            missing.append({"name": name, "note": note})
            continue
        c = fetch_ohlcv(symbol, START, END)["Close"]
        closes[symbol] = c.resample("ME").last()
    return pd.DataFrame(closes).sort_index(), missing


def run(prices: pd.DataFrame, lookback: int) -> dict:
    """Monthly net returns of Winners, Losers and the benchmark, plus the
    winners' weights, for one lookback."""
    rets = prices.pct_change(fill_method=None)
    signal = prices.shift(1) / prices.shift(lookback) - 1
    months = prices.index
    books = {"winners": {}, "losers": {}, "benchmark": {}}
    held = {k: pd.Series(dtype=float) for k in books}
    weights_log, missing_returns = [], 0
    for i in range(lookback, len(months) - 1):
        s = signal.iloc[i].dropna()
        # A stock must also trade in the month it would be held.
        s = s[prices.iloc[i][s.index].notna()]
        if len(s) < 9:
            continue
        ranked = s.sort_values(ascending=False)
        k = round(len(ranked) / 3)
        targets = {
            "winners": ranked.index[:k],
            "losers": ranked.index[-k:],
            "benchmark": ranked.index,
        }
        nxt = rets.iloc[i + 1]
        for name, names in targets.items():
            w = pd.Series(1.0 / len(names), index=names)
            turnover = w.sub(held[name], fill_value=0).abs().sum()
            r = nxt.reindex(names)
            missing_returns += int(r.isna().sum()) if name == "benchmark" else 0
            gross = float((w * r.fillna(0.0)).sum())
            books[name][months[i + 1]] = gross - turnover * COST
            # The weights drift with the month's returns before the next rebalance.
            drifted = w * (1 + r.fillna(0.0))
            held[name] = drifted / drifted.sum()
        weights_log.append((months[i + 1], list(targets["winners"]), nxt.reindex(targets["winners"]).fillna(0.0)))
    out = {k: pd.Series(v) for k, v in books.items()}
    out["winner_months"] = weights_log
    out["missing_returns"] = missing_returns
    return out


def newey_west_t(x: np.ndarray, lags: int = NW_LAGS) -> float:
    x = np.asarray(x, float)
    n, e = len(x), x - x.mean()
    s = e @ e / n
    for lag in range(1, lags + 1):
        s += 2 * (1 - lag / (lags + 1)) * (e[lag:] @ e[:-lag]) / n
    return float(x.mean() / math.sqrt(s / n))


def block_bootstrap_ci(x: np.ndarray, block: int = BOOT_BLOCK, n: int = BOOT_N, seed: int = SEED) -> list[float]:
    """95% interval for 12 x the mean, stationary bootstrap (Politis-Romano)."""
    rng = np.random.default_rng(seed)
    x = np.asarray(x, float)
    size, p = len(x), 1.0 / block
    means = np.empty(n)
    for b in range(n):
        idx = np.empty(size, int)
        idx[0] = rng.integers(size)
        for t in range(1, size):
            idx[t] = rng.integers(size) if rng.random() < p else (idx[t - 1] + 1) % size
        means[b] = x[idx].mean() * 12
    return [round(float(np.percentile(means, 2.5)), 4), round(float(np.percentile(means, 97.5)), 4)]


def summary(r: pd.Series) -> dict:
    eq = (1 + r).cumprod()
    years = len(r) / 12
    vol = float(r.std(ddof=1) * math.sqrt(12))
    ann = float(eq.iloc[-1] ** (1 / years) - 1)
    return {
        "annual_return": round(ann, 4),
        "volatility": round(vol, 4),
        "sharpe": round(float(r.mean() * 12 / vol), 3) if vol else None,
        "worst_fall": round(float((eq / eq.cummax() - 1).min()), 4),
        "growth_of_1": round(float(eq.iloc[-1]), 3),
    }


def excess(a: pd.Series, b: pd.Series) -> dict:
    e = (a - b).dropna()
    return {
        "months": len(e),
        "annual_mean": round(float(e.mean() * 12), 4),
        "t_newey_west": round(newey_west_t(e.to_numpy()), 2),
        "ci95_annual": block_bootstrap_ci(e.to_numpy()),
        "share_of_months_ahead": round(float((e > 0).mean()), 3),
    }


def carried_by(months: list) -> list[dict]:
    """Each stock's summed contribution to the Winners' gross return."""
    total: dict[str, float] = {}
    count: dict[str, int] = {}
    for _, names, r in months:
        for t in names:
            total[t] = total.get(t, 0.0) + float(r[t]) / len(names)
            count[t] = count.get(t, 0) + 1
    rows = sorted(total, key=total.get, reverse=True)
    return [{"symbol": t, "contribution": round(total[t], 4), "months_held": count[t]} for t in rows]


def study(prices: pd.DataFrame) -> dict:
    result = {}
    for lb in LOOKBACKS:
        b = run(prices, lb)
        row = {
            "first_month": b["winners"].index[0].strftime("%Y-%m"),
            "last_month": b["winners"].index[-1].strftime("%Y-%m"),
            "portfolios": {k: summary(b[k]) for k in ("winners", "losers", "benchmark")},
            "winners_vs_benchmark": excess(b["winners"], b["benchmark"]),
            "winners_minus_losers": excess(b["winners"], b["losers"]),
            "halves": {},
            "missing_returns": b["missing_returns"],
        }
        for lo, hi in HALVES:
            w, m = b["winners"][lo:hi], b["benchmark"][lo:hi]
            row["halves"][f"{lo[:4]}-{hi[:4]}"] = {
                "winners": summary(w), "benchmark": summary(m), "winners_vs_benchmark": excess(w, m),
            }
        if lb == 12:
            c = carried_by(b["winner_months"])
            row["carried_by"] = {"top": c[:5], "bottom": c[-5:]}
        result[f"lookback_{lb}"] = row
    return result


def verdict(r: dict) -> str:
    """The plan's rule, word for word: worked if t > 2 and the excess is
    positive in both halves; did not work if t < 2 or the sign flips."""
    t = r["winners_vs_benchmark"]["t_newey_west"]
    signs = {v["winners_vs_benchmark"]["annual_mean"] > 0 for v in r["halves"].values()}
    if t > 2 and signs == {True}:
        return "worked"
    if t < 2 or len(signs) > 1:
        return "did not work"
    return "not shown either way"


def flat(d, prefix=""):
    for k, v in d.items():
        if isinstance(v, dict):
            yield from flat(v, f"{prefix}{k}.")
        elif isinstance(v, (int, float)) and not isinstance(v, bool):
            yield f"{prefix}{k}", v


def main() -> int:
    prices, missing = month_end_closes()
    res = study(prices)
    res["lookback_12"]["verdict"] = verdict(res["lookback_12"])
    doc = {"generated": time.strftime("%Y-%m-%d"), "start": START, "end": END, "cost_per_side": round(COST, 6),
           "stocks_with_data": prices.shape[1], "missing_from_yahoo": missing, "results": res}
    print(json.dumps(res["lookback_12"], indent=1))
    for lb in (9, 6):
        print(lb, res[f"lookback_{lb}"]["winners_vs_benchmark"])
    if "--check" in sys.argv:
        saved = dict(flat(json.loads(OUT.read_text())["results"]))
        moved = [(k, saved[k], v) for k, v in flat(res) if k in saved and abs(saved[k] - v) > TOLERANCE * max(1, abs(saved[k]))]
        for k, a, b in moved:
            print("moved:", k, a, "->", b)
        return 1 if moved else 0
    OUT.write_text(json.dumps(doc, indent=1) + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
