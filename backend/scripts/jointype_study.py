"""Who joins: does the look-ahead return come from new listings or from promotions?

    cd backend && .venv/bin/python scripts/jointype_study.py           # the run; writes the results
    cd backend && .venv/bin/python scripts/jointype_study.py --check   # rebuild from NSE's cached files, exit 1 if a part moved

Every rule here is fixed in planning/research/jointype-plan.md, committed
before the first run. Output: planning/research/jointype.json. Returns,
membership and portfolios are the paper's (paper_study.py); PAPER_RET_CACHE
keeps one return build across development runs and --check never uses it.
Listing dates come from NSE's current equity list (EQUITY_L.csv, cached in
research_data/nse_cache/listing/, git-ignored), else the first day in NSE's
daily files.
"""

from __future__ import annotations

import json
import sys
import time
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import nse_study as n9  # noqa: E402
import paper_study as ps  # noqa: E402
from universe import all_companies, members, symbol_map  # noqa: E402

CUT = 24
CUTS = (12, 36)
FIRST_FILE = pd.Timestamp("2014-11-03")
TOL = 0.003
EQUITY_L = n9.CACHE / "listing" / "EQUITY_L.csv"
OUT = Path(__file__).resolve().parents[2] / "planning" / "research" / "jointype.json"


# ---------------------------------------------------------------- listing dates


def listing_dates(companies: list[str]) -> tuple[dict[str, pd.Timestamp], dict[str, str]]:
    """Listing date per company and where it came from (rule as corrected after the first run; see the plan)."""
    eq = pd.read_csv(EQUITY_L)
    eq.columns = [c.strip() for c in eq.columns]
    eq["date"] = pd.to_datetime(eq["DATE OF LISTING"].str.strip(), format="%d-%b-%Y")
    by_isin = dict(zip(eq["ISIN NUMBER"].str.strip(), eq["date"]))
    by_sym = dict(zip(eq["SYMBOL"].str.strip(), eq["date"]))
    isins = n9.company_isins()
    sm = symbol_map()
    syms: dict[str, set[str]] = {}
    for s, cur in zip(sm["symbol"], sm["current_or_last_symbol"]):
        syms.setdefault(cur, set()).add(s)
    bhav = n9.load_bhav()[["symbol", "isin", "date"]]
    bhav = bhav[bhav["isin"].astype(str).str.startswith("INE")]
    first_issuer = bhav.groupby(bhav["isin"].str[:7])["date"].min()
    first_sym = bhav.groupby("symbol")["date"].min()
    out, src = {}, {}
    for c in companies:
        my_isins = {i for i in isins.get(c, ()) if isinstance(i, str)}
        my_syms = syms.get(c, set()) | {c}
        hit = [by_isin[i] for i in my_isins if i in by_isin] or [by_sym[s] for s in my_syms if s in by_sym]
        # NSE's list dates the current ISIN, which changes with a split or a
        # move between series; any earlier line of the same issuer or ticker wins.
        seen = [first_issuer[i[:7]] for i in my_isins if i[:7] in first_issuer.index]
        seen += [first_sym[s] for s in my_syms if s in first_sym.index]
        first = min(seen) if seen else None
        if first is not None and first <= FIRST_FILE:
            out[c], src[c] = pd.Timestamp("1900-01-01"), "before_nov_2014"
        elif hit and (first is None or min(hit) <= first):
            out[c], src[c] = min(hit), "nse_list"
        elif first is not None:
            out[c], src[c] = first, "first_daily_file"
    return out, src


def age_months(listed: pd.Timestamp, month: pd.Period) -> int:
    return (month - listed.to_period("M")).n


# ---------------------------------------------------------------- the split


def split(R, E, P, joins, listed, cut: int) -> dict:
    """Shapley split of path-a look-ahead (T - PS) between new listings and promotions."""
    pit = E["P0"]
    future = E["T"] & ~pit
    nxt: dict[str, list[pd.Period]] = {}
    for s, m in joins:
        nxt.setdefault(s, []).append(m)
    new = pd.DataFrame(False, index=future.index, columns=future.columns)
    old = new.copy()
    unassigned = 0
    for s in future.columns:
        for m in future.index[future[s]]:
            later = sorted(j for j in nxt.get(s, []) if j > m)
            if not later or s not in listed:
                unassigned += 1
                continue
            if age_months(listed[s], later[0]) < cut:
                new.at[m, s] = True
            else:
                old.at[m, s] = True
    vN, vO = ps.ew(R, E["PS"] | new), ps.ew(R, E["PS"] | old)
    v0, v1 = P["PS"], P["T"]
    c = {k: ps.cagr(v) for k, v in (("0", v0), ("N", vN), ("O", vO), ("1", v1))}
    b = ps.boot_cagrs({"0": v0, "N": vN, "O": vO, "1": v1})

    def parts(x):
        n = ((x["N"] - x["0"]) + (x["1"] - x["O"])) / 2
        o = ((x["O"] - x["0"]) + (x["1"] - x["N"])) / 2
        return n, o

    pn, po = parts(c)
    bn, bo = parts(b)
    return {"new_listings": ps.summary(pn, bn), "promotions": ps.summary(po, bo),
            "new_minus_promotions": ps.summary(pn - po, bn - bo),
            "cells": {"new_listings": int(new.values.sum()), "promotions": int(old.values.sum()),
                      "unassigned": unassigned},
            "total_path_a": round(c["1"] - c["0"], 4)}


