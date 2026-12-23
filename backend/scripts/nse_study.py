"""Study 9: closing the Nifty 500 gap with NSE's own daily prices.

    cd backend && .venv/bin/python scripts/nse_prices.py          # once: download and cache NSE's files
    cd backend && .venv/bin/python scripts/nse_study.py           # the run; writes the results
    cd backend && .venv/bin/python scripts/nse_study.py --check   # re-run from the cache, exit 1 if a figure moved

Every rule here is fixed in planning/research/nse-plan.md, committed before
the first run. Output: planning/research/nse.json. Yahoo prices for the
comparison come from Study 8's code (NIFTY500_RAW_CACHE reuses one download).
"""

from __future__ import annotations

import gzip
import json
import re
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import nifty500_study as n8  # noqa: E402  (sets PRICE_CACHE=off)
from universe import all_companies, members, spells, symbol_map  # noqa: E402

CACHE = Path(__file__).resolve().parents[1] / "research_data" / "nse_cache"
START, END = n8.START, n8.END
SERIES_ORDER = {"EQ": 0, "BE": 1, "BZ": 2}
BIG_DOWN, BIG_UP = -0.5, 1.0
AGREE_WITHIN = 0.01
OUT = Path(__file__).resolve().parents[2] / "planning" / "research" / "nse.json"
COVER_TOL, DIFF_TOL = 0.005, 0.003

_NUM = r"(\d+(?:\.\d+)?)"
RE_BONUS = re.compile(r"bonus\s*" + _NUM + r"\s*:\s*" + _NUM)
RE_SPLIT = re.compile(
    r"(?:split|splt|sub-?division).*?(?:fro?m\s*)?(?:rs|re)\.?\s*" + _NUM + r".*?to\s*(?:rs|re)\.?\s*" + _NUM
)
RE_DIV = re.compile(r"(?:dividend|divdend|divided|\bdiv)\s*(?:of\s*)?[-:]?\s*(?:rs|re)\.?\s*[-:]?\s*" + _NUM)
RE_UNADJUSTED = re.compile(r"rights|demerger|de-merger|buy\s*-?\s*back|amalgamation|scheme|arrangement|reduction|spin")


# ---------------------------------------------------------------- loading


def load_bhav() -> pd.DataFrame:
    frames = []
    for f in sorted((CACHE / "bhav").glob("*.csv.gz")):
        with gzip.open(f, "rt") as fh:
            df = pd.read_csv(fh)
        df["date"] = pd.Timestamp(f.name[:8])
        frames.append(df)
    out = pd.concat(frames, ignore_index=True)
    out = out[pd.to_numeric(out["close"], errors="coerce") > 0]
    out["close"] = out["close"].astype(float)
    return out


def load_actions() -> pd.DataFrame:
    rows = []
    for f in sorted((CACHE / "ca").glob("*.json")):
        for x in json.loads(f.read_text()):
            try:
                ex = pd.Timestamp(pd.to_datetime(x.get("exDate"), format="%d-%b-%Y"))
            except (ValueError, TypeError):
                continue
            rows.append({"isin": x.get("isin"), "symbol": x.get("symbol"), "ex": ex,
                         "subject": str(x.get("subject", "")).strip().lower()})
    ca = pd.DataFrame(rows).drop_duplicates()
    factor, div, unadj, kind = [], [], [], []
    for s in ca["subject"]:
        f = 1.0
        k = []
        for a, b in RE_BONUS.findall(s):
            a, b = float(a), float(b)
            if a > 0 and b > 0:
                f *= b / (a + b)
                k.append("bonus")
        for x, y in RE_SPLIT.findall(s):
            x, y = float(x), float(y)
            if x > 0 and y > 0:
                f *= y / x
                k.append("split")
        d = sum(float(v) for v in RE_DIV.findall(s))
        if d:
            k.append("dividend")
        u = bool(RE_UNADJUSTED.search(s))
        if u:
            k.append("not adjusted")
        factor.append(f)
        div.append(d)
        unadj.append(u)
        kind.append("+".join(k) or "other")
    ca["factor"], ca["dividend"], ca["unadjusted"], ca["kind"] = factor, div, unadj, kind
    return ca


# ---------------------------------------------------------------- returns


def company_isins() -> dict[str, set[str]]:
    sm = symbol_map()
    out: dict[str, set[str]] = {}
    for isin, cur in zip(sm["isin"], sm["current_or_last_symbol"]):
        out.setdefault(cur, set()).add(isin)
    return out


