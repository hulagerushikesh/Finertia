"""Does the current-list shortcut change which strategies look like they work?

    cd backend && .venv/bin/python scripts/strategies_study.py           # the run; writes the results
    cd backend && .venv/bin/python scripts/strategies_study.py --check   # re-run (India from NSE's cache, US prices re-downloaded), exit 1 if a figure moved

Every rule here is fixed in planning/research/strategies-plan.md, committed
before the first run. Output: planning/research/strategies.json.

India: the paper's NSE monthly returns and Nifty 500 membership. US: S&P 500
membership (research_data/sp500) and adjusted closes from Yahoo, with Tiingo
for companies Yahoo cannot price (needs a free Tiingo key in
~/.config/finertia/tiingo_key; without it the US runs on Yahoo alone and says
so). US prices are cached in research_data/us_cache (git-ignored); --check
downloads them again.
"""

from __future__ import annotations

import json
import math
import os
import pickle
import sys
import time
import urllib.request
from pathlib import Path

import numpy as np
import pandas as pd

os.environ["PRICE_CACHE"] = "off"
sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import nifty500_study as n8  # noqa: E402
import paper_study as ps  # noqa: E402
import us_universe as us  # noqa: E402
from universe import all_companies, members  # noqa: E402

START, END = "2015-01-01", "2026-01-01"
MONTHS = pd.period_range(START, "2025-12", freq="M")
HOLD_FROM = pd.Period("2016-01", "M")
TODAY = pd.Timestamp("2025-12-31")
LOOKBACK = 12
NW_LAGS = 6
MIN_NAMES = 25
COST = {"india": 0.001312, "us": 0.0005}
BLOCK, DRAWS, SEED = 6, 5000, 2026
HALVES = {"2016-2020": ("2016-01", "2020-12"), "2021-2025": ("2021-01", "2025-12")}
STRATS = ("momentum", "reversal", "low_vol", "high_52w")
US_CACHE = Path(__file__).resolve().parents[1] / "research_data" / "us_cache"
TIINGO_KEY = Path.home() / ".config" / "finertia" / "tiingo_key"
OUT = Path(__file__).resolve().parents[2] / "planning" / "research" / "strategies.json"
TOL = 0.003


# ---------------------------------------------------------------- US prices


def _monthly(close: pd.Series) -> tuple[pd.Series, pd.Series]:
    close = close[close > 0].dropna()
    per = close.index.to_period("M")
    counts = close.groupby(per).size().reindex(MONTHS).fillna(0)
    last = close.groupby(per).last()
    last = last.reindex(pd.period_range(last.index.min(), last.index.max(), freq="M"))
    r = (last / last.shift(1) - 1).reindex(MONTHS)
    cov = counts >= n8.MIN_CLOSES
    return r.where(cov), cov


def _yahoo(t: str):
    from data import fetch_ohlcv

    try:
        return fetch_ohlcv(t.replace(".", "-"), "2014-11-01", END)["Close"].astype(float)
    except Exception:
        return None


def _tiingo(t: str, key: str):
    url = (f"https://api.tiingo.com/tiingo/daily/{t.replace('.', '-')}/prices"
           f"?startDate=2014-11-01&endDate=2025-12-31&token={key}")
    import urllib.error

    rows = None
    for _ in range(40):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers={"Content-Type": "application/json"}),
                                        timeout=60) as fh:
                rows = json.loads(fh.read())
            break
        except urllib.error.HTTPError as e:
            if e.code == 429:  # free-plan rate limit: wait, never count it as "no data"
                print("  tiingo rate limit, waiting 5 minutes", flush=True)
                time.sleep(300)
                continue
            return None
        except Exception:
            return None
    else:
        raise RuntimeError("Tiingo kept refusing (rate limit); re-run later")
    if not rows:
        return None
    df = pd.DataFrame(rows)
    s = pd.Series(df["adjClose"].astype(float).values, index=pd.to_datetime(df["date"]).dt.tz_localize(None))
    return s


