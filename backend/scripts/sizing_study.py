"""Study 7: does a better volatility forecast earn more?

    cd backend && .venv/bin/pip install -r requirements-research.txt   # once: scikit-learn
    cd backend && .venv/bin/python scripts/sizing_study.py             # the run; writes the results
    cd backend && .venv/bin/python scripts/sizing_study.py --check     # re-run, exit 1 if a saved figure moved

Every rule here is fixed in planning/research/sizing-plan.md, committed before
the first run. Output: planning/research/sizing.json.

Each stock's position is sized from Study 6's next-week volatility forecast
(target 25% a year, never above 1), reset every 5 trading days and traded at
the next day's close, after India's costs. The one primary test is the Sharpe
ratio of the portfolio sized by Linear-X against the one sized by HAR.
"""

from __future__ import annotations

import json
import math
import pickle
import sys
import tempfile
import time
from multiprocessing import Pool, cpu_count
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import vol_study as vs  # noqa: E402  (sets thread limits and PRICE_CACHE=off first)

import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

H = 5
TARGET = 0.25
RESET_EVERY = 5
COST = 0.001312  # India's charges plus 2 bps slippage, per rupee traded (Study 4)
SIZED = ("recent", "ewma", "garch", "gjr", "har", "harx", "linx", "gbm")
PORTFOLIOS = SIZED + ("hold", "oracle")
PRIMARY, AGAINST = "linx", "har"
BOOT_BLOCK, BOOT_DRAWS, SEED = 22, 5000, 2026
TRACK_WINDOW = 22
HALVES = {"2016-2020": ("2016-01-01", "2021-01-01"), "2021-2025": ("2021-01-01", "2026-01-01")}
OUT = Path(__file__).resolve().parents[2] / "planning" / "research" / "sizing.json"
VOL_JSON = OUT.parent / "vol.json"
SHARPE_TOL = 0.03


def forecasts(panel: dict) -> pd.DataFrame:
    """Study 6's next-week forecasts for 2016-2025, made by its own code."""
    tasks = [(H, y) for y in vs.TEST_YEARS]
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "panel.pkl"
        path.write_bytes(pickle.dumps(panel))
        with Pool(min(cpu_count(), len(tasks)), initializer=vs._init, initargs=(str(path),)) as pool:
            frames = []
            for i, fr in enumerate(pool.imap_unordered(vs.forecast_year, tasks), 1):
                frames.append(fr)
                print(f"  forecasts {i}/{len(tasks)}", flush=True)
    fc = pd.concat(frames, ignore_index=True)
    fc["oracle"] = fc["y"]
    for m in SIZED:
        fc[m] = fc[m].where(np.isfinite(fc[m]) & (fc[m] > 0), vs.FLOOR)
    return fc


def run_sleeve(returns: pd.Series, targets: pd.Series) -> pd.DataFrame:
    """One stock's money: daily return, position and cost.

    returns: the stock's simple daily returns, 2016-2025.
    targets: the position to trade to, on the days a trade happens."""
    stock, cash = 0.0, 1.0
    out_r, out_pos, out_cost = [], [], []
    tgt = targets.to_dict()
    for d, r in returns.items():
        before = stock + cash
        stock *= 1 + r
        value = stock + cash
        cost = 0.0
        if d in tgt:
            # Trade so the position is exactly w of what is left after the cost,
            # never borrowing to pay it.
            w = tgt[d]
            want = w * (value + COST * stock) / (1 + w * COST)
            if want < stock:
                want = w * (value - COST * stock) / (1 - w * COST)
            cost = COST * abs(want - stock)
            stock = want
            cash = value - want - cost
            value = stock + cash
        out_r.append(value / before - 1)
        out_pos.append(stock / value if value > 0 else 0.0)
        out_cost.append(cost / before)
    return pd.DataFrame({"r": out_r, "pos": out_pos, "cost": out_cost}, index=returns.index)