def daily_returns(bhav: pd.DataFrame, ca: pd.DataFrame, companies: list[str],
                  isins: dict[str, set[str]] | None = None, drop_all_big: bool = False) -> tuple[dict, dict]:
    """Adjusted daily total returns per company, and counts for the write-up.

    `isins` maps each company to its ISINs (default: the index companies'
    map). `drop_all_big` removes every move outside the big-move band, not
    only those on days with an action the code cannot adjust."""
    isins = company_isins() if isins is None else isins
    by_isin = {k: g for k, g in bhav.groupby("isin")}
    ca_by_isin = {k: g for k, g in ca.groupby("isin")}
    ca_by_symbol = {k: g for k, g in ca.groupby("symbol")}
    sm = symbol_map()
    sym_of = {}
    for s, cur in zip(sm["symbol"], sm["current_or_last_symbol"]):
        sym_of.setdefault(cur, set()).add(s)
    by_symbol = None

    out, counts = {}, {"dropped_big_moves": 0, "linked_by_symbol": 0, "actions_used": {}}
    for c in companies:
        parts = [by_isin[i] for i in isins.get(c, ()) if i in by_isin]
        my_isins = set(isins.get(c, ()))
        if not parts:
            if by_symbol is None:
                by_symbol = {k: g for k, g in bhav.groupby("symbol")}
            parts = [by_symbol[s] for s in sym_of.get(c, {c}) | {c} if s in by_symbol]
            if parts:
                counts["linked_by_symbol"] += 1
                for p in parts:
                    my_isins |= set(p["isin"])
        if not parts:
            continue
        df = pd.concat(parts)
        df = df.assign(rank=df["series"].map(SERIES_ORDER)).sort_values(["date", "rank"])
        df = df.drop_duplicates("date", keep="first").set_index("date")
        close = df["close"]
        # Actions by ISIN, or by any ticker the company traded under (NSE's
        # list sometimes carries an ISIN the ticker history does not have).
        my_syms = sym_of.get(c, set()) | {c} | set(df["symbol"])
        hits = [ca_by_isin[i] for i in my_isins if i in ca_by_isin]
        hits += [ca_by_symbol[s] for s in my_syms if s in ca_by_symbol]
        acts = pd.concat(hits).drop_duplicates(["ex", "subject"]) if hits else None
        dates = close.index
        fac = pd.Series(1.0, index=dates)
        div = pd.Series(0.0, index=dates)
        unadj = pd.Series(False, index=dates)
        if acts is not None:
            for a in acts.itertuples():
                # Applies on the first trading day on or after the ex-date.
                pos = dates.searchsorted(a.ex)
                if pos >= len(dates) or pos == 0:
                    continue
                d = dates[pos]
                fac[d] *= a.factor
                div[d] += a.dividend
                unadj[d] |= a.unadjusted
                counts["actions_used"][a.kind] = counts["actions_used"].get(a.kind, 0) + 1
        prev = close.shift(1)
        r = (close + div) / (prev * fac) - 1
        big = ((r < BIG_DOWN) | (r > BIG_UP)) & (True if drop_all_big else unadj)
        counts["dropped_big_moves"] += int(big.sum())
        r[big] = np.nan
        out[c] = r.iloc[1:]
    return out, counts


def monthly_from_daily(rets: dict, months: pd.PeriodIndex) -> tuple[pd.DataFrame, pd.DataFrame]:
    R, C = {}, {}
    for c, r in rets.items():
        per = r.index.to_period("M")
        n = r.groupby(per).size()  # prices that month (a return exists for each but the very first)
        m = (1 + r.fillna(0.0)).groupby(per).prod() - 1
        bad = r.isna().groupby(per).any()  # a dropped day leaves the month unknown
        cov = n.reindex(months).fillna(0) >= n8.MIN_CLOSES
        R[c] = m.where(~bad).reindex(months)
        C[c] = cov
    Rd, Cd = pd.DataFrame(R), pd.DataFrame(C).fillna(False).astype(bool)
    return Rd.where(Cd), Cd


# ---------------------------------------------------------------- study