def main() -> int:
    check = "--check" in sys.argv
    t0 = time.time()
    companies = all_companies(ps.START, ps.END)
    data = ps.load_returns(companies)
    R = data["R"].reindex(columns=companies)
    today = members(ps.TODAY)
    E = ps.eligibility(companies, today)
    P = {k: ps.ew(R, e) for k, e in E.items()}
    listed, src = listing_dates(companies)
    print(f"returns and listing dates, {time.time() - t0:.0f}s", flush=True)

    sp = ps.spell_months(companies)
    joins = [(x["symbol"], x["join"]) for x in sp if x["join"] is not None]
    jl = [(s, m) for s, m in joins if s in listed]
    groups = {"new_listings": [(s, m) for s, m in jl if age_months(listed[s], m) < CUT],
              "promotions": [(s, m) for s, m in jl if age_months(listed[s], m) >= CUT]}

    def event_summary(ev):
        es = ps.event_study(R, P["P0"], ev)
        ages = [age_months(listed[s], m) for s, m in ev if src[s] != "before_nov_2014"]
        return {"joins": len(ev), "companies": len({s for s, _ in ev}),
                "median_listing_age_months": float(pd.Series(ages).median()) if ages else None,
                "runup_12m": es["windows"]["-12..-1"], "after_12m": es["windows"]["0..11"]}

    sp_main = split(R, E, P, joins, listed, CUT)
    tot = sp_main["new_listings"]["value"] + sp_main["promotions"]["value"]
    d = sp_main["new_minus_promotions"]["ci95"]
    reading = "mostly new listings" if d[0] > 0 else "mostly promotions" if d[1] < 0 else "both"

    # The practical shortcut: today's list without companies listed in the 24 months before each month.
    recent = pd.DataFrame({s: [s in listed and age_months(listed[s], m) < CUT for m in ps.MONTHS]
                           for s in companies}, index=ps.MONTHS)
    t_filtered = ps.ew(R, E["T"] & ~recent)
    bf = ps.boot_cagrs({"F": t_filtered, "P0": P["P0"], "T": P["T"]})

    out = {
        "plan": "planning/research/jointype-plan.md",
        "settings": {"cut_months": CUT, "other_cuts": list(CUTS), "window": [str(ps.MONTHS[0]), str(ps.MONTHS[-1])],
                     "bootstrap": {"block_months": ps.BLOCK, "draws": ps.DRAWS, "seed": ps.SEED}},
        "listing_date_sources": {k: sum(1 for c in companies if src.get(c) == k)
                                 for k in ("nse_list", "first_daily_file", "before_nov_2014")}
        | {"none": sum(1 for c in companies if c not in src)},
        "joins_total": len(joins), "joins_without_listing_date": len(joins) - len(jl),
        "groups": {k: event_summary(v) for k, v in groups.items()},
        "primary": {**sp_main, "reading": reading,
                    "new_listings_share_of_lookahead": round(sp_main["new_listings"]["value"] / tot, 3) if tot else None},
        "share_of_joins_new_listings": round(len(groups["new_listings"]) / len(jl), 3),
        "other_cuts": {str(c): split(R, E, P, joins, listed, c) for c in CUTS},
        "skip_recent_listings": {
            "yearly_return": round(ps.cagr(t_filtered), 4),
            "gap_vs_point_in_time": ps.summary(ps.cagr(t_filtered) - ps.cagr(P["P0"]), bf["F"] - bf["P0"]),
            "full_gap": ps.summary(ps.cagr(P["T"]) - ps.cagr(P["P0"]), bf["T"] - bf["P0"]),
        },
        "new_listing_companies": sorted({s for s, _ in groups["new_listings"]}),
    }

    p = out["primary"]
    print("sources", out["listing_date_sources"], "joins", out["joins_total"], "no date", out["joins_without_listing_date"])
    for k, g in out["groups"].items():
        print(f"{k:13s} joins {g['joins']} median age {g['median_listing_age_months']} runup {g['runup_12m']}")
    print(f"look-ahead new {p['new_listings']} promo {p['promotions']} diff {p['new_minus_promotions']} "
          f"-> {p['reading']}; share {p['new_listings_share_of_lookahead']} vs joins {out['share_of_joins_new_listings']}")
    print("cells", p["cells"], "total path a", p["total_path_a"])
    for c, s in out["other_cuts"].items():
        print(f"cut {c}: new {s['new_listings']} promo {s['promotions']}")
    print("skip recent", out["skip_recent_listings"])
    print(f"total {time.time() - t0:.0f}s")

    if check:
        saved = json.loads(OUT.read_text())["primary"]
        moved = [f"{k} {saved[k]['value']} -> {p[k]['value']}" for k in ("new_listings", "promotions")
                 if abs(saved[k]["value"] - p[k]["value"]) > TOL]
        if moved:
            print("MOVED:\n  " + "\n  ".join(moved))
            return 1
        print("both parts within tolerance")
        return 0
    OUT.write_text(json.dumps(out, indent=2, default=str) + "\n")
    print(f"wrote {OUT}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
