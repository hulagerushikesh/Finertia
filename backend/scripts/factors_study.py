"""Is the shortcut's extra return just exposure to known factors?

    cd backend && .venv/bin/python scripts/factors_study.py           # the run; writes the results
    cd backend && .venv/bin/python scripts/factors_study.py --check   # factor files downloaded again, exit 1 if a primary alpha moved

Every rule here is fixed in planning/research/factors-plan.md, committed before
the first run. Output: planning/research/factors.json.

Factors: IIMA Indian Fama-French-Momentum library (India) and the Kenneth
French data library (US), downloaded into research_data/factor_cache
(git-ignored, not redistributed). Portfolio returns: India from NSE's daily
files as in the paper; US from the strategies study's cached prices
(research_data/us_cache/monthly.pkl), which that study's --check reproduced.
"""

from __future__ import annotations

import hashlib
import io
import json
import pickle
import sys
import urllib.request
import zipfile
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import nifty500_study as n8  # noqa: E402
import paper_study as ps  # noqa: E402
import strategies_study as st  # noqa: E402
import us_universe as us  # noqa: E402
from universe import all_companies, members  # noqa: E402

MONTHS = pd.period_range("2015-01", "2025-12", freq="M")
HOLD = pd.period_range("2016-01", "2025-12", freq="M")
TODAY = pd.Timestamp("2025-12-31")
NW_LAGS = 6
TOL = 0.003
CACHE = Path(__file__).resolve().parents[1] / "research_data" / "factor_cache"
OUT = Path(__file__).resolve().parents[2] / "planning" / "research" / "factors.json"

IIMA = ("https://faculty.iima.ac.in/iffm/Indian-Fama-French-Momentum/DATA/"
        "2026-09_FourFactors_and_Market_Returns_Monthly_SurvivorshipBiasAdjusted.csv")
FRENCH = "https://mba.tuck.dartmouth.edu/pages/faculty/ken.french/ftp/"
FILES = {
    "iima_monthly.csv": (IIMA, "80ab2f7581561d95f6416fbec6f2f10d2589fb2dda786e932d383cf4cdd7f9f3"),
    "ff3.zip": (FRENCH + "F-F_Research_Data_Factors_CSV.zip",
                "f1a8f8fbe751f733e5d4382744cbf0732160a288f10af8aba400867d8fa029ba"),
    "mom.zip": (FRENCH + "F-F_Momentum_Factor_CSV.zip",
                "ea83a1f0152077a624330ebe273e38b7e2c817c51950acf5365fd299b25ac60b"),
    "ff5.zip": (FRENCH + "F-F_Research_Data_5_Factors_2x3_CSV.zip",
                "d261c5ca313a95388bd06ccbd619ab2ea89e903460542ae7b3afe1ee8e4a9422"),
}
MODELS = {
    "capm": ["MKT"],
    "ff3": ["MKT", "SMB", "HML"],
    "four": ["MKT", "SMB", "HML", "MOM"],
    "ff5_mom": ["MKT", "SMB", "HML", "RMW", "CMA", "MOM"],
}


# ---------------------------------------------------------------- factor files


def fetch(check: bool) -> tuple[dict[str, bytes], dict[str, dict]]:
    CACHE.mkdir(parents=True, exist_ok=True)
    raw, hashes = {}, {}
    for name, (url, sha) in FILES.items():
        p = CACHE / name
        if check or not p.exists():
            req = urllib.request.Request(url, headers={"User-Agent": "research-script"})
            with urllib.request.urlopen(req, timeout=60) as r:
                data = r.read()
            if not check:
                p.write_bytes(data)
        else:
            data = p.read_bytes()
        got = hashlib.sha256(data).hexdigest()
        raw[name] = data
        hashes[name] = {"sha256": got, "same_as_plan": got == sha}
    return raw, hashes


def _french_monthly(blob: bytes) -> pd.DataFrame:
    z = zipfile.ZipFile(io.BytesIO(blob))
    lines = z.read(z.namelist()[0]).decode("latin-1").splitlines()
    head = next(i for i, ln in enumerate(lines) if ln.lstrip().startswith(","))  # the monthly table comes first
    rows = []
    for ln in lines[head + 1:]:
        cells = [c.strip() for c in ln.split(",")]
        if not cells[0].isdigit() or len(cells[0]) != 6:
            break
        rows.append(cells)
    cols = ["date"] + [c.strip() for c in lines[head].split(",")[1:]]
    df = pd.DataFrame(rows, columns=cols).set_index("date").astype(float) / 100
    df.index = pd.PeriodIndex([f"{d[:4]}-{d[4:]}" for d in df.index], freq="M")
    return df