def study(yahoo: dict) -> dict:
    t0 = time.time()
    companies = all_companies(START, END)
    months = pd.period_range(START, "2025-12", freq="M")
    bhav = load_bhav()
    ca = load_actions()
    print(f"loaded {len(bhav):,} daily lines, {len(ca):,} actions, {time.time() - t0:.0f}s", flush=True)
    rets, counts = daily_returns(bhav, ca, companies)
    R, C = monthly_from_daily(rets, months)
    R = R.reindex(columns=companies)
    C = C.reindex(columns=companies).fillna(False).astype(bool)

    Ry, Cy = n8.monthly(yahoo, months)
    Ry = Ry.reindex(columns=companies)
    Cy = Cy.reindex(columns=companies).fillna(False).astype(bool)

    inm = n8.member_in_month(companies, months)
    iv = spells()
    last_end = iv.groupby("current_symbol")["end"].max()
    left = [s for s in companies if last_end[s] <= pd.Timestamp(END)]
    stayed = [s for s in companies if s not in left]

    def cov(mask, cols=None):
        cols = cols or companies
        t = int(inm[cols].values.sum())
        return round(int((inm[cols] & mask[cols]).values.sum()) / t, 4)

    by_year = {}
    for y in range(2015, 2026):
        sel = [m for m in months if m.year == y]
        t = int(inm.loc[sel].values.sum())
        by_year[str(y)] = {"nse": round(int((inm.loc[sel] & C.loc[sel]).values.sum()) / t, 4),
                           "yahoo": round(int((inm.loc[sel] & Cy.loc[sel]).values.sum()) / t, 4)}
    both = C | Cy
    still_missing = (inm & ~C).sum().sort_values(ascending=False)
    coverage = {
        "member_months": int(inm.values.sum()),
        "nse": cov(C), "yahoo": cov(Cy), "nse_or_yahoo": cov(both),
        "usable": cov(C) >= 0.95,
        "leavers": {"nse": cov(C, left), "yahoo": cov(Cy, left)},
        "still_members": {"nse": cov(C, stayed), "yahoo": cov(Cy, stayed)},
        "by_year": by_year,
        "companies_with_any_nse_price": len(rets),
        "most_uncovered_on_nse": [{"symbol": s, "uncovered_member_months": int(k)}
                                  for s, k in still_missing.head(20).items() if k > 0],
        **counts,
    }

    # Agreement with Yahoo where both cover a member-month.
    shared = R.notna() & Ry.notna() & inm
    diff = (R - Ry).where(shared)
    d = diff.stack().dropna()
    big = d.abs().sort_values(ascending=False).head(20)
    agreement = {
        "shared_company_months": int(shared.values.sum()),
        "within_1_point": round(float((d.abs() < AGREE_WITHIN).mean()), 4),
        "median_abs_diff": round(float(d.abs().median()), 5),
        "mean_diff_nse_minus_yahoo": round(float(d.mean()), 5),
        "agree": float((d.abs() < AGREE_WITHIN).mean()) >= 0.90,
        "largest": [{"month": str(m), "symbol": s, "nse": round(float(R.at[m, s]), 4),
                     "yahoo": round(float(Ry.at[m, s]), 4)} for (m, s), _ in big.items()],
    }

    # Study 8's portfolios on NSE returns.
    elig_pit = n8.member_matrix(companies, months)
    today = members(pd.Timestamp(n8.TODAY))
    elig_today = pd.DataFrame({s: [s in today] * len(months) for s in companies}, index=months)
    r_pit, n_pit, _ = n8.portfolio(R, elig_pit)
    r_today, n_today, _ = n8.portfolio(R, elig_today)
    gap = n8.boot_cagr_diff(r_today, r_pit)
    if gap["diff"] >= 0.01 and gap["ci95"][0] > 0:
        reading = "holds"
    else:
        reading = "does not hold"
    halves = {}
    for name, (a, b) in n8.HALVES.items():
        sel = (r_pit.index >= pd.Period(a[:7], "M")) & (r_pit.index < pd.Period(b[:7], "M"))
        halves[name] = {"point_in_time": round(n8.cagr(r_pit[sel]), 4),
                        "todays_list": round(n8.cagr(r_today[sel]), 4),
                        "gap": n8.boot_cagr_diff(r_today[sel], r_pit[sel])}
    return {
        "coverage": coverage,
        "agreement_with_yahoo": agreement,
        "portfolios": {
            "point_in_time": {**n8.stats(r_pit), "average_held": round(float(n_pit.mean()), 1)},
            "todays_list": {**n8.stats(r_today), "average_held": round(float(n_today.mean()), 1)},
        },
        "primary_gap": {"todays_list_minus_point_in_time": gap, "reading": reading},
        "study8_point_in_time_yearly_return": 0.1464,
        "halves": halves,
    }


def main() -> int:
    check = "--check" in sys.argv
    t0 = time.time()
    yahoo = n8.load_prices(all_companies(START, END))
    print(f"yahoo priced {len(yahoo['close'])}, {time.time() - t0:.0f}s", flush=True)
    res = study(yahoo)
    out = {"plan": "planning/research/nse-plan.md", "source": "NSE bhavcopies (EQ, BE, BZ) and corporate actions",
           "settings": {"start": START, "end": END, "min_closes_per_month": n8.MIN_CLOSES,
                        "drop_rule": {"below": BIG_DOWN, "above": BIG_UP, "only_on_unadjusted_action_days": True}},
           **res}
    print(json.dumps({"coverage": {k: out["coverage"][k] for k in ("nse", "yahoo", "nse_or_yahoo")},
                      "agreement": {k: out["agreement_with_yahoo"][k] for k in ("within_1_point", "median_abs_diff")},
                      "gap": out["primary_gap"]}, indent=2))
    print(f"total {time.time() - t0:.0f}s")
    if check:
        saved = json.loads(OUT.read_text())
        moved = []
        if abs(saved["coverage"]["nse"] - out["coverage"]["nse"]) > COVER_TOL:
            moved.append(f"coverage {saved['coverage']['nse']} -> {out['coverage']['nse']}")
        a = saved["primary_gap"]["todays_list_minus_point_in_time"]["diff"]
        b = out["primary_gap"]["todays_list_minus_point_in_time"]["diff"]
        if abs(a - b) > DIFF_TOL:
            moved.append(f"gap {a} -> {b}")
        if moved:
            print("MOVED:\n  " + "\n  ".join(moved))
            return 1
        print("coverage and the gap within tolerance")
        return 0
    OUT.write_text(json.dumps(out, indent=2) + "\n")
    print(f"wrote {OUT}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