def load_us(comps: list[str]) -> dict:
    US_CACHE.mkdir(parents=True, exist_ok=True)
    cache = US_CACHE / "monthly.pkl"
    key = TIINGO_KEY.read_text().strip() if TIINGO_KEY.exists() else None
    mm = {c: us.member_months(c, MONTHS) for c in comps}
    if "--check" not in sys.argv and cache.exists():
        saved = pickle.loads(cache.read_bytes())
        known = saved.get("tickers", {})
        stale = [c for c in comps if known.get(c) != us.tickers(c)]
        if not stale and (saved["tiingo_used"] or not key):
            return saved
        # Price only what is missing or whose ticker chain changed: Yahoo first,
        # then Tiingo (its free plan is rate-limited, so the full download is slow).
        R = {c: saved["R"][c] for c in saved["source"] if c in comps and c not in stale}
        src = {c: v for c, v in saved["source"].items() if c in R}
        for c in [c for c in comps if c not in src]:
            for t in us.tickers(c):
                close = _yahoo(t)
                if close is not None and len(close):
                    r, cov = _monthly(close)
                    if (cov & mm[c]).any():
                        R[c], src[c] = r, f"yahoo:{t}"
                        break
            if c in src or not key:
                continue
            for t in us.tickers(c):
                time.sleep(1.5)
                close = _tiingo(t, key)
                if close is None or not len(close):
                    continue
                r, cov = _monthly(close)
                if (cov & mm[c]).any():
                    R[c], src[c] = r, f"tiingo:{t}"
                    break
        out = {"R": pd.DataFrame(R).reindex(index=MONTHS, columns=comps), "source": src, "tiingo_used": bool(key),
               "tickers": {c: us.tickers(c) for c in comps}}
        cache.write_bytes(pickle.dumps(out))
        return out
    import offline_api  # noqa: F401  (fresh download, never production Firestore)

    R, src = {}, {}

    def accept(close):
        if close is None or not len(close):
            return None
        r, cov = _monthly(close)
        return r if (cov & mm[c]).any() else None

    for i, c in enumerate(comps, 1):
        got = None
        for t in us.tickers(c):
            got = accept(_yahoo(t))
            if got is not None:
                src[c] = f"yahoo:{t}"
                break
        if got is None and key:
            for t in us.tickers(c):
                time.sleep(1.5)
                got = accept(_tiingo(t, key))
                if got is not None:
                    src[c] = f"tiingo:{t}"
                    break
        if got is not None:
            R[c] = got
        if i % 50 == 0:
            print(f"  US prices {i}/{len(comps)}, priced {len(R)}", flush=True)
    out = {"R": pd.DataFrame(R).reindex(index=MONTHS, columns=comps), "source": src, "tiingo_used": bool(key),
           "tickers": {c: us.tickers(c) for c in comps}}
    if "--check" not in sys.argv:
        cache.write_bytes(pickle.dumps(out))
    return out


# ---------------------------------------------------------------- strategies


def signals(R: pd.DataFrame) -> dict[str, pd.DataFrame]:
    """Signal for holding month t from months t-12..t-1 (all 12 required).
    Sign is set so that high = best fifth."""
    full = R.rolling(LOOKBACK, min_periods=LOOKBACK).count().shift(1) == LOOKBACK
    lvl = (1 + R.fillna(0)).cumprod()
    mom = (1 + R).rolling(LOOKBACK - 1).apply(np.prod, raw=True).shift(2) - 1   # t-12..t-2
    rev = -R.shift(1)
    vol = -R.rolling(LOOKBACK).std().shift(1)
    hi = lvl.shift(1) / lvl.rolling(LOOKBACK).max().shift(1)
    return {k: v.where(full) for k, v in (("momentum", mom), ("reversal", rev), ("low_vol", vol), ("high_52w", hi))}


def sort_portfolios(R: pd.DataFrame, sig: pd.DataFrame, elig: pd.DataFrame) -> dict[str, pd.Series]:
    """Monthly returns of the best fifth, the worst fifth and the equal-weight
    universe, with each leg's turnover."""
    out = {k: [] for k in ("top", "bottom", "universe", "turn_top", "turn_bottom", "names")}
    prev = {"top": pd.Series(dtype=float), "bottom": pd.Series(dtype=float)}
    idx = [m for m in R.index if m >= HOLD_FROM]
    for m in idx:
        ok = elig.loc[m] & sig.loc[m].notna() & R.loc[m].notna()
        names = ok[ok].index
        n = len(names)
        out["names"].append(n)
        if n < MIN_NAMES:
            for k in ("top", "bottom", "universe", "turn_top", "turn_bottom"):
                out[k].append(np.nan)
            continue
        q = np.ceil(sig.loc[m, names].rank(method="first") / n * 5)
        r = R.loc[m, names]
        out["universe"].append(float(r.mean()))
        for leg, sel in (("top", q == 5), ("bottom", q == 1)):
            w = pd.Series(1.0 / sel.sum(), index=names[sel.values])
            out[f"turn_{leg}"].append(float(w.sub(prev[leg], fill_value=0).abs().sum()))
            out[leg].append(float((w * r[w.index]).sum()))
            g = w * (1 + r[w.index])
            prev[leg] = g / g.sum()
    return {k: pd.Series(v, index=pd.PeriodIndex(idx)) for k, v in out.items()}


