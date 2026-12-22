# Nifty 500 membership history, 2015 onwards

These files are copied unchanged from
[marketcalls/india-index-pit-universe](https://github.com/marketcalls/india-index-pit-universe)
at commit `10bd1e25f93327b8b2d5f199ffcdc23bfe4c9b97` (build of 30 November
2026), under the MIT License (`LICENSE`, copyright 2026 Marketcalls).

| File | Upstream path | What it holds |
|---|---|---|
| `intervals.csv` | `broad/intervals/NIFTY500.csv` | membership spells: start inclusive, end exclusive, empty end = still a member |
| `changes.csv` | `broad/changes/NIFTY500.csv` | every dated add and remove, with the NSE Indices press release it came from |
| `validation.csv` | `broad/validation/NIFTY500.csv` | the upstream check against archived official lists |
| `symbol_map.csv` | `symbol_map.csv` | ticker and ISIN spans, for mapping old tickers to today's |

The upstream project is an independent reconstruction from NSE Indices press
releases and archived official lists. It is not official exchange data and is
not endorsed by NSE Indices Limited. NIFTY is a trademark of its owner.

## Independent check (Finertia, 22 Dec 2026)

Six archived copies of the official Nifty 500 list, which the upstream
validation did not use, were downloaded from the Wayback Machine and compared
with these files by ISIN. `backend/scripts/universe_check.py` repeats it.

| Archived list | Official | Reconstructed | Result |
|---|---|---|---|
| 4 May 2022 | 501 | 501 | one swap: the list still showed Aarti Industries and not GMR, a change effective that same day (the file had not yet been refreshed) |
| 4 Apr 2023 | 501 | 501 | exact |
| 26 Feb 2024 | 501 | 501 | exact |
| 27 Aug 2026 | 500 | 500 | exact |
| 9 Oct 2026 | 501 | 501 | exact |
| 22 Oct 2026 | 501 | 501 | exact |

The official files themselves are not stored here.
