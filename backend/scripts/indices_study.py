"""The shortcut's cost by index: Nifty 50, Midcap 150, Smallcap 250 (and Nifty 500).

    cd backend && .venv/bin/python scripts/indices_study.py           # the run; writes the results
    cd backend && .venv/bin/python scripts/indices_study.py --check   # rebuild from NSE's cached files, exit 1 if a gap moved

Every rule here is fixed in planning/research/indices-plan.md, committed before
the first run. Output: planning/research/indices.json. Monthly returns are
built from NSE's daily files exactly as in the paper; INDICES_RET_CACHE (a
pickle path) keeps one build across development runs and --check never uses it.
"""

from __future__ import annotations

import json
import os
import pickle
import sys
import time
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import factors_study as fs  # noqa: E402
import nse_study as n9  # noqa: E402
import paper_study as ps  # noqa: E402
from index_universe import Index  # noqa: E402

ALL_MONTHS = pd.period_range("2015-01", "2025-12", freq="M")
COMMON = pd.period_range("2016-05", "2025-12", freq="M")
TODAY = pd.Timestamp("2025-12-31")
INDICES = ("NIFTY50", "NIFTYMIDCAP150", "NIFTYSMALLCAP250", "NIFTY500")
MORE = ("NIFTYNEXT50", "NIFTY100")  # added 24 Dec 2026, planning/research/indices2-plan.md
TOL = 0.003
OUT = Path(__file__).resolve().parents[2] / "planning" / "research" / "indices.json"


def companies_for(ix: Index, months: pd.PeriodIndex) -> list[str]:
    start = (months[0] - 1).to_timestamp(how="end").normalize()
    return ix.all_companies(start, pd.Timestamp("2026-01-01"))


def load_returns(companies: list[str]) -> pd.DataFrame:
    cache = os.environ.get("INDICES_RET_CACHE")
    check = "--check" in sys.argv
    if cache and not check and Path(cache).exists():
        R = pickle.loads(Path(cache).read_bytes())
        if set(companies) <= set(R.columns):
            return R
    rets, _ = n9.daily_returns(n9.load_bhav(), n9.load_actions(), companies)
    R, _ = n9.monthly_from_daily(rets, ALL_MONTHS)
    R = R.reindex(columns=companies)
    if cache and not check:
        Path(cache).write_bytes(pickle.dumps(R))
    return R


def one_index(ix: Index, R: pd.DataFrame, months: pd.PeriodIndex, F: pd.DataFrame) -> tuple[dict, dict]:
    comps = companies_for(ix, months)
    Rm = R.reindex(index=months, columns=comps)
    pit = ix.member_matrix(comps, months)
    today = ix.members(TODAY)
    tod = pd.DataFrame({s: [s in today] * len(months) for s in comps}, index=months)
    E = {"P0": pit, "PS": pit & tod, "PU": pit | tod, "T": tod}
    P = {k: ps.ew(Rm, e) for k, e in E.items()}
    out = {"companies": len(comps), "today_members": len(today & set(comps)),
           "average_names": {k: round(float(e.sum(axis=1).mean()), 1) for k, e in E.items()},
           **ps.decompose(P)}
    inm = ix.member_in_month(comps, months)
    cov = inm & Rm.notna()
    left = [c for c in comps if c not in today]

    def share(cols):
        d = int(inm[cols].values.sum())
        return round(int(cov[cols].values.sum()) / d, 4) if d else None

    out["coverage"] = {"member_months": int(inm.values.sum()), "covered": share(comps), "leavers": share(left),
                       "leaver_companies": len(left)}
    out["coverage"]["complete"] = out["coverage"]["covered"] >= 0.95 and (out["coverage"]["leavers"] or 0) >= 0.95
    gap = P["T"] - P["P0"]
    out["factor_alpha"] = fs.attribute(gap, F, ["four"])
    return out, P


