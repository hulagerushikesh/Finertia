"""The paper: where the Nifty 500 shortcut gap comes from, and how robust it is.

    cd backend && .venv/bin/python scripts/paper_study.py           # the run; writes the results
    cd backend && .venv/bin/python scripts/paper_study.py --check   # re-run from NSE's cached files, exit 1 if a figure moved

Every rule here is fixed in planning/research/paper-plan.md, committed before
the first run. Output: planning/research/paper.json. Monthly returns are built
from NSE's daily files exactly as Study 9 builds them (nse_study.py);
PAPER_RET_CACHE (a pickle path) keeps one build across development runs and
--check never uses it.
"""

from __future__ import annotations

import json
import math
import os
import pickle
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import nifty500_study as n8  # noqa: E402
import nse_study as n9  # noqa: E402
from universe import all_companies, members, spells  # noqa: E402

START, END = n8.START, n8.END
MONTHS = pd.period_range(START, "2025-12", freq="M")
TODAY = pd.Timestamp(n8.TODAY)
BLOCK, DRAWS, SEED = n8.BOOT_BLOCK, n8.BOOT_DRAWS, n8.SEED
EVENT_WINDOW = 24
RUNUP = 12
DELIST_RETURNS = (-0.30, -1.0)
RF_YEARLY = 0.065
OUT = Path(__file__).resolve().parents[2] / "planning" / "research" / "paper.json"
TOL = 0.003


# ---------------------------------------------------------------- data


def load_returns(companies: list[str]) -> dict:
    cache = os.environ.get("PAPER_RET_CACHE")
    if cache and "--check" not in sys.argv and Path(cache).exists():
        return pickle.loads(Path(cache).read_bytes())
    bhav = n9.load_bhav()
    ca = n9.load_actions()
    rets, _ = n9.daily_returns(bhav, ca, companies)
    R, _ = n9.monthly_from_daily(rets, MONTHS)
    R = R.reindex(columns=companies)
    dec = pd.Period("2025-12", "M")
    trading_dec = {c for c, r in rets.items() if (r.index.to_period("M") == dec).any()}
    out = {"R": R, "trading_dec_2025": trading_dec}
    if cache and "--check" not in sys.argv:
        Path(cache).write_bytes(pickle.dumps(out))
    return out


def eligibility(companies: list[str], today: set[str], months=MONTHS) -> dict[str, pd.DataFrame]:
    pit = n8.member_matrix(companies, months)
    tod = pd.DataFrame({s: [s in today] * len(months) for s in companies}, index=months)
    return {"P0": pit, "PS": pit & tod, "PU": pit | tod, "T": tod}


# ---------------------------------------------------------------- portfolios


def ew(R: pd.DataFrame, elig: pd.DataFrame) -> pd.Series:
    return n8.portfolio(R, elig)[0]


def ew_rebalanced(R: pd.DataFrame, elig: pd.DataFrame, every: int) -> pd.Series:
    """Equal weights reset every `every` months (counted from January); in
    between, weights drift. A held name that stops being eligible or has no
    return is sold and its weight shared equally among the rest; names that
    become eligible wait for the next reset."""
    out = []
    w = pd.Series(dtype=float)
    for i, m in enumerate(R.index):
        ok = elig.loc[m] & R.loc[m].notna()
        if i == 0 or (m.month - 1) % every == 0:
            names = ok[ok].index
            w = pd.Series(1.0 / len(names), index=names) if len(names) else pd.Series(dtype=float)
        else:
            keep = [s for s in w.index if ok.get(s, False)]
            freed = float(w.drop(keep).sum())
            w = w[keep]
            if len(w):
                w = w + freed / len(w)
        if not len(w):
            out.append(0.0)
            continue
        r = R.loc[m, w.index]
        out.append(float((w * r).sum()))
        g = w * (1 + r)
        w = g / g.sum() if g.sum() > 0 else pd.Series(dtype=float)
    return pd.Series(out, index=R.index)


def cagr(r) -> float:
    return n8.cagr(pd.Series(r))


def boot_index(T: int, block: int) -> np.ndarray:
    rng = np.random.default_rng(SEED)
    nb = math.ceil(T / block)
    starts = rng.integers(0, T, size=(DRAWS, nb))
    return ((starts[:, :, None] + np.arange(block)[None, None, :]) % T).reshape(DRAWS, -1)[:, :T]