def nw_t(x: np.ndarray, lags: int = NW_LAGS) -> float:
    x = x[~np.isnan(x)]
    T = len(x)
    e = x - x.mean()
    s = e @ e / T
    for k in range(1, lags + 1):
        s += 2 * (1 - k / (lags + 1)) * (e[k:] @ e[:-k]) / T
    return float(x.mean() / math.sqrt(s / T))


def conclusion(t: float) -> str:
    return "works" if t >= 2 else ("reversed" if t <= -2 else "not shown")


def boot_mean_diff(a: pd.Series, b: pd.Series) -> list[float]:
    A, B = a.to_numpy(), b.to_numpy()
    T = len(A)
    idx = ps.boot_index(T, BLOCK)
    d = (np.nanmean(A[idx], axis=1) - np.nanmean(B[idx], axis=1)) * 12
    lo, hi = np.percentile(d, [2.5, 97.5])
    return [round(float(lo), 4), round(float(hi), 4)]


def describe(x: pd.Series) -> dict:
    v = x.to_numpy()
    t = nw_t(v)
    sd = np.nanstd(v, ddof=1)
    return {"yearly": round(float(np.nanmean(v) * 12), 4), "t": round(t, 2), "conclusion": conclusion(t),
            "sharpe": round(float(np.nanmean(v) / sd * math.sqrt(12)), 3) if sd > 0 else None}


def market(R: pd.DataFrame, elig_pit: pd.DataFrame, elig_today: pd.DataFrame, cost: float) -> dict:
    sigs = signals(R)
    res = {}
    for name in STRATS:
        legs = {lst: sort_portfolios(R, sigs[name], e) for lst, e in (("point_in_time", elig_pit), ("todays_list", elig_today))}
        block = {}
        for kind in ("long_short", "long_only"):
            ser = {}
            for lst, L in legs.items():
                gross = L["top"] - L["bottom"] if kind == "long_short" else L["top"] - L["universe"]
                ser[lst] = gross
            row = {lst: describe(s) for lst, s in ser.items()}
            d = float(np.nanmean(ser["todays_list"]) - np.nanmean(ser["point_in_time"])) * 12
            ci = boot_mean_diff(ser["todays_list"], ser["point_in_time"])
            row["distortion"] = {"yearly": round(d, 4), "ci95": ci,
                                 "material": abs(d) >= 0.02 and (ci[0] > 0 or ci[1] < 0)}
            row["changes_conclusion"] = row["point_in_time"]["conclusion"] != row["todays_list"]["conclusion"]
            net = {}
            for lst, L in legs.items():
                c = cost * (L["turn_top"] + (L["turn_bottom"] if kind == "long_short" else 0))
                net[lst] = describe(ser[lst] - c)
            row["net_of_costs"] = net
            halves = {}
            for h, (a, b) in HALVES.items():
                sel = lambda s: s[(s.index >= pd.Period(a, "M")) & (s.index <= pd.Period(b, "M"))]  # noqa: E731
                halves[h] = {lst: describe(sel(s)) for lst, s in ser.items()}
            row["halves"] = halves
            block[kind] = row
        block["legs_yearly"] = {lst: {leg: round(float(np.nanmean(L[leg]) * 12), 4) for leg in ("top", "bottom", "universe")}
                                for lst, L in legs.items()}
        block["average_names"] = {lst: round(float(L["names"].mean()), 1) for lst, L in legs.items()}
        res[name] = block
    return res


# ---------------------------------------------------------------- markets


