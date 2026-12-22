"""Study 8: a survivorship-free Nifty 500, and how much the shortcut costs.

    cd backend && .venv/bin/python scripts/nifty500_study.py           # the run; writes the results
    cd backend && .venv/bin/python scripts/nifty500_study.py --check   # re-run on fresh prices, exit 1 if a figure moved

Every rule here is fixed in planning/research/nifty500-plan.md, committed
before the first run. Output: planning/research/nifty500.json.

1. Coverage: for every company in the Nifty 500 at any time in 2015-2025, how
   many of its member-months Yahoo can price.
2. Survivorship bias: equal-weight monthly portfolios of the point-in-time
   members against today's (31 Dec 2025) members held back, 2015-2025.
"""

from __future__ import annotations

import json
import math
import os
import pickle
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np
import pandas as pd

os.environ["PRICE_CACHE"] = "off"  # never read or write the production price store
sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from universe import all_companies, members, spells, tickers_ever  # noqa: E402

START, END = "2015-01-01", "2026-01-01"
PRICE_START = "2014-11-01"  # two months before the window, for the first month's return
TODAY = "2025-12-31"
MIN_CLOSES = 15
COST = 0.001312  # India's charges plus 2 bps slippage, per rupee traded (Study 4)
BOOT_BLOCK, BOOT_DRAWS, SEED = 6, 5000, 2026
HALVES = {"2015-2020": ("2015-01-01", "2021-01-01"), "2021-2025": ("2021-01-01", "2026-01-01")}
INDEX = "^CRSLDX"
OUT = Path(__file__).resolve().parents[2] / "planning" / "research" / "nifty500.json"
COVER_TOL, DIFF_TOL = 0.01, 0.003


# ---------------------------------------------------------------- prices


def _one(symbol: str) -> tuple[str, str | None, pd.Series | None]:
    from data import fetch_ohlcv

    for t in tickers_ever(symbol):
        try:
            close = fetch_ohlcv(f"{t}.NS", PRICE_START, END)["Close"].astype(float)
        except Exception:
            continue
        close = close[close > 0].dropna()
        if len(close) > 0:
            return symbol, t, close
    return symbol, None, None


def load_prices(companies: list[str]) -> dict:
    """Fresh download. NIFTY500_RAW_CACHE (a pickle path) keeps one download
    across development runs; --check never uses it."""
    cache = os.environ.get("NIFTY500_RAW_CACHE")
    if cache and "--check" not in sys.argv and Path(cache).exists():
        return pickle.loads(Path(cache).read_bytes())
    import offline_api  # noqa: F401  (fresh download, never production Firestore)

    out = {"close": {}, "ticker": {}}
    with ThreadPoolExecutor(6) as pool:
        for i, (sym, t, close) in enumerate(pool.map(_one, companies), 1):
            if close is not None:
                out["close"][sym] = close
                out["ticker"][sym] = t
            if i % 100 == 0:
                print(f"  prices {i}/{len(companies)}", flush=True)
    # Yahoo sometimes answers "no data" under load: retry every miss one at a
    # time, twice, with a pause, before counting it as not covered.
    for attempt in (1, 2):
        missing = [s for s in companies if s not in out["close"]]
        print(f"  retry {attempt}: {len(missing)} missing", flush=True)
        for s in missing:
            time.sleep(0.5)
            sym, t, close = _one(s)
            if close is not None:
                out["close"][sym] = close
                out["ticker"][sym] = t
    try:
        from data import fetch_ohlcv

        out["index"] = fetch_ohlcv(INDEX, PRICE_START, END)["Close"].astype(float)
    except Exception:
        out["index"] = None
    if cache and "--check" not in sys.argv:
        Path(cache).write_bytes(pickle.dumps(out))
    return out


# ---------------------------------------------------------------- monthly panel


