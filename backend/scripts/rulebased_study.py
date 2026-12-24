"""Rule-based rebuild: does a plain "top 500 by traded value" index show the same gap?

    cd backend && .venv/bin/python scripts/rulebased_study.py           # the run; writes the results
    cd backend && .venv/bin/python scripts/rulebased_study.py --check   # rebuild from NSE's cached files, exit 1 if a gap moved

Every rule here is fixed in planning/research/rulebased-plan.md, committed
before the first run. Output: planning/research/rulebased.json. The universe
is every company share line (INE ISIN) in NSE's daily files; a company is its
ISIN's issuer code. Returns are built as in the paper. RULEBASED_CACHE (a
pickle path) keeps one build across development runs and --check never uses it.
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

import nse_study as n9  # noqa: E402
import paper_study as ps  # noqa: E402
from universe import all_companies, members, spells  # noqa: E402

MONTHS = pd.period_range("2015-05", "2025-12", freq="M")
COMMON = pd.period_range("2016-05", "2025-12", freq="M")
TODAY_REVIEW = pd.Period("2026-01", "M")
REVIEWS = [m for m in pd.period_range("2015-05", "2025-12", freq="M") if m.month in (5, 11)] + [TODAY_REVIEW]
LOOKBACK = 6
MIN_DAYS = 20
SIZE, BUFFER = 500, 600
TODAY = pd.Timestamp("2025-12-31")
TOL = 0.003
RES = Path(__file__).resolve().parents[2] / "planning" / "research"
OUT = RES / "rulebased.json"


# ---------------------------------------------------------------- data


def load_lines() -> tuple[pd.DataFrame, pd.DataFrame, dict[str, set[str]]]:
    """One price line per company and day, daily traded value per company, ISINs per company."""
    frames = []
    for f in sorted((n9.CACHE / "bhav").glob("*.csv.gz")):
        with gzip.open(f, "rt") as fh:
            b = pd.read_csv(fh)
        with gzip.open(n9.CACHE / "tv" / f.name, "rt") as fh:
            v = pd.read_csv(fh)
        b = b.merge(v, on=["symbol", "series", "isin"], how="left")
        b["date"] = pd.Timestamp(f.name[:8])
        frames.append(b)
    x = pd.concat(frames, ignore_index=True)
    x = x[x["isin"].astype(str).str.startswith("INE")]
    x = x[pd.to_numeric(x["close"], errors="coerce") > 0].copy()
    x["close"] = x["close"].astype(float)
    x["value"] = pd.to_numeric(x["value"], errors="coerce").fillna(0.0)
    x["company"] = x["isin"].str[:7]
    tv = x.groupby(["company", "date"])["value"].sum().rename("value").reset_index()
    best = x.sort_values("value", ascending=False).drop_duplicates(["company", "date"])
    isins = {c: set(g) for c, g in x.groupby("company")["isin"]}
    return best.sort_values(["date", "company"]), tv, isins


def build(drop_all_big: bool) -> dict:
    lines, tv, isins = load_lines()
    companies = sorted(isins)
    ca = n9.load_actions()
    rets, counts = n9.daily_returns(lines, ca, companies, isins=isins)
    R, _ = n9.monthly_from_daily(rets, MONTHS)
    out = {"R": R.reindex(columns=companies), "tv": tv, "isins": isins, "counts": counts,
           "last_symbol": lines.drop_duplicates("company", keep="last").set_index("company")["symbol"].to_dict()}
    if drop_all_big:
        r2, _ = n9.daily_returns(lines, ca, companies, isins=isins, drop_all_big=True)
        out["R_drop_all_big"] = n9.monthly_from_daily(r2, MONTHS)[0].reindex(columns=companies)
    days = pd.Series(sorted(lines["date"].unique()))
    out["days_per_month"] = days.groupby(days.dt.to_period("M")).size()
    return out


def load() -> dict:
    cache = os.environ.get("RULEBASED_CACHE")
    check = "--check" in sys.argv
    if cache and not check and Path(cache).exists():
        return pickle.loads(Path(cache).read_bytes())
    d = build(drop_all_big=not check)
    if cache and not check:
        Path(cache).write_bytes(pickle.dumps(d))
    return d


# ---------------------------------------------------------------- the rule


def scores(tv: pd.DataFrame, days_per_month: pd.Series, review: pd.Period) -> pd.Series:
    """Average daily traded value over the six months before `review`, eligible companies only, best first."""
    win = pd.period_range(review - LOOKBACK, review - 1, freq="M")
    t = tv[tv["date"].dt.to_period("M").isin(win)]
    total_days = int(days_per_month.reindex(win).fillna(0).sum())
    g = t.groupby("company")
    s = g["value"].sum() / total_days
    n = g.size()
    last = t[t["date"].dt.to_period("M") == review - 1]["company"].unique()
    ok = (n >= MIN_DAYS) & s.index.isin(last)
    return s[ok].sort_values(ascending=False, kind="stable")


def lists(tv, days_per_month) -> dict[pd.Period, pd.Series]:
    return {r: scores(tv, days_per_month, r) for r in REVIEWS}


def members_by_review(ranked: dict, lo: int = 0, hi: int = SIZE, buffer: bool = False) -> dict[pd.Period, set]:
    out, prev = {}, set()
    for r in REVIEWS:
        order = list(ranked[r].index)
        if not buffer:
            cur = set(order[lo:hi])
        else:
            rank = {c: i for i, c in enumerate(order)}
            stay = sorted((c for c in prev if rank.get(c, BUFFER) < BUFFER), key=rank.get)[:SIZE]
            cur = set(stay)
            for c in order:
                if len(cur) >= SIZE:
                    break
                cur.add(c)
        out[r] = cur
        prev = cur
    return out


def eligibility(by_review: dict, companies: list[str], months: pd.PeriodIndex) -> dict[str, pd.DataFrame]:
    """The list chosen at a review (data to the month before) is held from the review month."""
    held = {}
    for m in months:
        r = max(x for x in REVIEWS if x <= m and x != TODAY_REVIEW)
        held[m] = by_review[r]
    today = by_review[TODAY_REVIEW]
    cols = pd.Index(companies)
    pit = pd.DataFrame({m: cols.isin(list(held[m])) for m in months}, index=cols).T
    tod = pd.DataFrame([cols.isin(list(today))] * len(months), index=months, columns=cols)
    return {"P0": pit, "PS": pit & tod, "PU": pit | tod, "T": tod}


def run(R: pd.DataFrame, E: dict) -> tuple[dict, dict]:
    P = {k: ps.ew(R, e) for k, e in E.items()}
    return ps.decompose(P), P


def joins_per_review(by_review: dict) -> float:
    rs = [r for r in REVIEWS if r != TODAY_REVIEW]
    j = [len(by_review[b] - by_review[a]) for a, b in zip(rs, rs[1:])]
    return round(sum(j) / len(j), 1)


# ---------------------------------------------------------------- the real index


def real_index() -> tuple[dict, dict, dict]:
    comps = all_companies((MONTHS[0] - 1).to_timestamp(how="end").normalize(), pd.Timestamp("2026-01-01"))
    rets, _ = n9.daily_returns(n9.load_bhav(), n9.load_actions(), comps)
    R = n9.monthly_from_daily(rets, MONTHS)[0].reindex(columns=comps)
    E = ps.eligibility(comps, members(TODAY), months=MONTHS)
    res, P = run(R, E)
    iv = spells()
    j = iv[(iv["start"] > MONTHS[0].to_timestamp()) & (iv["start"] < pd.Timestamp("2026-01-01"))]
    extra = {"joins_per_half_year": round(len(j) / (len(MONTHS) / 6), 1), "E": E, "companies": comps}
    return res, P, extra


def main() -> int:
    check = "--check" in sys.argv
    t0 = time.time()
    d = load()
    R, tv = d["R"], d["tv"]
    comps = list(R.columns)
    print(f"{len(comps)} companies, returns and traded value in {time.time() - t0:.0f}s", flush=True)
    ranked = lists(tv, d["days_per_month"])
    base = members_by_review(ranked)
    S, SP = run(R, eligibility(base, comps, MONTHS))
    real, RP, rx = real_index()
    print(f"real index done, {time.time() - t0:.0f}s", flush=True)

    b = ps.boot_cagrs({"sT": SP["T"], "sP": SP["P0"], "rT": RP["T"], "rP": RP["P0"]})
    dpt = real["gap"]["value"] - S["gap"]["value"]
    D = ps.summary(dpt, (b["rT"] - b["rP"]) - (b["sT"] - b["sP"]))
    s_lo, d_lo, d_hi = S["gap"]["ci95"][0], D["ci95"][0], D["ci95"][1]
    if S["gap"]["value"] >= 0.01 and s_lo > 0 and d_lo <= 0 <= d_hi:
        reading = "the rule reproduces it"
    elif S["gap"]["value"] >= 0.01 and s_lo > 0 and d_lo > 0:
        reading = "the rule gives a smaller bias"
    elif s_lo > 0 and d_hi < 0:
        reading = "the rule gives a larger bias"
    else:
        reading = "not produced"

    # Overlap with the real index, by month.
    cis = n9.company_isins()
    issuers_of = {s: {i[:7] for i in cis.get(s, ()) if isinstance(i, str)} for s in rx["companies"]}
    SE = eligibility(base, comps, MONTHS)["P0"]
    shares = []
    for m in MONTHS:
        real_m = [s for s in rx["companies"] if rx["E"]["P0"].at[m, s]]
        syn_m = set(SE.columns[SE.loc[m].to_numpy()])
        if real_m:
            shares.append(sum(bool(issuers_of[s] & syn_m) for s in real_m) / len(real_m))

    buf = members_by_review(ranked, buffer=True)
    B, _ = run(R, eligibility(buf, comps, MONTHS))
    RC = R.reindex(index=COMMON)
    top50, _ = run(RC, eligibility(members_by_review(ranked, 0, 50), comps, COMMON))
    small, _ = run(RC, eligibility(members_by_review(ranked, 250, 500), comps, COMMON))
    ix = json.loads((RES / "indices.json").read_text())["common_window"]

    out = {
        "plan": "planning/research/rulebased-plan.md",
        "settings": {"window": [str(MONTHS[0]), str(MONTHS[-1])], "months": len(MONTHS),
                     "reviews": [str(r) for r in REVIEWS], "size": SIZE, "lookback_months": LOOKBACK,
                     "min_days": MIN_DAYS, "buffer_rank": BUFFER,
                     "bootstrap": {"block_months": ps.BLOCK, "draws": ps.DRAWS, "seed": ps.SEED}},
        "universe": {"companies": len(comps),
                     "companies_with_returns": int(R.notna().any().sum()),
                     "eligible_per_review": {str(r): len(v) for r, v in ranked.items()},
                     "dropped_big_moves": d["counts"]["dropped_big_moves"]},
        "primary": {"rule_based": S, "real_same_months": real, "real_minus_rule": D, "reading": reading},
        "overlap_with_real_share": round(sum(shares) / len(shares), 3),
        "joins_per_review": {"rule_based": joins_per_review(base), "real": rx["joins_per_half_year"]},
        "buffer_600": {"gap": B["gap"], "survivorship_shapley": B["survivorship_shapley"],
                       "lookahead_shapley": B["lookahead_shapley"], "yearly_return": B["yearly_return"],
                       "joins_per_review": joins_per_review(buf)},
        "size_common_window": {
            "rule_top50": {"gap": top50["gap"], "yearly_return": top50["yearly_return"]},
            "real_nifty50_gap": ix["NIFTY50"]["gap"],
            "rule_ranks_251_500": {"gap": small["gap"], "yearly_return": small["yearly_return"]},
            "real_smallcap250_gap": ix["NIFTYSMALLCAP250"]["gap"],
        },
        "today_list_examples": [d["last_symbol"].get(c, c) for c in list(ranked[TODAY_REVIEW].index[:10])],
    }
    if "R_drop_all_big" in d:
        X, _ = run(d["R_drop_all_big"], eligibility(base, comps, MONTHS))
        out["price_errors_all_big_moves_dropped"] = {"gap": X["gap"], "yearly_return": X["yearly_return"]}

    p = out["primary"]
    print(f"rule  gap {S['gap']['value']:+.4f} {S['gap']['ci95']}  surv {S['survivorship_shapley']['value']:+.4f} "
          f"look {S['lookahead_shapley']['value']:+.4f}  yr {S['yearly_return']}")
    print(f"real  gap {real['gap']['value']:+.4f} {real['gap']['ci95']}  surv {real['survivorship_shapley']['value']:+.4f} "
          f"look {real['lookahead_shapley']['value']:+.4f}  yr {real['yearly_return']}")
    print(f"real-rule {D}  -> {p['reading']}")
    print("overlap", out["overlap_with_real_share"], "joins", out["joins_per_review"])
    print("buffer", out["buffer_600"]["gap"], out["buffer_600"]["joins_per_review"])
    print("size", json.dumps(out["size_common_window"]))
    print("price errors", out.get("price_errors_all_big_moves_dropped"))
    print(f"total {time.time() - t0:.0f}s")

    if check:
        saved = json.loads(OUT.read_text())["primary"]
        moved = [f"{k} {saved[k]['gap']['value']} -> {p[k]['gap']['value']}"
                 for k in ("rule_based", "real_same_months")
                 if abs(saved[k]["gap"]["value"] - p[k]["gap"]["value"]) > TOL]
        if moved:
            print("MOVED:\n  " + "\n  ".join(moved))
            return 1
        print("both gaps within tolerance")
        return 0
    OUT.write_text(json.dumps(out, indent=2) + "\n")
    print(f"wrote {OUT}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
