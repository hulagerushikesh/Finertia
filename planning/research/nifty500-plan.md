# Study 8 plan: a survivorship-free Nifty 500, and how much the shortcut costs

_Written 22 Dec 2026, before any price was downloaded for it. Committed on its
own so the order can be checked in git history. Nothing below changes after the
first run; anything added later is marked as added after the results._

_Done before writing: the membership history was chosen and checked (below).
No Nifty 500 price was fetched and no return was computed._

## Why

Studies 4, 6 and 7 used 43 stocks: the 2011 Nifty 50 that Yahoo still has.
Each said the same thing: too few stocks, and a fixed list. A real
cross-sectional study needs a wide universe **as it stood on each date**:
companies that later collapsed, merged or were dropped must be in it while
they were members, and companies that joined later must not be in it before
they joined.

## The membership history, fixed now

- **Source:** the Nifty 500 history from the open
  [india-index-pit-universe](https://github.com/marketcalls/india-index-pit-universe)
  project (MIT License), pinned at commit `10bd1e2`. It rebuilds membership
  from every NSE Indices press release since 2014, starting from today's
  official list and undoing each change. Its own check against 12 archived
  official lists found no unexplained difference.
- **Our own check, before this plan:** six other archived official lists (May
  2022 to October 2026), which the project had not used, were compared by
  ISIN. Five matched exactly. The sixth had one swap on the day a change took
  effect, because the official file had not been refreshed yet. Copied into
  `backend/research_data/nifty500/` with `SOURCE.md`; repeated by
  `backend/scripts/universe_check.py`.
- **Window:** 1 January 2015 to 31 December 2025. In that window, 939
  companies were members at some point.
- **Building it ourselves** from the press releases was considered and set
  aside: the open project already does exactly that, with sources for every
  change, and it passed our check. Re-parsing about 200 PDFs would add time,
  not accuracy.

## The questions

1. **Coverage: how much of the true universe does free data reach?** For each
   company, Yahoo's adjusted daily closes are looked up under its current NSE
   ticker, then under each older ticker it traded under (newest first). A
   company-month counts as **covered** if Yahoo has at least 15 closes in that
   month. Reported: the share of member-months covered, overall and by year;
   the share among companies that **left** the index before 2026 against those
   still in it; and the names of the largest uncovered companies.
2. **Survivorship bias: how much does using today's list flatter results?**
   Two equal-weight portfolios, rebalanced at each month end, January 2015 to
   December 2025, no costs:
   - **Point in time:** each month, the companies in the Nifty 500 at the
     previous month's last close that are covered that month;
   - **Today's list:** each month, the companies in the Nifty 500 on 31
     December 2025 that are covered that month (the usual shortcut).

   **The primary figure** is the difference in yearly return, today's list
   minus point in time, with a 95% range from a circular block bootstrap of the
   monthly differences (block 6 months, 5,000 draws, seed 2026).

## How the answers will be read, fixed now

- **Coverage is "usable"** if at least 95% of member-months are covered.
  Otherwise the study says so plainly, and later studies on this universe must
  report the gap.
- **Survivorship bias is "material"** if the difference is at least 1% a year
  and its 95% range is above zero. "Not shown" if the range includes zero.
- **The missing companies matter.** Uncovered company-months are left out of
  the point-in-time portfolio, and the companies most likely to be missing are
  the ones that failed. So the point-in-time return is, if anything, too high,
  and the measured bias is a **lower bound**. A worst case is reported beside
  it: every member whose Yahoo history stops while it was in the index is
  counted as losing all its value at its last close.

## Secondary, reported and never quoted as the answer

- yearly return, volatility and worst fall of both portfolios, and of the
  Nifty 500 index itself (`^CRSLDX` on Yahoo, if available) as a sanity check
  for the point-in-time portfolio;
- the same two portfolios with India's costs (0.1312% of money traded);
- the two halves, 2015–2020 and 2021–2025;
- monthly turnover of each portfolio.

## Output

`backend/scripts/nifty500_study.py` writes `planning/research/nifty500.json`;
`--check` re-runs it on fresh prices and fails if the coverage share moved by
more than 1 point or the primary difference by more than 0.3% a year. The
membership helper `backend/scripts/universe.py` is for later studies. A
write-up follows in `planning/research/nifty500-write-up.md`. No product code
changes.

_Added after the results: (1) Yahoo returned "no data" for some companies it
does price when asked for many at once, so every miss is now retried one at a
time, twice, before it counts as uncovered. (2) The worst-case rule never
triggered, because Yahoo drops a departed company's whole history rather than
cutting it short. Both are explained in the write-up._

## Limits, said now

- **Yahoo only.** Companies Yahoo has dropped cannot be priced. The study
  measures this gap; it cannot close it. NSE's own daily files (bhavcopies)
  would, and are the next step if coverage falls short.
- **Equal weight, not the index's own weights.** The Nifty 500 weights by
  free-float market value; equal weight leans on the smaller companies.
- **Adjusted closes from Yahoo,** which are sometimes wrong around splits and
  bonuses. No cleaning beyond dropping non-positive prices.
- **2015 onwards.** The membership history starts in 2015.
- Not advice. This describes the past, and Finertia is not registered with
  SEBI.
