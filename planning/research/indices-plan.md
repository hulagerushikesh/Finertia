# Plan: does the shortcut's cost depend on the index? Nifty 50, Midcap 150, Smallcap 250

_Written 23 Dec 2026, before any return below was computed. Committed on its
own so the order can be checked in git history. Nothing below changes after the
first run; anything added later is marked as added after the results._

_Seen before writing: the layouts and row counts of the three membership files
named below, their upstream validation results (Nifty 50: 33 matches and 2
same-day file lags in 35 archived lists; Midcap 150: 6 of 6; Smallcap 250: 5 of
5), and the list of Wayback Machine captures of the three official files. No
return was computed._

## Why

The working paper measures the current-list shortcut on the Nifty 500 only. A
reader will ask whether the cost is a feature of that index or of index lists in
general, and how it changes with company size. The closest study, Ranse (2026),
reports a 4.94-point bias for the Nifty Smallcap 250 with a different design; a
like-for-like estimate on that index lets the paper compare directly.

## Data, fixed now

- **Membership:** `broad/intervals`, `broad/changes` and `broad/validation` for
  NIFTY50, NIFTYMIDCAP150 and NIFTYSMALLCAP250 from
  marketcalls/india-index-pit-universe at commit `10bd1e2` (the same commit and
  MIT licence as the Nifty 500 files), copied unchanged to
  `backend/research_data/nifty_indices/`.
- **Independent check:** official lists captured by the Wayback Machine that the
  upstream validation did not use, compared by ISIN (as for the Nifty 500):
  Nifty 50 on 22 May 2023, 7 Aug 2025, 27 Aug 2026 and 15 Oct 2026; Midcap 150 on
  8 Sep 2026 and 12 Oct 2026; Smallcap 250 on 4 Sep 2026 and 25 Oct 2026. Pass if
  each differs by at most one swap. Most of these are recent, so they test the
  reconstruction's current state more than its past.
- **Prices:** NSE daily files and corporate actions, built exactly as in the
  paper.
- **Today's list:** members on 31 Dec 2025.

## Window, fixed now

The Midcap 150 and Smallcap 250 histories start on 1 April 2016. Portfolios use
membership at the previous month-end, so the **common window** is May 2016 –
December 2025 (116 months), used for all three indices and for the Nifty 500
re-run on the same months, so the four are comparable. Nifty 50 is also reported
on the paper's full window (January 2015 – December 2025).

## Measures, fixed now (the paper's, unchanged)

For each index: equal-weight portfolios rebalanced monthly — point in time (P0),
point in time and on today's list (PS), point in time or on today's list (PU),
and today's list (T). The **gap** is T's yearly growth minus P0's; the Shapley
split into survivorship and look-ahead; 95% intervals from a circular block
bootstrap of months (block 6, 5,000 draws, seed 2026). Coverage of member-months,
overall and for leavers; results are "complete" if both are at least 95%.

**Primary:** the gap per index with its interval.

**Size pattern (written down now as the expectation to test):** the gap grows as
company size falls, Nifty 50 < Midcap 150 < Smallcap 250.

- "Holds" if the three point estimates are in that order.
- "Clear" if, in addition, the paired bootstrap interval of (Smallcap 250 gap −
  Nifty 50 gap) excludes zero.

**Secondary:**

1. Four-factor alpha of each index's monthly gap (T − P0), IIMA factors,
   Newey-West 6 lags, as in the factor study.
2. **Ranse-style figure for the Smallcap 250:** today's members held throughout,
   minus every company that was a member at any time in the window held in every
   month it has a price (member or not), yearly growth, same window. Reported
   next to Ranse's 4.94 with the design differences stated; not claimed to
   confirm or contradict it.

## Check

`indices_study.py --check` rebuilds returns from NSE's cached files and exits 1
if any index's gap moves by more than 0.3 points a year. `indices_check.py`
repeats the archived-list comparison.

Output: `planning/research/indices.json`.