def factors(raw: dict[str, bytes]) -> dict[str, pd.DataFrame]:
    ii = pd.read_csv(io.BytesIO(raw["iima_monthly.csv"]), na_values="NA")
    ii.index = pd.PeriodIndex(ii.pop("Date"), freq="M")
    ii = ii.astype(float) / 100
    india = pd.DataFrame({"MKT": ii["MF"], "SMB": ii["SMB"], "HML": ii["HML"], "MOM": ii["WML"], "RF": ii["RF"]})
    f3, mom, f5 = (_french_monthly(raw[k]) for k in ("ff3.zip", "mom.zip", "ff5.zip"))
    usf = pd.DataFrame({"MKT": f3["Mkt-RF"], "SMB": f3["SMB"], "HML": f3["HML"], "MOM": mom["Mom"],
                        "RMW": f5["RMW"], "CMA": f5["CMA"], "RF": f3["RF"]})
    return {"india": india, "us": usf}


# ---------------------------------------------------------------- regression


def ols_nw(y: pd.Series, X: pd.DataFrame, lags: int = NW_LAGS) -> dict:
    d = pd.concat([y.rename("y"), X], axis=1).dropna()
    Y = d["y"].to_numpy()
    Z = np.column_stack([np.ones(len(d)), d[X.columns].to_numpy()])
    T, k = Z.shape
    ZZi = np.linalg.inv(Z.T @ Z)
    b = ZZi @ Z.T @ Y
    e = Y - Z @ b
    u = Z * e[:, None]
    S = u.T @ u
    for j in range(1, lags + 1):
        G = u[j:].T @ u[:-j]
        S += (1 - j / (lags + 1)) * (G + G.T)
    V = ZZi @ S @ ZZi
    se = np.sqrt(np.diag(V))
    r2 = 1 - (e @ e) / ((Y - Y.mean()) @ (Y - Y.mean()))
    out = {"alpha_yearly": round(float(b[0] * 12), 4), "alpha_t": round(float(b[0] / se[0]), 2),
           "r2": round(float(r2), 3), "months": int(T), "loadings": {}}
    for i, c in enumerate(X.columns, 1):
        out["loadings"][c] = {"beta": round(float(b[i]), 3), "t": round(float(b[i] / se[i]), 2)}
    return out


def attribute(y: pd.Series, F: pd.DataFrame, models: list[str]) -> dict:
    return {"raw_yearly": round(float(y.dropna().mean() * 12), 4),
            "raw_t": round(st.nw_t(y.to_numpy()), 2),
            **{m: ols_nw(y, F[MODELS[m]]) for m in models}}


def gap_reading(raw: float, a: dict) -> dict:
    alpha, t = a["alpha_yearly"], a["alpha_t"]
    half = abs(raw) / 2
    if abs(t) < 2 and abs(alpha) <= half:
        reading = "explained by factor tilts"
    elif t * np.sign(raw) >= 2 and alpha * np.sign(raw) > half:
        reading = "not explained"
    else:
        reading = "partly explained"
    return {"reading": reading, "share_explained": round(1 - alpha / raw, 3) if raw else None}


# ---------------------------------------------------------------- data


def india_data() -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    comps = all_companies(ps.START, ps.END)
    R = ps.load_returns(comps)["R"].reindex(index=MONTHS, columns=comps)
    pit = n8.member_matrix(comps, MONTHS)
    today = members(TODAY)
    tod = pd.DataFrame({s: [s in today] * len(MONTHS) for s in comps}, index=MONTHS)
    return R, pit, tod


def us_data() -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame, dict]:
    comps = us.companies(st.START, st.END)
    saved = pickle.loads((st.US_CACHE / "monthly.pkl").read_bytes())
    R = saved["R"].reindex(index=MONTHS, columns=comps)
    ends = {m: (m - 1).to_timestamp(how="end").normalize() for m in MONTHS}
    pit = pd.DataFrame({m: {c: True for c in us.member_on(ends[m])} for m in MONTHS}).T
    pit = pit.reindex(index=MONTHS, columns=comps).fillna(False).astype(bool)
    today = us.member_on(TODAY)
    tod = pd.DataFrame({c: [c in today] * len(MONTHS) for c in comps}, index=MONTHS)
    return R, pit, tod, {"priced": int(R.notna().any().sum()), "companies": len(comps)}


def gap_part(R, pit, tod, F, models) -> dict:
    E = {"P0": pit, "PS": pit & tod, "T": tod}
    P = {k: ps.ew(R, e) for k, e in E.items()}
    rf = F["RF"].reindex(MONTHS)
    series = {"gap": P["T"] - P["P0"], "survivorship": P["PS"] - P["P0"], "lookahead": P["T"] - P["PS"],
              "P0_excess": P["P0"] - rf, "T_excess": P["T"] - rf}
    out = {k: attribute(v, F, models) for k, v in series.items()}
    out["gap"]["primary"] = gap_reading(out["gap"]["raw_yearly"], out["gap"]["four"])
    return out


