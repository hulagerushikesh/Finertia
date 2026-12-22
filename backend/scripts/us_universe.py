"""Point-in-time S&P 500 membership as companies, for research scripts.

    from us_universe import companies, member_on

Data: backend/research_data/sp500 (see SOURCE.md there). The upstream history
lists tickers; a rename there is a removal plus an addition on the same day.
Here the two spells are joined into one company, so a rename is not a company
leaving. A company id is its first ticker in the chain plus its start date.
"""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path

import pandas as pd

DATA = Path(__file__).resolve().parents[1] / "research_data" / "sp500"
OPEN_END = pd.Timestamp("2100-01-01")


@lru_cache(maxsize=1)
def spells() -> pd.DataFrame:
    iv = pd.read_csv(DATA / "intervals.csv", parse_dates=["start_date", "end_date"])
    iv["end_date"] = iv["end_date"].fillna(OPEN_END)
    return iv.reset_index(drop=True)


@lru_cache(maxsize=1)
def chains() -> pd.DataFrame:
    """One row per spell with the company id it belongs to and the company's
    tickers (newest first)."""
    iv = spells().copy()
    ch = pd.read_csv(DATA / "changes.csv", parse_dates=["date"])
    # A rename where the old ticker was handed to a different company on the
    # same day (Ingersoll-Rand -> TT while Gardner Denver took IR; 21st Century
    # Fox -> TFCFA while Fox Corp took FOXA; Under Armour's class swap) has an
    # "add" row but no "remove" row, and upstream keeps one unbroken spell for
    # the old ticker. Split that spell on the day so the part before it follows
    # the renamed company and the part after it is the ticker's new owner.
    adds = ch[(ch["reason"] == "rename") & (ch["action"] == "add")]
    removes = set(zip(ch[ch["action"] == "remove"]["ticker"], ch[ch["action"] == "remove"]["date"]))
    extra = []
    for r in adds.itertuples():
        if not isinstance(r.related, str) or (r.related, r.date) in removes:
            continue
        hit = iv[(iv["ticker"] == r.related) & (iv["start_date"] < r.date) & (iv["end_date"] > r.date)]
        for j in hit.index:
            after = iv.loc[j].copy()
            after["start_date"] = r.date
            iv.at[j, "end_date"] = r.date
            extra.append(after)
            removes.add((r.related, r.date))
            ch = pd.concat([ch, pd.DataFrame([{"date": r.date, "action": "remove", "ticker": r.related,
                                               "reason": "rename", "related": r.ticker}])], ignore_index=True)
    if extra:
        iv = pd.concat([iv, pd.DataFrame(extra)], ignore_index=True)
    ren = ch[(ch["reason"] == "rename") & (ch["action"] == "remove")]
    parent = list(range(len(iv)))

    def find(i):
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i

    by_end = {(r.ticker, r.end_date): i for i, r in iv.iterrows()}
    by_start = {(r.ticker, r.start_date): i for i, r in iv.iterrows()}
    for r in ren.itertuples():
        a = by_end.get((r.ticker, r.date))
        b = by_start.get((r.related, r.date)) if isinstance(r.related, str) else None
        if a is not None and b is not None:
            parent[find(b)] = find(a)
    roots = [find(i) for i in range(len(iv))]
    iv = iv.assign(root=roots)
    first = iv.sort_values("start_date").groupby("root").first()
    iv["company"] = [f"{first.at[r, 'ticker']}@{first.at[r, 'start_date'].date()}" for r in iv["root"]]
    tick = (iv.sort_values("start_date", ascending=False).groupby("company")["ticker"]
            .apply(lambda s: tuple(dict.fromkeys(s))))
    iv["tickers"] = iv["company"].map(tick)
    return iv.drop(columns="root")


def companies(start, end) -> list[str]:
    s, e = pd.Timestamp(start), pd.Timestamp(end)
    c = chains()
    return sorted(set(c[(c["start_date"] < e) & (c["end_date"] > s)]["company"]))


def member_on(date) -> set[str]:
    d = pd.Timestamp(date)
    c = chains()
    return set(c[(c["start_date"] <= d) & (c["end_date"] > d)]["company"])


def tickers(company: str) -> tuple[str, ...]:
    c = chains()
    return c[c["company"] == company]["tickers"].iloc[0]


def member_months(company: str, months: pd.PeriodIndex) -> pd.Series:
    """True for months the company was a member on any day of."""
    c = chains()
    rows = c[c["company"] == company]
    out = pd.Series(False, index=months)
    for r in rows.itertuples():
        a, b = r.start_date, r.end_date - pd.Timedelta(days=1)
        out |= pd.Series([(m.start_time <= b) and (m.end_time >= a) for m in months], index=months)
    return out
