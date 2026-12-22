"""Point-in-time Nifty 500 membership, for research scripts.

    from universe import members, month_end_members, all_companies

    members("2018-06-15")            # today's tickers of the companies in the Nifty 500 that day
    month_end_members("2018-06-30")  # same, for the last trading membership of that month

Data: backend/research_data/nifty500 (see SOURCE.md there). A change with
effective date E applies from the session of E; a membership spell's end is
exclusive and an empty end means still a member.
"""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path

import pandas as pd

DATA = Path(__file__).resolve().parents[1] / "research_data" / "nifty500"
OPEN_END = pd.Timestamp("2100-01-01")


@lru_cache(maxsize=1)
def spells() -> pd.DataFrame:
    iv = pd.read_csv(DATA / "intervals.csv", parse_dates=["start", "end"])
    iv["end"] = iv["end"].fillna(OPEN_END)
    return iv


def members(date) -> set[str]:
    d = pd.Timestamp(date)
    iv = spells()
    return set(iv[(iv["start"] <= d) & (iv["end"] > d)]["current_symbol"])


def month_end_members(date) -> set[str]:
    """Members at the close of the given day (changes effective the next
    session are not yet applied)."""
    return members(pd.Timestamp(date))


def all_companies(start, end) -> list[str]:
    """Every company that was a member at any time in [start, end)."""
    s, e = pd.Timestamp(start), pd.Timestamp(end)
    iv = spells()
    return sorted(set(iv[(iv["start"] < e) & (iv["end"] > s)]["current_symbol"]))


@lru_cache(maxsize=1)
def symbol_map() -> pd.DataFrame:
    return pd.read_csv(DATA / "symbol_map.csv")


def isin_to_symbol() -> dict[str, str]:
    sm = symbol_map()
    return dict(zip(sm["isin"], sm["current_or_last_symbol"]))


def old_to_current() -> dict[str, str]:
    out: dict[str, str] = {}
    sm = symbol_map()
    for s, c in zip(sm["symbol"], sm["current_or_last_symbol"]):
        out.setdefault(s, c)
    return out


@lru_cache(maxsize=None)
def tickers_ever(symbol: str) -> tuple[str, ...]:
    """Every NSE ticker a company has traded under, newest first."""
    sm = symbol_map()
    rows = sm[sm["current_or_last_symbol"] == symbol].sort_values("first_traded", ascending=False)
    seen: list[str] = []
    for s in [symbol, *rows["symbol"]]:
        if s not in seen:
            seen.append(s)
    return tuple(seen)