def boot_cagrs(series: dict[str, pd.Series], block: int = BLOCK) -> dict[str, np.ndarray]:
    T = len(next(iter(series.values())))
    idx = boot_index(T, block)
    return {k: np.prod(1 + v.to_numpy()[idx], axis=1) ** (12 / T) - 1 for k, v in series.items()}


def summary(point: float, draws: np.ndarray) -> dict:
    lo, hi = np.percentile(draws, [2.5, 97.5])
    return {"value": round(point, 4), "ci95": [round(float(lo), 4), round(float(hi), 4)]}


def decompose(p: dict[str, pd.Series], block: int = BLOCK) -> dict:
    c = {k: cagr(v) for k, v in p.items()}
    b = boot_cagrs(p, block)

    def parts(x):
        surv_a, look_a = x["PS"] - x["P0"], x["T"] - x["PS"]
        look_b, surv_b = x["PU"] - x["P0"], x["T"] - x["PU"]
        return {"gap": x["T"] - x["P0"],
                "survivorship_path_a": surv_a, "lookahead_path_a": look_a,
                "lookahead_path_b": look_b, "survivorship_path_b": surv_b,
                "survivorship_shapley": (surv_a + surv_b) / 2, "lookahead_shapley": (look_a + look_b) / 2}

    pt, bd = parts(c), parts(b)
    out = {k: summary(pt[k], bd[k]) for k in pt}
    out["yearly_return"] = {k: round(v, 4) for k, v in c.items()}
    for part in ("survivorship", "lookahead"):
        s = out[f"{part}_shapley"]
        s["material"] = s["value"] >= 0.01 and s["ci95"][0] > 0
    out["main_source"] = ("lookahead" if out["lookahead_shapley"]["value"] > out["survivorship_shapley"]["value"]
                          else "survivorship")
    return out


def risk(r: pd.Series) -> dict:
    x = r.to_numpy()
    rf = (1 + RF_YEARLY) ** (1 / 12) - 1
    sd = x.std(ddof=1)
    return {**n8.stats(r),
            "sharpe_rf0": round(float(x.mean() / sd * math.sqrt(12)), 3),
            "sharpe_rf6_5": round(float((x.mean() - rf) / sd * math.sqrt(12)), 3)}


# ---------------------------------------------------------------- events


def spell_months(companies: list[str]) -> list[dict]:
    """Each membership spell as the first and the first-after-last month
    P0 holds it (Study 8's month-end rule)."""
    iv = spells()
    ends = {m: (m - 1).to_timestamp(how="end").normalize() for m in MONTHS}
    out = []
    for r in iv.itertuples():
        if r.current_symbol not in companies:
            continue
        held = [m for m in MONTHS if r.start <= ends[m] < r.end]
        if not held:
            continue
        first, after = held[0], held[-1] + 1
        out.append({"symbol": r.current_symbol,
                    "join": None if r.start_is_index_start else first,
                    "exit": after if after <= MONTHS[-1] else None})
    return out


def event_study(R: pd.DataFrame, p0: pd.Series, events: list[tuple[str, pd.Period]]) -> dict:
    X = R.sub(p0, axis=0)
    rel = range(-EVENT_WINDOW, EVENT_WINDOW + 1)
    pos = {m: i for i, m in enumerate(MONTHS)}
    mat = np.full((len(events), len(rel)), np.nan)
    for j, (s, m0) in enumerate(events):
        i0 = pos[m0]
        for k, d in enumerate(rel):
            i = i0 + d
            if 0 <= i < len(MONTHS):
                mat[j, k] = X.iat[i, X.columns.get_loc(s)]
    avg = np.nanmean(mat, axis=0)
    n = np.sum(~np.isnan(mat), axis=0)
    windows = {}
    for a, b in ((-24, -13), (-12, -1), (0, 11), (12, 23)):
        cols = [k for k, d in enumerate(rel) if a <= d <= b]
        sub = mat[:, cols]
        full = ~np.isnan(sub).any(axis=1)
        car = np.prod(1 + np.where(np.isnan(sub), 0.0, sub), axis=1)[full] - 1
        t = float(car.mean() / (car.std(ddof=1) / math.sqrt(len(car)))) if len(car) > 2 else float("nan")
        windows[f"{a}..{b}"] = {"events_with_full_window": int(len(car)),
                                "mean_cumulative_excess": round(float(car.mean()), 4),
                                "median_cumulative_excess": round(float(np.median(car)), 4),
                                "t": round(t, 2)}
    cum = np.cumsum(np.nan_to_num(avg))
    return {"events": len(events), "windows": windows,
            "monthly": [{"month": d, "avg_excess": round(float(a), 4), "events": int(k), "cumulative": round(float(c), 4)}
                        for d, a, k, c in zip(rel, avg, n, cum)]}