def strategy_part(R, pit, tod, F, models) -> dict:
    sigs = st.signals(R)
    res = {}
    for name in st.STRATS:
        ls = {}
        for lst, e in (("point_in_time", pit), ("todays_list", tod)):
            L = st.sort_portfolios(R, sigs[name], e)
            ls[lst] = (L["top"] - L["bottom"]).reindex(HOLD)
        row = {lst: attribute(s, F, models) for lst, s in ls.items()}
        for lst in ls:
            row[lst]["alpha_conclusion"] = st.conclusion(row[lst]["four"]["alpha_t"])
        diff = attribute(ls["todays_list"] - ls["point_in_time"], F, models)
        a = diff["four"]
        diff["material"] = abs(a["alpha_yearly"]) >= 0.02 and abs(a["alpha_t"]) >= 2
        row["distortion"] = diff
        row["changes_alpha_conclusion"] = row["point_in_time"]["alpha_conclusion"] != row["todays_list"]["alpha_conclusion"]
        res[name] = row
    return res


# ---------------------------------------------------------------- main


def primaries(out: dict) -> dict[str, float]:
    p = {}
    for mk in ("india", "us"):
        p[f"{mk} gap"] = out[mk]["gap"]["gap"]["four"]["alpha_yearly"]
        for s in st.STRATS:
            for lst in ("point_in_time", "todays_list"):
                p[f"{mk} {s} {lst}"] = out[mk]["strategies"][s][lst]["four"]["alpha_yearly"]
    return p


def main() -> int:
    check = "--check" in sys.argv
    raw, hashes = fetch(check)
    F = factors(raw)
    out = {"plan": "planning/research/factors-plan.md", "factor_files": hashes,
           "settings": {"gap_months": [str(MONTHS[0]), str(MONTHS[-1])], "strategy_months": [str(HOLD[0]), str(HOLD[-1])],
                        "nw_lags": NW_LAGS, "primary_model": "four"}}
    R, pit, tod = india_data()
    out["india"] = {"gap": gap_part(R, pit, tod, F["india"], ["capm", "ff3", "four"]),
                    "strategies": strategy_part(R, pit, tod, F["india"], ["capm", "ff3", "four"])}
    print("india done", flush=True)
    R, pit, tod, cov = us_data()
    sj = json.loads(st.OUT.read_text())["us"]["coverage"]
    out["us"] = {"coverage": {**cov, "leavers": sj["leavers"], "covered": sj["covered"], "complete": sj["complete"]},
                 "gap": gap_part(R, pit, tod, F["us"], list(MODELS)),
                 "strategies": strategy_part(R, pit, tod, F["us"], list(MODELS))}
    for mk in ("india", "us"):
        g = out[mk]["gap"]
        print(f"{mk:5s} gap raw {g['gap']['raw_yearly']:+.3f} | 4f alpha {g['gap']['four']['alpha_yearly']:+.3f} "
              f"t {g['gap']['four']['alpha_t']:+.2f} R2 {g['gap']['four']['r2']} -> {g['gap']['primary']}")
        print("      loadings", g["gap"]["four"]["loadings"])
        for part in ("survivorship", "lookahead"):
            print(f"      {part:12s} raw {g[part]['raw_yearly']:+.3f} 4f alpha {g[part]['four']['alpha_yearly']:+.3f} "
                  f"t {g[part]['four']['alpha_t']:+.2f}")
        for s in st.STRATS:
            r = out[mk]["strategies"][s]
            print(f"      {s:9s} PIT a {r['point_in_time']['four']['alpha_yearly']:+.3f} t {r['point_in_time']['four']['alpha_t']:+.2f} | "
                  f"TODAY a {r['todays_list']['four']['alpha_yearly']:+.3f} t {r['todays_list']['four']['alpha_t']:+.2f} | "
                  f"dist a {r['distortion']['four']['alpha_yearly']:+.3f} t {r['distortion']['four']['alpha_t']:+.2f} "
                  f"flip {r['changes_alpha_conclusion']}")
    print("factor files", {k: v["same_as_plan"] for k, v in hashes.items()})
    if check:
        saved = primaries(json.loads(OUT.read_text()))
        new = primaries(out)
        moved = [f"{k} {saved[k]} -> {new[k]}" for k in saved if abs(saved[k] - new[k]) > TOL]
        if moved:
            print("MOVED:\n  " + "\n  ".join(moved))
            return 1
        print("every primary alpha within tolerance")
        return 0
    OUT.write_text(json.dumps(out, indent=2) + "\n")
    print(f"wrote {OUT}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
