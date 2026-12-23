"""The shortcut under traded-value weights: Nifty 500, Nifty 50, Midcap 150, Smallcap 250.

    cd backend && .venv/bin/python scripts/nse_prices.py --traded-value   # once: NSE's daily files again, keeping traded value
    cd backend && .venv/bin/python scripts/tvweight_study.py              # the run; writes the results
    cd backend && .venv/bin/python scripts/tvweight_study.py --check      # rebuild from the cached files, exit 1 if a gap moved

Every rule here is fixed in planning/research/tvweight-plan.md, committed
before the first run. Output: planning/research/tvweight.json. Returns are
built as in the paper; a company's weight in month t is its average daily
traded value over months t-3..t-1. TVWEIGHT_CACHE (a pickle path) keeps one
build across development runs and --check never uses it.
"""

from __future__ import annotations

import gzip
import json
import os
import pickle
import sys
import time
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import indices_study as ixs  # noqa: E402
import nse_study as n9  # noqa: E402
import paper_study as ps  # noqa: E402
from index_universe import Index  # noqa: E402
from universe import symbol_map  # noqa: E402

TV_DIR = n9.CACHE / "tv"
ALL_MONTHS = ixs.ALL_MONTHS
TV_MONTHS = pd.period_range("2014-11", "2025-12", freq="M")  # the first daily file is 3 Nov 2014
N500 = pd.period_range("2015-02", "2025-12", freq="M")
COMMON = ixs.COMMON
TODAY = ixs.TODAY
LOOK = 3
MIN_DAYS = 20
TOL = 0.003
OUT = Path(__file__).resolve().parents[2] / "planning" / "research" / "tvweight.json"


# ---------------------------------------------------------------- traded value


