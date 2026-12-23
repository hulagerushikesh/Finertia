"""Build backend/universes/nifty50_history.json: every Nifty 50 member since 2015, with dates.

    cd backend && .venv/bin/python scripts/nifty50_history.py

Membership comes from research_data/nifty_indices/NIFTY50 (the paper's
reconstruction, checked against archived official lists). Each company gets
its Yahoo ticker (NSE symbol + ".NS") and its membership spells. A company
Yahoo cannot price (merged or delisted, such as HDFC Ltd.) is kept with
"priced": false, so a point-in-time scan can say what it is missing instead of
silently dropping it. Only priced tickers join the nightly price load.
"""

from __future__ import annotations

import json
import sys
from datetime import date
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import data  # noqa: E402

SRC = ROOT / "research_data" / "nifty_indices" / "NIFTY50" / "intervals.csv"
OUT = ROOT / "universes" / "nifty50_history.json"


def priced(ticker: str) -> bool:
    try:
        df = data._download(ticker, "2015-01-01", f"{date.today().year + 1}-01-01")
    except Exception:  # noqa: BLE001 — anything Yahoo will not serve counts as unpriced
        return False
    return df is not None and len(df) > 250


def main() -> int:
    iv = pd.read_csv(SRC)
    companies = []
    for sym, g in iv.groupby("current_symbol", sort=True):
        t = f"{sym}.NS"
        spells = [[r.start, None if pd.isna(r.end) else r.end] for r in g.sort_values("start").itertuples()]
        companies.append({"ticker": t, "name": g["company"].iloc[0], "spells": spells, "priced": priced(t)})
        print(f"{t:18s} priced={companies[-1]['priced']} {spells}", flush=True)
    out = {
        "name": "nifty50_history",
        "title": "Nifty 50, members at the time",
        "source": "backend/research_data/nifty_indices/NIFTY50 (marketcalls/india-index-pit-universe 10bd1e2, MIT); "
                  "built by backend/scripts/nifty50_history.py",
        "as_of": date.today().isoformat(),
        "spell_rule": "start inclusive, end exclusive, null end = still a member",
    }
    # The nightly load keeps the priced tickers fresh; unpriced companies stay in "companies" only.
    out["tickers"] = sorted(c["ticker"] for c in companies if c["priced"])
    out["count"] = len(out["tickers"])
    out = {**{k: out[k] for k in ("name", "title", "source", "as_of", "spell_rule", "count", "tickers")},
           "companies": companies}
    OUT.write_text(json.dumps(out, indent=1) + "\n")
    print(f"{len(companies)} companies, {len(out['tickers'])} priced -> {OUT}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
