# Nifty 50, Next 50, Nifty 100, Midcap 150 and Smallcap 250 membership histories

These files are copied unchanged from
[marketcalls/india-index-pit-universe](https://github.com/marketcalls/india-index-pit-universe)
at commit `10bd1e25f93327b8b2d5f199ffcdc23bfe4c9b97` (the same commit as the
Nifty 500 files in `../nifty500`), under the MIT License (`LICENSE`, copyright
2026 Marketcalls).

| Folder | Upstream paths | Starts |
|---|---|---|
| `NIFTY50/` | `broad/{intervals,changes,validation}/NIFTY50.csv` | 1 Jan 2015 |
| `NIFTYNEXT50/` | `broad/{intervals,changes,validation}/NIFTYNEXT50.csv` | 1 Jan 2015 |
| `NIFTY100/` | `broad/{intervals,changes,validation}/NIFTY100.csv` | 1 Jan 2015 |
| `NIFTYMIDCAP150/` | `broad/{intervals,changes,validation}/NIFTYMIDCAP150.csv` | 1 Apr 2016 |
| `NIFTYSMALLCAP250/` | `broad/{intervals,changes,validation}/NIFTYSMALLCAP250.csv` | 1 Apr 2016 |

Same layout and rules as the Nifty 500 files: a spell's start is inclusive, its
end exclusive, an empty end means still a member. Tickers map to today's through
`../nifty500/symbol_map.csv`. The upstream project is an independent
reconstruction from NSE Indices press releases and archived official lists. It
is not official exchange data and is not endorsed by NSE Indices Limited. NIFTY
is a trademark of its owner.

## Independent check (Finertia, 23–24 Dec 2026)

Fourteen archived official lists that the upstream validation did not use, from the
Wayback Machine, compared by ISIN. `backend/scripts/indices_check.py` repeats it.

| Index | Archived list | Official | Reconstructed | Result |
|---|---|---|---|---|
| Nifty 50 | 22 May 2023 | 50 | 50 | exact |
| Nifty 50 | 7 Aug 2025 | 50 | 50 | exact |
| Nifty 50 | 27 Aug 2026 | 50 | 50 | exact |
| Nifty 50 | 15 Oct 2026 | 50 | 50 | exact |
| Nifty Next 50 | 24 Apr 2023 | 50 | 50 | exact |
| Nifty Next 50 | 27 Aug 2026 | 50 | 50 | exact |
| Nifty Next 50 | 30 Sep 2026 | 50 | 50 | exact |
| Nifty 100 | 27 Aug 2026 | 100 | 100 | exact |
| Nifty 100 | 13 Sep 2026 | 100 | 100 | exact |
| Nifty 100 | 30 Sep 2026 | 100 | 100 | exact |
| Midcap 150 | 8 Sep 2026 | 150 | 150 | exact |
| Midcap 150 | 12 Oct 2026 | 150 | 150 | exact |
| Smallcap 250 | 4 Sep 2026 | 250 | 250 | exact |
| Smallcap 250 | 25 Oct 2026 | 251 | 251 | exact |

Twelve of the fourteen are from 2025–26, so they test the reconstruction's recent state
more than its past. The official files themselves are not stored here.

The Nifty 100 history equals the Nifty 50 and Next 50 histories together on
every day from 2015 to 23 Dec 2026, except that it also holds Tata Motors' DVR
shares (`TATAMTRDVR`) from 29 Sep 2017 to 29 Aug 2024, a separate share class
the official file listed as a 101st line.