def sleeves(panel: dict, fc: pd.DataFrame) -> dict[str, dict[str, pd.DataFrame]]:
    start, end = pd.Timestamp("2016-01-01"), pd.Timestamp("2026-01-01")
    out: dict[str, dict[str, pd.DataFrame]] = {p: {} for p in PORTFOLIOS}
    for symbol, f in panel.items():
        days = f.index[(f.index >= start) & (f.index < end)]
        if len(days) < 2 * RESET_EVERY:
            continue
        rets = np.exp(f.loc[days, "r"]) - 1
        signal_days = days[::RESET_EVERY]
        trade_of = dict(zip(days[:-1], days[1:]))  # traded at the next day's close
        mine = fc[fc["stock"] == symbol].set_index("date")
        for p in PORTFOLIOS:
            tgt = {}
            for s in signal_days:
                if s not in trade_of:
                    continue
                if p == "hold":
                    w = 1.0
                elif s in mine.index:
                    sigma = math.sqrt(252 * float(mine.at[s, p]))
                    w = min(1.0, TARGET / sigma)
                else:
                    continue  # no forecast that day: keep the position
                tgt[trade_of[s]] = w
            out[p][symbol] = run_sleeve(rets, pd.Series(tgt, dtype=float))
    return out


def sharpe(r: np.ndarray) -> float:
    sd = r.std(ddof=1)
    return float(r.mean() / sd * math.sqrt(252)) if sd > 0 else 0.0


def summary(port: pd.DataFrame) -> dict:
    r = port["r"].to_numpy()
    wealth = np.cumprod(1 + r)
    years = len(r) / 252
    peak = np.maximum.accumulate(wealth)
    return {
        "yearly_return": round(float(wealth[-1] ** (1 / years) - 1), 4),
        "volatility": round(float(r.std(ddof=1) * math.sqrt(252)), 4),
        "sharpe": round(sharpe(r), 4),
        "worst_fall": round(float((wealth / peak - 1).min()), 4),
        "average_position": round(float(port["pos"].mean()), 4),
        "costs_per_year": round(float(port["cost"].sum() / years), 5),
        "rupee_became": round(float(wealth[-1]), 3),
    }


def boot_sharpe_diff(a: np.ndarray, b: np.ndarray) -> dict:
    """Circular block bootstrap of the two daily series together.

    p is two-sided: twice the smaller share of draws on either side of zero."""
    rng = np.random.default_rng(SEED)
    T = len(a)
    n_blocks = math.ceil(T / BOOT_BLOCK)
    starts = rng.integers(0, T, size=(BOOT_DRAWS, n_blocks))
    idx = ((starts[:, :, None] + np.arange(BOOT_BLOCK)[None, None, :]) % T).reshape(BOOT_DRAWS, -1)[:, :T]
    A, B = a[idx], b[idx]
    sa = A.mean(1) / A.std(1, ddof=1)
    sb = B.mean(1) / B.std(1, ddof=1)
    diff = (sa - sb) * math.sqrt(252)
    p = 2 * min(float((diff <= 0).mean()), float((diff >= 0).mean()))
    lo, hi = np.percentile(diff, [2.5, 97.5])
    return {
        "diff": round(sharpe(a) - sharpe(b), 4),
        "ci95": [round(float(lo), 4), round(float(hi), 4)],
        "p": round(min(p, 1.0), 4),
    }


def tracking(sl: dict[str, pd.DataFrame]) -> float:
    """Average distance between each stock's 22-day volatility and 25% a year."""
    per_stock = []
    for df in sl.values():
        r = df["r"].to_numpy()
        n = len(r) // TRACK_WINDOW
        if n == 0:
            continue
        chunks = r[: n * TRACK_WINDOW].reshape(n, TRACK_WINDOW)
        vol = chunks.std(axis=1, ddof=1) * math.sqrt(252)
        per_stock.append(float(np.abs(vol - TARGET).mean()))
    return round(float(np.mean(per_stock)), 4)


def ranks(x: list[float]) -> np.ndarray:
    return pd.Series(x).rank().to_numpy()