def main() -> int:
    check = "--check" in sys.argv
    t0 = time.time()
    idx = {n: Index(n) for n in INDICES}
    more = {n: Index(n) for n in MORE}
    full = {"NIFTY50", *MORE}
    comps = sorted(set().union(*(companies_for(ix, ALL_MONTHS if n in full else COMMON)
                                 for n, ix in {**idx, **more}.items())))
    R = load_returns(comps)
    print(f"returns for {len(comps)} companies, {time.time() - t0:.0f}s", flush=True)
    raw, hashes = fs.fetch(False)
    F = fs.factors(raw)["india"]

    out = {"plan": "planning/research/indices-plan.md",
           "settings": {"common_window": [str(COMMON[0]), str(COMMON[-1])],
                        "nifty50_full_window": [str(ALL_MONTHS[0]), str(ALL_MONTHS[-1])],
                        "today": str(TODAY.date()),
                        "bootstrap": {"block_months": ps.BLOCK, "draws": ps.DRAWS, "seed": ps.SEED}},
           "common_window": {}}
    P = {}
    for n, ix in idx.items():
        out["common_window"][n], P[n] = one_index(ix, R, COMMON, F)
    out["nifty50_full_window"], _ = one_index(idx["NIFTY50"], R, ALL_MONTHS, F)

    # Size pattern.
    g = {n: out["common_window"][n]["gap"]["value"] for n in ("NIFTY50", "NIFTYMIDCAP150", "NIFTYSMALLCAP250")}
    holds = g["NIFTY50"] < g["NIFTYMIDCAP150"] < g["NIFTYSMALLCAP250"]
    b = ps.boot_cagrs({f"{n}_{k}": P[n][k] for n in ("NIFTY50", "NIFTYSMALLCAP250") for k in ("T", "P0")})
    dd = (b["NIFTYSMALLCAP250_T"] - b["NIFTYSMALLCAP250_P0"]) - (b["NIFTY50_T"] - b["NIFTY50_P0"])
    diff = ps.summary(g["NIFTYSMALLCAP250"] - g["NIFTY50"], dd)
    out["size_pattern"] = {"gaps": g, "holds": holds, "smallcap_minus_nifty50": diff,
                           "clear": holds and (diff["ci95"][0] > 0 or diff["ci95"][1] < 0)}

    # Ranse-style figure for the Smallcap 250: today's members held throughout
    # minus every company ever a member in the window, held whenever priced.
    sc = idx["NIFTYSMALLCAP250"]
    cs = companies_for(sc, COMMON)
    Rm = R.reindex(index=COMMON, columns=cs)
    ever = pd.DataFrame(True, index=COMMON, columns=cs)
    ever_ret = ps.ew(Rm, ever)
    bb = ps.boot_cagrs({"T": P["NIFTYSMALLCAP250"]["T"], "E": ever_ret})
    out["ranse_style_smallcap250"] = {
        "todays_list": round(ps.cagr(P["NIFTYSMALLCAP250"]["T"]), 4),
        "ever_members": round(ps.cagr(ever_ret), 4),
        "difference": ps.summary(ps.cagr(P["NIFTYSMALLCAP250"]["T"]) - ps.cagr(ever_ret), bb["T"] - bb["E"]),
        "ranse_2026_reported": 0.0494,
    }

    # The Next 50 and Nifty 100 (indices2-plan.md).
    mo: dict = {"plan": "planning/research/indices2-plan.md", "common_window": {}, "full_window": {}, "paired": {}}
    for n, ix in more.items():
        r, P[n] = one_index(ix, R, COMMON, F)
        g = r["gap"]
        r["reading"] = "shown" if g["value"] >= 0.01 and g["ci95"][0] > 0 else "not shown"
        mo["common_window"][n] = r
        mo["full_window"][n] = one_index(ix, R, ALL_MONTHS, F)[0]
    for n in MORE:
        bm = ps.boot_cagrs({k: P[x][y] for x in (n, "NIFTY50") for y in ("T", "P0") for k in [f"{x}_{y}"]})
        dd = (bm[f"{n}_T"] - bm[f"{n}_P0"]) - (bm["NIFTY50_T"] - bm["NIFTY50_P0"])
        mo["paired"][f"{n}_minus_NIFTY50"] = ps.summary(
            mo["common_window"][n]["gap"]["value"] - out["common_window"]["NIFTY50"]["gap"]["value"], dd)
    out["more_indices"] = mo

    for n in MORE:
        r, f = mo["common_window"][n], mo["full_window"][n]
        print(f"{n:17s} P0 {r['yearly_return']['P0']:+.3f} T {r['yearly_return']['T']:+.3f} gap {r['gap']['value']:+.3f} "
              f"{r['gap']['ci95']} -> {r['reading']} surv {r['survivorship_shapley']['value']:+.3f} "
              f"look {r['lookahead_shapley']['value']:+.3f} alpha {r['factor_alpha']['four']['alpha_yearly']:+.3f} "
              f"t {r['factor_alpha']['four']['alpha_t']:+.2f} cov {r['coverage']} | full {f['gap']['value']:+.3f} {f['gap']['ci95']}")
    print("paired", mo["paired"])
    for n in INDICES:
        r = out["common_window"][n]
        print(f"{n:17s} P0 {r['yearly_return']['P0']:+.3f} T {r['yearly_return']['T']:+.3f} gap {r['gap']['value']:+.3f} "
              f"{r['gap']['ci95']} surv {r['survivorship_shapley']['value']:+.3f} look {r['lookahead_shapley']['value']:+.3f} "
              f"alpha {r['factor_alpha']['four']['alpha_yearly']:+.3f} t {r['factor_alpha']['four']['alpha_t']:+.2f} "
              f"cov {r['coverage']['covered']} lv {r['coverage']['leavers']}")
    f = out["nifty50_full_window"]
    print(f"NIFTY50 full      gap {f['gap']['value']:+.3f} {f['gap']['ci95']}")
    print("size pattern", out["size_pattern"])
    print("ranse-style", out["ranse_style_smallcap250"])

    if check:
        saved = json.loads(OUT.read_text())
        moved = []
        for n in INDICES:
            a, c = saved["common_window"][n]["gap"]["value"], out["common_window"][n]["gap"]["value"]
            if abs(a - c) > TOL:
                moved.append(f"{n} {a} -> {c}")
        a, c = saved["nifty50_full_window"]["gap"]["value"], out["nifty50_full_window"]["gap"]["value"]
        if abs(a - c) > TOL:
            moved.append(f"NIFTY50 full {a} -> {c}")
        for w in ("common_window", "full_window"):
            for n in MORE:
                a, c = saved["more_indices"][w][n]["gap"]["value"], out["more_indices"][w][n]["gap"]["value"]
                if abs(a - c) > TOL:
                    moved.append(f"{n} {w} {a} -> {c}")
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