def india() -> dict:
    comps = all_companies(START, END)
    data = ps.load_returns(comps)
    R = data["R"].reindex(index=MONTHS, columns=comps)
    pit = n8.member_matrix(comps, MONTHS)
    today = members(TODAY)
    tod = pd.DataFrame({s: [s in today] * len(MONTHS) for s in comps}, index=MONTHS)
    return {"companies": len(comps), **market(R, pit, tod, COST["india"])}


def usa() -> dict:
    comps = us.companies(START, END)
    data = load_us(comps)
    R = data["R"]
    ends = {m: (m - 1).to_timestamp(how="end").normalize() for m in MONTHS}
    pit = pd.DataFrame({m: {c: True for c in us.member_on(ends[m])} for m in MONTHS}).T
    pit = pit.reindex(index=MONTHS, columns=comps).fillna(False).astype(bool)
    today = us.member_on(TODAY)
    tod = pd.DataFrame({c: [c in today] * len(MONTHS) for c in comps}, index=MONTHS)
    # Coverage of member-months, as in Study 8.
    inm = pd.DataFrame({c: us.member_months(c, MONTHS) for c in comps})
    cov = inm & R.notna()
    left = [c for c in comps if c not in today]
    stayed = [c for c in comps if c in today]

    def share(cols):
        return round(int(cov[cols].values.sum()) / int(inm[cols].values.sum()), 4)

    coverage = {"companies": len(comps), "priced": int(R.notna().any().sum()), "member_months": int(inm.values.sum()),
                "covered": share(comps), "leavers": share(left), "still_members": share(stayed),
                "tiingo_used": data["tiingo_used"],
                "from_tiingo": sum(1 for v in data["source"].values() if v.startswith("tiingo")),
                "never_priced": sorted(c for c in comps if c not in data["source"])}
    coverage["complete"] = coverage["covered"] >= 0.95 and coverage["leavers"] >= 0.95
    out = {"coverage": coverage, **market(R, pit, tod, COST["us"])}
    if not coverage["complete"]:
        # Bound: every uncovered member-month of a leaver at its own worst covered month.
        Rb = R.copy()
        for c in left:
            worst = R[c].min()
            if pd.notna(worst):
                miss = inm[c] & R[c].isna()
                Rb.loc[miss[miss].index, c] = worst
        out["bound_leavers_at_worst_month"] = market(Rb, pit, tod, COST["us"])
    return out


def main() -> int:
    check = "--check" in sys.argv
    t0 = time.time()
    res = {"india": india()}
    print(f"india {time.time() - t0:.0f}s", flush=True)
    res["us"] = usa()
    print(f"us {time.time() - t0:.0f}s", flush=True)
    out = {"plan": "planning/research/strategies-plan.md",
           "settings": {"months": [str(MONTHS[0]), str(MONTHS[-1])], "hold_from": str(HOLD_FROM), "lookback": LOOKBACK,
                        "nw_lags": NW_LAGS, "fifths": 5, "costs": COST,
                        "bootstrap": {"block_months": BLOCK, "draws": DRAWS, "seed": SEED}},
           **res}
    for mk in ("india", "us"):
        for s in STRATS:
            ls = out[mk][s]["long_short"]
            print(f"{mk:5s} {s:9s} PIT {ls['point_in_time']['yearly']:+.3f} t {ls['point_in_time']['t']:+.2f} | "
                  f"TODAY {ls['todays_list']['yearly']:+.3f} t {ls['todays_list']['t']:+.2f} | "
                  f"dist {ls['distortion']['yearly']:+.3f} {ls['distortion']['ci95']} flip {ls['changes_conclusion']}")
    if "coverage" in out["us"]:
        print("us coverage", {k: v for k, v in out["us"]["coverage"].items() if k != "never_priced"})
    if check:
        saved = json.loads(OUT.read_text())
        moved = []
        for mk in ("india", "us"):
            for s in STRATS:
                for lst in ("point_in_time", "todays_list"):
                    a = saved[mk][s]["long_short"][lst]["yearly"]
                    b = out[mk][s]["long_short"][lst]["yearly"]
                    if abs(a - b) > TOL:
                        moved.append(f"{mk} {s} {lst} {a} -> {b}")
        if moved:
            print("MOVED:\n  " + "\n  ".join(moved))
            return 1
        print("every primary long-short figure within tolerance")
        return 0
    OUT.write_text(json.dumps(out, indent=2) + "\n")
    print(f"wrote {OUT}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
