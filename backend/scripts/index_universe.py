"""Point-in-time membership of other Nifty indices, for research scripts.

    from index_universe import Index
    mid = Index("NIFTYMIDCAP150")
    mid.members("2019-06-28")          # today's tickers of the members that day
    mid.all_companies(start, end)      # every company that was a member in [start, end)

Data: backend/research_data/nifty_indices/<INDEX>/ (see SOURCE.md there) and,
for NIFTY500, backend/research_data/nifty500/. Same rules as universe.py: a
change with effective date E applies from the session of E; a spell's end is
exclusive and an empty end means still a member. Tickers map to today's through
the shared symbol_map.csv in research_data/nifty500.
"""

from __future__ import annotations

from functools import cached_property
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1] / "research_data"
OPEN_END = pd.Timestamp("2100-01-01")


class Index:
    def __init__(self, name: str):
        self.name = name
        self.dir = ROOT / "nifty500" if name == "NIFTY500" else ROOT / "nifty_indices" / name

    @cached_property
    def spells(self) -> pd.DataFrame:
        iv = pd.read_csv(self.dir / "intervals.csv", parse_dates=["start", "end"])
        iv["end"] = iv["end"].fillna(OPEN_END)
        return iv

    def members(self, date) -> set[str]:
        d = pd.Timestamp(date)
        iv = self.spells
        return set(iv[(iv["start"] <= d) & (iv["end"] > d)]["current_symbol"])

    def all_companies(self, start, end) -> list[str]:
        s, e = pd.Timestamp(start), pd.Timestamp(end)
        iv = self.spells
        return sorted(set(iv[(iv["start"] < e) & (iv["end"] > s)]["current_symbol"]))

    def member_matrix(self, companies: list[str], months: pd.PeriodIndex) -> pd.DataFrame:
        """M[m, s] = member at the last day of the month before m (portfolio rule)."""
        rows = {m: self.members((m - 1).to_timestamp(how="end").normalize()) for m in months}
        return pd.DataFrame({s: [s in rows[m] for m in months] for s in companies}, index=months)

    def member_in_month(self, companies: list[str], months: pd.PeriodIndex) -> pd.DataFrame:
        """True if the company was a member on any day of the month (for coverage)."""
        out = pd.DataFrame(False, index=months, columns=companies)
        for r in self.spells.itertuples():
            if r.current_symbol not in out.columns:
                continue
            a, b = r.start, r.end - pd.Timedelta(days=1)
            for m in months:
                if m.start_time <= b and m.end_time >= a:
                    out.at[m, r.current_symbol] = True
        return out