def monthly(prices: dict, months: pd.PeriodIndex) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Monthly returns and the covered flag (at least MIN_CLOSES closes)."""
    rets, cover = {}, {}
    for sym, close in prices["close"].items():
        per = close.index.to_period("M")
        counts = close.groupby(per).size()
        last = close.groupby(per).last()
        last = last.reindex(pd.period_range(last.index.min(), last.index.max(), freq="M"))
        r = last / last.shift(1) - 1
        cov = counts.reindex(months).fillna(0) >= MIN_CLOSES
        rets[sym] = r.reindex(months)
        cover[sym] = cov
    R = pd.DataFrame(rets)
    C = pd.DataFrame(cover).fillna(False)
    # A month's return needs the month covered and a close at the end of the month before.
    R = R.where(C)
    return R, C


def member_matrix(companies: list[str], months: pd.PeriodIndex) -> pd.DataFrame:
    """M[m, s] = member at the last day of the month before m (portfolio rule)
    -- and, for coverage, at any day of m (see coverage())."""
    rows = {}
    for m in months:
        prev_end = (m - 1).to_timestamp(how="end").normalize()
        rows[m] = members(prev_end)
    return pd.DataFrame({s: [s in rows[m] for m in months] for s in companies}, index=months)


def member_in_month(companies: list[str], months: pd.PeriodIndex) -> pd.DataFrame:
    """True if the company was a member on any day of the month."""
    iv = spells()
    out = pd.DataFrame(False, index=months, columns=companies)
    for r in iv.itertuples():
        if r.current_symbol not in out.columns:
            continue
        a, b = pd.Timestamp(r.start), pd.Timestamp(r.end) - pd.Timedelta(days=1)
        for m in months:
            if m.start_time <= b and m.end_time >= a:
                out.at[m, r.current_symbol] = True
    return out


# ---------------------------------------------------------------- portfolios


def portfolio(R: pd.DataFrame, eligible: pd.DataFrame) -> tuple[pd.Series, pd.Series, pd.Series]:
    """Equal-weight monthly returns, number held, and turnover (money traded
    as a share of the portfolio at each rebalance)."""
    rets, n_held, turnover = [], [], []
    prev_w = None
    for m in R.index:
        ok = eligible.loc[m] & R.loc[m].notna()
        names = ok[ok].index
        n = len(names)
        w = pd.Series(1.0 / n, index=names) if n else pd.Series(dtype=float)
        if prev_w is None:
            t = 1.0
        else:
            t = float(w.sub(prev_w, fill_value=0.0).abs().sum())
        r = float((w * R.loc[m, names]).sum()) if n else 0.0
        # Drifted weights at month end, for next month's turnover.
        grown = w * (1 + R.loc[m, names])
        prev_w = grown / grown.sum() if n and grown.sum() > 0 else pd.Series(dtype=float)
        rets.append(r)
        n_held.append(n)
        turnover.append(t)
    return pd.Series(rets, index=R.index), pd.Series(n_held, index=R.index), pd.Series(turnover, index=R.index)


def cagr(r: pd.Series) -> float:
    w = float(np.prod(1 + r.to_numpy()))
    return w ** (12 / len(r)) - 1 if w > 0 else -1.0


def stats(r: pd.Series) -> dict:
    x = r.to_numpy()
    wealth = np.cumprod(1 + x)
    return {
        "yearly_return": round(cagr(r), 4),
        "volatility": round(float(x.std(ddof=1) * math.sqrt(12)), 4),
        "worst_fall": round(float((wealth / np.maximum.accumulate(wealth) - 1).min()), 4),
        "rupee_became": round(float(wealth[-1]), 3),
    }


def boot_cagr_diff(a: pd.Series, b: pd.Series) -> dict:
    """Circular block bootstrap of the monthly pairs; a minus b in yearly return."""
    rng = np.random.default_rng(SEED)
    A, B = a.to_numpy(), b.to_numpy()
    T = len(A)
    nb = math.ceil(T / BOOT_BLOCK)
    starts = rng.integers(0, T, size=(BOOT_DRAWS, nb))
    idx = ((starts[:, :, None] + np.arange(BOOT_BLOCK)[None, None, :]) % T).reshape(BOOT_DRAWS, -1)[:, :T]
    ga = np.prod(1 + A[idx], axis=1) ** (12 / T) - 1
    gb = np.prod(1 + B[idx], axis=1) ** (12 / T) - 1
    d = ga - gb
    lo, hi = np.percentile(d, [2.5, 97.5])
    return {"diff": round(cagr(a) - cagr(b), 4), "ci95": [round(float(lo), 4), round(float(hi), 4)]}


# ---------------------------------------------------------------- study


def study(prices: dict) -> dict:
    companies = all_companies(START, END)
    months = pd.period_range(START, "2025-12", freq="M")
    R, C = monthly(prices, months)
    R = R.reindex(columns=companies)
    C = C.reindex(columns=companies).fillna(False).astype(bool)

    # 1. Coverage of member-months.
    inm = member_in_month(companies, months)
    covered = inm & C
    total, cov = int(inm.values.sum()), int(covered.values.sum())
    by_year = {}
    for y in range(2015, 2026):
        sel = [m for m in months if m.year == y]
        t, c = int(inm.loc[sel].values.sum()), int(covered.loc[sel].values.sum())
        by_year[str(y)] = round(c / t, 4)
    iv = spells()
    last_end = iv.groupby("current_symbol")["end"].max()
    left = [s for s in companies if last_end[s] <= pd.Timestamp(END)]
    stayed = [s for s in companies if s not in left]

    def share(cols):
        t = int(inm[cols].values.sum())
        return {"companies": len(cols), "member_months": t, "covered": round(int(covered[cols].values.sum()) / t, 4)}

    uncovered = (inm & ~C).sum().sort_values(ascending=False)
    never = [s for s in companies if s not in prices["close"]]
    coverage = {
        "companies": len(companies),
        "priced_at_all": len(companies) - len(never),
        "never_priced": len(never),
        "member_months": total,
        "covered_share": round(cov / total, 4),
        "usable": cov / total >= 0.95,
        "by_year": by_year,
        "left_before_2026": share(left),
        "still_members": share(stayed),
        "most_uncovered": [
            {"symbol": s, "uncovered_member_months": int(n), "ticker_used": prices["ticker"].get(s)}
            for s, n in uncovered.head(20).items() if n > 0
        ],
        "older_ticker_used": sum(1 for s, t in prices["ticker"].items() if t != s),
    }

    # 2. Survivorship bias.
    elig_pit = member_matrix(companies, months)
    today = members(pd.Timestamp(TODAY))
    elig_today = pd.DataFrame({s: [s in today] * len(months) for s in companies}, index=months)

    r_pit, n_pit, t_pit = portfolio(R, elig_pit)
    r_today, n_today, t_today = portfolio(R, elig_today)

    # Worst case: a member whose Yahoo history stops while it is still in the
    # index loses everything in the first month it is missing.
    R_worst = R.copy()
    worst_cases = []
    for s in companies:
        col = R[s]
        have = col.notna()
        if not have.any():
            continue
        last_m = have[have].index.max()
        nxt = last_m + 1
        if nxt in months and bool(elig_pit.at[nxt, s]) and not have.loc[nxt:].any():
            R_worst.at[nxt, s] = -1.0
            worst_cases.append(s)
    r_worst, _, _ = portfolio(R_worst, elig_pit)

    primary = boot_cagr_diff(r_today, r_pit)
    worst = boot_cagr_diff(r_today, r_worst)
    diff = primary["diff"]
    if diff >= 0.01 and primary["ci95"][0] > 0:
        reading = "material"
    elif primary["ci95"][0] > 0:
        reading = "above zero but under 1% a year"
    else:
        reading = "not shown"

    def net(r, t):
        return r - t * COST

    out = {
        "coverage": coverage,
        "portfolios": {
            "point_in_time": {**stats(r_pit), "average_held": round(float(n_pit.mean()), 1),
                              "monthly_turnover": round(float(t_pit.iloc[1:].mean()), 4)},
            "todays_list": {**stats(r_today), "average_held": round(float(n_today.mean()), 1),
                            "monthly_turnover": round(float(t_today.iloc[1:].mean()), 4)},
            "point_in_time_worst_case": {**stats(r_worst), "members_counted_as_lost": len(worst_cases)},
        },
        "primary": {"todays_list_minus_point_in_time": primary, "reading": reading},
        "worst_case_gap": worst,
        "with_costs": {
            "point_in_time": stats(net(r_pit, t_pit)),
            "todays_list": stats(net(r_today, t_today)),
            "gap": boot_cagr_diff(net(r_today, t_today), net(r_pit, t_pit)),
        },
        "halves": {},
        "lost_in_worst_case": sorted(worst_cases),
    }
    for name, (a, b) in HALVES.items():
        sel = (r_pit.index >= pd.Period(a[:7], "M")) & (r_pit.index < pd.Period(b[:7], "M"))
        out["halves"][name] = {
            "point_in_time": round(cagr(r_pit[sel]), 4),
            "todays_list": round(cagr(r_today[sel]), 4),
            "gap": boot_cagr_diff(r_today[sel], r_pit[sel]),
        }
    idx = prices.get("index")
    if idx is not None and len(idx):
        last = idx.groupby(idx.index.to_period("M")).last()
        ri = (last / last.shift(1) - 1).reindex(months).dropna()
        out["index_check"] = {"ticker": INDEX, "months": len(ri), **stats(ri),
                              "point_in_time_same_months": stats(r_pit.reindex(ri.index))}
    return out


def main() -> int:
    check = "--check" in sys.argv
    t0 = time.time()
    companies = all_companies(START, END)
    print(f"{len(companies)} companies", flush=True)
    prices = load_prices(companies)
    print(f"priced {len(prices['close'])}, {time.time() - t0:.0f}s", flush=True)
    res = study(prices)
    out = {
        "plan": "planning/research/nifty500-plan.md",
        "membership_source": "backend/research_data/nifty500/SOURCE.md",
        "settings": {"start": START, "end": END, "todays_list_date": TODAY, "min_closes_per_month": MIN_CLOSES,
                     "cost_per_rupee_traded": COST,
                     "bootstrap": {"block_months": BOOT_BLOCK, "draws": BOOT_DRAWS, "seed": SEED}},
        **res,
    }
    print(json.dumps({"coverage": out["coverage"]["covered_share"], "primary": out["primary"],
                      "worst_case_gap": out["worst_case_gap"]}, indent=2))
    print(f"total {time.time() - t0:.0f}s")
    if check:
        saved = json.loads(OUT.read_text())
        moved = []
        a, b = saved["coverage"]["covered_share"], out["coverage"]["covered_share"]
        if abs(a - b) > COVER_TOL:
            moved.append(f"coverage {a} -> {b}")
        a = saved["primary"]["todays_list_minus_point_in_time"]["diff"]
        b = out["primary"]["todays_list_minus_point_in_time"]["diff"]
        if abs(a - b) > DIFF_TOL:
            moved.append(f"primary gap {a} -> {b}")
        if moved:
            print("MOVED:\n  " + "\n  ".join(moved))
            return 1
        print("coverage and the primary gap within tolerance")
        return 0
    OUT.write_text(json.dumps(out, indent=2) + "\n")
    print(f"wrote {OUT}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