def study(panel: dict) -> dict:
    fc = forecasts(panel)
    sl = sleeves(panel, fc)
    ports = {}
    for p in PORTFOLIOS:
        r = pd.DataFrame({s: d["r"] for s, d in sl[p].items()}).mean(axis=1)
        pos = pd.DataFrame({s: d["pos"] for s, d in sl[p].items()}).mean(axis=1)
        cost = pd.DataFrame({s: d["cost"] for s, d in sl[p].items()}).mean(axis=1)
        ports[p] = pd.DataFrame({"r": r, "pos": pos, "cost": cost}).sort_index()

    table = {p: {**summary(ports[p]), "tracking_error": tracking(sl[p])} for p in PORTFOLIOS}
    a, b = ports[PRIMARY]["r"].to_numpy(), ports[AGAINST]["r"].to_numpy()
    primary = boot_sharpe_diff(a, b)
    if primary["p"] < 0.05 and primary["diff"] > 0:
        verdict = "the better forecast earned more"
    elif primary["p"] < 0.05 and primary["diff"] < 0:
        verdict = "the classic forecast earned more"
    else:
        verdict = "no difference shown"

    hold = ports["hold"]["r"].to_numpy()
    vs_hold = {p: boot_sharpe_diff(ports[p]["r"].to_numpy(), hold) for p in PORTFOLIOS if p != "hold"}

    halves = {}
    for name, (s, e) in HALVES.items():
        part = {p: ports[p][(ports[p].index >= s) & (ports[p].index < e)] for p in PORTFOLIOS}
        halves[name] = {
            "sharpe": {p: round(sharpe(part[p]["r"].to_numpy()), 4) for p in PORTFOLIOS},
            "primary": boot_sharpe_diff(part[PRIMARY]["r"].to_numpy(), part[AGAINST]["r"].to_numpy()),
        }

    rank_corr = None
    if VOL_JSON.exists():
        q = json.loads(VOL_JSON.read_text())["results"][str(H)]["table"]
        losses = [q[m]["qlike"] for m in SIZED]
        sharpes = [table[m]["sharpe"] for m in SIZED]
        # Lower loss should go with higher Sharpe: correlate loss ranks with minus Sharpe ranks.
        rq, rs = ranks(losses), ranks([-x for x in sharpes])
        rank_corr = round(float(np.corrcoef(rq, rs)[0, 1]), 4)

    return {
        "days": len(ports["hold"]),
        "stocks": len(sl["hold"]),
        "table": table,
        "primary": {"a": PRIMARY, "b": AGAINST, **primary},
        "verdict": verdict,
        "vs_hold": vs_hold,
        "halves": halves,
        "spearman_loss_vs_sharpe": rank_corr,
    }


def main() -> int:
    check = "--check" in sys.argv
    t0 = time.time()
    panel, info = vs.build_panel(vs.load_raw())
    print(f"{info['stocks']} stocks, {time.time() - t0:.0f}s", flush=True)
    res = study(panel)
    out = {
        "plan": "planning/research/sizing-plan.md",
        "data": {k: info[k] for k in ("stocks", "start", "end")},
        "settings": {
            "horizon": H, "target_vol": TARGET, "reset_every_days": RESET_EVERY, "trade_delay_days": 1,
            "cost_per_rupee_traded": COST, "max_position": 1.0,
            "bootstrap": {"block": BOOT_BLOCK, "draws": BOOT_DRAWS, "seed": SEED},
            "names": {**{m: vs.NAMES[m] for m in SIZED}, "hold": "Holding", "oracle": "Perfect foresight"},
        },
        **res,
    }
    print(json.dumps({"verdict": out["verdict"], "primary": out["primary"],
                      "sharpe": {p: out["table"][p]["sharpe"] for p in PORTFOLIOS}}, indent=2))
    print(f"total {time.time() - t0:.0f}s")
    if check:
        saved = json.loads(OUT.read_text())
        moved = [f"{p} sharpe {saved['table'][p]['sharpe']} -> {out['table'][p]['sharpe']}"
                 for p in PORTFOLIOS if abs(saved["table"][p]["sharpe"] - out["table"][p]["sharpe"]) > SHARPE_TOL]
        if saved["verdict"] != out["verdict"]:
            moved.append(f"verdict {saved['verdict']} -> {out['verdict']}")
        if moved:
            print("MOVED:\n  " + "\n  ".join(moved))
            return 1
        print("all saved Sharpe ratios and the verdict within tolerance")
        return 0
    OUT.write_text(json.dumps(out, indent=2) + "\n")
    print(f"wrote {OUT}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