def monthly_tv(companies: list[str]) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Total rupees traded and days traded, per company and month."""
    frames = []
    for f in sorted(TV_DIR.glob("*.csv.gz")):
        with gzip.open(f, "rt") as fh:
            df = pd.read_csv(fh)
        df["date"] = pd.Timestamp(f.name[:8])
        frames.append(df)
    tv = pd.concat(frames, ignore_index=True)
    tv["month"] = tv["date"].dt.to_period("M")
    isins = n9.company_isins()
    sm = symbol_map()
    sym_of: dict[str, set[str]] = {}
    for s, cur in zip(sm["symbol"], sm["current_or_last_symbol"]):
        sym_of.setdefault(cur, set()).add(s)
    by_isin = {k: g for k, g in tv.groupby("isin")}
    by_symbol = None
    val, days = {}, {}
    for c in companies:
        parts = [by_isin[i] for i in isins.get(c, ()) if i in by_isin]
        if not parts:
            if by_symbol is None:
                by_symbol = {k: g for k, g in tv.groupby("symbol")}
            parts = [by_symbol[s] for s in sym_of.get(c, {c}) | {c} if s in by_symbol]
        if not parts:
            continue
        d = pd.concat(parts).groupby("date").agg(value=("value", "sum"), month=("month", "first"))
        val[c] = d.groupby("month")["value"].sum()
        days[c] = d.groupby("month").size()
    V = pd.DataFrame(val).reindex(index=TV_MONTHS).fillna(0.0)
    D = pd.DataFrame(days).reindex(index=TV_MONTHS).fillna(0).astype(int)
    return V.reindex(columns=companies, fill_value=0.0), D.reindex(columns=companies, fill_value=0)


def weights_from(V: pd.DataFrame, D: pd.DataFrame) -> pd.DataFrame:
    """W[t, s] = average daily traded value over t-3..t-1, NaN if under MIN_DAYS days."""
    v = V.rolling(LOOK, min_periods=LOOK).sum().shift(1)
    d = D.rolling(LOOK, min_periods=LOOK).sum().shift(1)
    return (v / d).where(d >= MIN_DAYS).reindex(ALL_MONTHS)


def load(companies: list[str]) -> tuple[pd.DataFrame, pd.DataFrame]:
    cache = os.environ.get("TVWEIGHT_CACHE")
    check = "--check" in sys.argv
    if cache and not check and Path(cache).exists():
        R, W = pickle.loads(Path(cache).read_bytes())
        if set(companies) <= set(R.columns):
            return R, W
    rets, _ = n9.daily_returns(n9.load_bhav(), n9.load_actions(), companies)
    R, _ = n9.monthly_from_daily(rets, ALL_MONTHS)
    R = R.reindex(columns=companies)
    W = weights_from(*monthly_tv(companies))
    if cache and not check:
        Path(cache).write_bytes(pickle.dumps((R, W)))
    return R, W


# ---------------------------------------------------------------- portfolios


def tvw(R: pd.DataFrame, W: pd.DataFrame, elig: pd.DataFrame) -> tuple[pd.Series, pd.Series]:
    """Traded-value-weighted monthly return, and the top-ten weight share."""
    ok = elig & R.notna() & W.notna() & (W > 0)
    w = W.where(ok, 0.0)
    tot = w.sum(axis=1)
    w = w.div(tot.where(tot > 0), axis=0)
    r = (w * R.fillna(0.0)).sum(axis=1)
    top10 = w.apply(lambda row: row.nlargest(10).sum(), axis=1)
    return r, top10


def reading(gap: dict) -> str:
    lo, hi = gap["ci95"]
    if gap["value"] >= 0.01 and lo > 0:
        return "survives"
    if hi < 0:
        return "reverses"
    return "not shown"


def one_index(ix: Index, R, W, months) -> tuple[dict, dict, dict]:
    comps = ixs.companies_for(ix, months)
    Rm, Wm = R.reindex(index=months, columns=comps), W.reindex(index=months, columns=comps)
    pit = ix.member_matrix(comps, months)
    today = ix.members(TODAY)
    tod = pd.DataFrame({s: [s in today] * len(months) for s in comps}, index=months)
    E = {"P0": pit, "PS": pit & tod, "PU": pit | tod, "T": tod}
    P, top = {}, {}
    for k, e in E.items():
        P[k], top[k] = tvw(Rm, Wm, e)
    EW = {k: ps.ew(Rm, e) for k, e in E.items()}
    out = ps.decompose(P)
    out["reading"] = reading(out["gap"])
    inm = ix.member_in_month(comps, months)
    cov = inm & Rm.notna() & Wm.notna()
    left = [c for c in comps if c not in today]
    out["coverage"] = {"covered": round(int(cov.values.sum()) / int(inm.values.sum()), 4),
                       "leavers": round(int(cov[left].values.sum()) / max(int(inm[left].values.sum()), 1), 4)}
    out["top10_weight_share_P0"] = round(float(top["P0"].mean()), 3)
    out["months_without_weights"] = {k: int((v == 0).sum()) for k, v in top.items()}
    # Change from equal weight, paired.
    b = ps.boot_cagrs({"tT": P["T"], "tP": P["P0"], "eT": EW["T"], "eP": EW["P0"]})
    ew_gap = ps.cagr(EW["T"]) - ps.cagr(EW["P0"])
    out["equal_weight_gap"] = round(ew_gap, 4)
    out["change_from_equal_weight"] = ps.summary(out["gap"]["value"] - ew_gap,
                                                 (b["tT"] - b["tP"]) - (b["eT"] - b["eP"]))
    return out, P, {"comps": comps, "Rm": Rm, "Wm": Wm}


def main() -> int:
    check = "--check" in sys.argv
    t0 = time.time()
    idx = {n: Index(n) for n in ixs.INDICES}
    comps = sorted(set().union(*(ixs.companies_for(ix, N500 if n == "NIFTY500" else COMMON) for n, ix in idx.items())))
    R, W = load(comps)
    print(f"returns and weights for {len(comps)} companies, {time.time() - t0:.0f}s", flush=True)
    out = {"plan": "planning/research/tvweight-plan.md",
           "settings": {"nifty500_window": [str(N500[0]), str(N500[-1])],
                        "common_window": [str(COMMON[0]), str(COMMON[-1])],
                        "weight": f"average daily traded value over the {LOOK} months before, at least {MIN_DAYS} days",
                        "bootstrap": {"block_months": ps.BLOCK, "draws": ps.DRAWS, "seed": ps.SEED}},
           "nifty500_full": one_index(idx["NIFTY500"], R, W, N500)[0], "common_window": {}}
    sc_extra = None
    for n, ix in idx.items():
        out["common_window"][n], P, extra = one_index(ix, R, W, COMMON)
        if n == "NIFTYSMALLCAP250":
            sc_extra, scP = extra, P

    # Ranse-style Smallcap 250 under traded-value weights.
    ever = pd.DataFrame(True, index=COMMON, columns=sc_extra["comps"])
    e_ret, _ = tvw(sc_extra["Rm"], sc_extra["Wm"], ever)
    bb = ps.boot_cagrs({"T": scP["T"], "E": e_ret})
    out["ranse_style_smallcap250"] = {
        "todays_list": round(ps.cagr(scP["T"]), 4), "ever_members": round(ps.cagr(e_ret), 4),
        "difference": ps.summary(ps.cagr(scP["T"]) - ps.cagr(e_ret), bb["T"] - bb["E"]),
        "ranse_2026_value_weighted": -0.0201,
    }

    f = out["nifty500_full"]
    print(f"NIFTY500 full     gap {f['gap']['value']:+.3f} {f['gap']['ci95']} -> {f['reading']} "
          f"(equal weight {f['equal_weight_gap']:+.3f}) cov {f['coverage']} top10 {f['top10_weight_share_P0']}")
    for n in ixs.INDICES:
        r = out["common_window"][n]
        print(f"{n:17s} P0 {r['yearly_return']['P0']:+.3f} T {r['yearly_return']['T']:+.3f} gap {r['gap']['value']:+.3f} "
              f"{r['gap']['ci95']} -> {r['reading']} | ew {r['equal_weight_gap']:+.3f} change "
              f"{r['change_from_equal_weight']['value']:+.3f} {r['change_from_equal_weight']['ci95']} | "
              f"surv {r['survivorship_shapley']['value']:+.3f} look {r['lookahead_shapley']['value']:+.3f} "
              f"cov {r['coverage']} top10 {r['top10_weight_share_P0']}")
    print("ranse-style", out["ranse_style_smallcap250"])

    def gaps(o):
        return {"NIFTY500 full": o["nifty500_full"]["gap"]["value"],
                **{n: o["common_window"][n]["gap"]["value"] for n in ixs.INDICES}}

    if check:
        saved, new = gaps(json.loads(OUT.read_text())), gaps(out)
        moved = [f"{k} {saved[k]} -> {new[k]}" for k in saved if abs(saved[k] - new[k]) > TOL]
        if moved:
            print("MOVED:\n  " + "\n  ".join(moved))
            return 1
        print("every gap within tolerance")
        return 0
    OUT.write_text(json.dumps(out, indent=2) + "\n")
    print(f"wrote {OUT}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
