# S&P 500 membership history

These files are copied unchanged from
[fja05680/sp500](https://github.com/fja05680/sp500) at commit
`f4ded53582bf937f7c002fb0f27640603f8c841e` (December 2026 update), under the MIT
License (`LICENSE`, copyright Farrell J. Aultman).

| File | Upstream path | What it holds |
|---|---|---|
| `intervals.csv` | `S&P 500 Ticker Intervals.csv` | membership spells by ticker: start inclusive, end exclusive, empty end = still a member |
| `changes.csv` | `inputs/sp500_changes.csv` | every dated add and remove with its reason; rows with reason `rename` link an old ticker to its new one |

The upstream project is an independent reconstruction from S&P announcements,
SEC filings and Wikipedia. It is not official S&P Dow Jones Indices data and is
not endorsed by it. S&P 500 is a trademark of its owner.

Used by `backend/scripts/us_universe.py`, which joins tickers linked by a rename
into one company so that a rename is not counted as a company leaving.