# ---------------------------------------------------------------- study


def study(data: dict) -> dict:
    t0 = time.time()
    companies = all_companies(START, END)
    R = data["R"].reindex(columns=companies)
    today = members(TODAY)
    E = eligibility(companies, today)
    P = {k: ew(R, e) for k, e in E.items()}
    out: dict = {"primary": decompose(P)}
    print(f"decomposition {time.time() - t0:.0f}s", flush=True)

    # 2. Who the leavers are.
    leavers = sorted({s for s in companies if s not in today})
    stopped = [s for s in leavers if s not in data["trading_dec_2025"]]
    still = [s for s in leavers if s in data["trading_dec_2025"]]
    pit = E["P0"]

    def drop(group):
        e = pit.copy()
        e[group] = False
        return ew(R, e)

    pa, pb, ps = drop(stopped), drop(still), P["PS"]
    c0, ca_, cb, cs = cagr(P["P0"]), cagr(pa), cagr(pb), cagr(ps)
    bb = boot_cagrs({"P0": P["P0"], "A": pa, "B": pb, "PS": ps})
    sh_a = ((bb["A"] - bb["P0"]) + (bb["PS"] - bb["B"])) / 2
    sh_b = ((bb["B"] - bb["P0"]) + (bb["PS"] - bb["A"])) / 2
    mm = pit.sum()
    out["leavers"] = {
        "stopped_trading": {"companies": len(stopped), "member_months": int(mm[stopped].sum()),
                            "survivorship_shapley": summary(((ca_ - c0) + (cs - cb)) / 2, sh_a)},
        "still_trading": {"companies": len(still), "member_months": int(mm[still].sum()),
                          "survivorship_shapley": summary(((cb - c0) + (cs - ca_)) / 2, sh_b)},
        "survivorship_path_a_total": round(cs - c0, 4),
        "stopped_trading_list": stopped,
    }

    # 3. Mechanism.
    sp = spell_months(companies)
    joins = [(x["symbol"], x["join"]) for x in sp if x["join"] is not None]
    exits = [(x["symbol"], x["exit"]) for x in sp if x["exit"] is not None]
    out["events"] = {"joins": event_study(R, P["P0"], joins), "exits": event_study(R, P["P0"], exits)}
    # Look-ahead from the run-up only, and from earlier only.
    join_months: dict[str, list[pd.Period]] = {}
    for s, m in joins:
        join_months.setdefault(s, []).append(m)
    runup = pd.DataFrame(False, index=MONTHS, columns=companies)
    future = E["T"] & ~pit
    for s in companies:
        if s not in join_months:
            continue
        for m in future.index[future[s]]:
            nxt = [j for j in join_months[s] if j > m]
            if nxt and (nxt[0] - m).n <= RUNUP:
                runup.at[m, s] = True
    earlier = future & ~runup
    p_run, p_early = ew(R, E["PS"] | runup), ew(R, E["PS"] | earlier)
    bl = boot_cagrs({"PS": ps, "run": p_run, "early": p_early, "T": P["T"]})
    out["lookahead_by_timing"] = {
        "future_joiner_cells": int(future.values.sum()),
        "within_12_months_before_join": {"cells": int(runup.values.sum()),
                                         "lookahead": summary(cagr(p_run) - cs, bl["run"] - bl["PS"])},
        "earlier": {"cells": int(earlier.values.sum()),
                    "lookahead": summary(cagr(p_early) - cs, bl["early"] - bl["PS"])},
        "never_joined_in_window": int((future & ~runup & ~earlier).values.sum()),
        "all_path_a": round(cagr(P["T"]) - cs, 4),
    }
    print(f"events {time.time() - t0:.0f}s", flush=True)

    # 4. Robustness.
    rob: dict = {}
    for name, every in (("quarterly", 3), ("yearly", 12)):
        rob[f"rebalance_{name}"] = decompose({k: ew_rebalanced(R, e, every) for k, e in E.items()})
    print(f"rebalancing {time.time() - t0:.0f}s", flush=True)

    hz = {}
    for y in range(2016, 2026):
        months_y = pd.period_range(START, f"{y}-12", freq="M")
        comp_y = all_companies(START, f"{y + 1}-01-01")
        Ry = R.reindex(index=months_y, columns=comp_y)
        Ey = eligibility(comp_y, members(pd.Timestamp(f"{y}-12-31")), months_y)
        a, b = ew(Ry, Ey["T"]), ew(Ry, Ey["P0"])
        bh = boot_cagrs({"T": a, "P0": b})
        hz[str(y)] = {"years": len(months_y) // 12, **summary(cagr(a) - cagr(b), bh["T"] - bh["P0"])}
    rob["horizon"] = hz
    print(f"horizon {time.time() - t0:.0f}s", flush=True)

    for v in DELIST_RETURNS:
        Rd = R.copy()
        hit = 0
        for s in companies:
            have = R[s].notna()
            if not have.any():
                continue
            last = have[have].index.max()
            nxt = last + 1
            if nxt in MONTHS and bool(pit.at[nxt, s]):
                Rd.at[nxt, s] = v
                hit += 1
        d = decompose({k: ew(Rd, e) for k, e in E.items()})
        d["member_months_set"] = hit
        rob[f"stopped_member_month_return_{int(v * 100)}pct"] = d

    pooled = R.stack().dropna()
    lo, hi = pooled.quantile([0.01, 0.99])
    rob["winsorised_1_99"] = {"bounds": [round(float(lo), 4), round(float(hi), 4)],
                              **decompose({k: ew(R.clip(lo, hi), e) for k, e in E.items()})}

    net = {}
    for k, e in E.items():
        r, _, t = n8.portfolio(R, e)
        net[k] = r - t * n8.COST
    rob["net_of_costs"] = decompose(net)

    rob["risk"] = {k: risk(P[k]) for k in ("P0", "T")}
    rob["block_length"] = {str(b): {k: decompose(P, b)[k] for k in ("gap", "survivorship_shapley", "lookahead_shapley")}
                           for b in (3, 12)}
    out["robustness"] = rob
    out["counts"] = {"companies": len(companies), "todays_members_in_universe": len(today & set(companies)),
                     "leavers": len(leavers), "joins": len(joins), "exits": len(exits)}
    print(f"done {time.time() - t0:.0f}s", flush=True)
    return out


def main() -> int:
    check = "--check" in sys.argv
    t0 = time.time()
    data = load_returns(all_companies(START, END))
    print(f"returns ready, {time.time() - t0:.0f}s", flush=True)
    res = study(data)
    out = {"plan": "planning/research/paper-plan.md",
           "settings": {"start": START, "end": END, "todays_list_date": n8.TODAY,
                        "bootstrap": {"block_months": BLOCK, "draws": DRAWS, "seed": SEED},
                        "event_window": EVENT_WINDOW, "runup_months": RUNUP, "risk_free_yearly": RF_YEARLY},
           **res}
    p = out["primary"]
    print(json.dumps({k: p[k] for k in ("gap", "survivorship_shapley", "lookahead_shapley", "main_source")}, indent=2))
    if check:
        saved = json.loads(OUT.read_text())["primary"]
        moved = [f"{k} {saved[k]['value']} -> {p[k]['value']}"
                 for k in ("gap", "survivorship_shapley", "lookahead_shapley")
                 if abs(saved[k]["value"] - p[k]["value"]) > TOL]
        if moved:
            print("MOVED:\n  " + "\n  ".join(moved))
            return 1
        print("gap and both parts within tolerance")
        return 0
    OUT.write_text(json.dumps(out, indent=2) + "\n")
    print(f"wrote {OUT}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
