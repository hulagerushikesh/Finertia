# Plan: the two lists between the Nifty 50 and the Midcap 150, Nifty Next 50 and Nifty 100

_Written 24 Dec 2026, before any return below was computed. Committed on its
own so the order can be checked in git history. Nothing below changes after the
first run; anything added later is marked as added after the results._

_Seen before writing:_
- _the indices study's published gaps (Nifty 50 7.1, Midcap 150 7.1, Smallcap
  250 12.9 and Nifty 500 10.6 points a year, May 2016 – December 2025);_
- _the Nifty 100 files' layout (239 spells, 278 changes) and their upstream
  validation (10 of 10 archived lists match);_
- _three newer archived Nifty 100 lists, which all match exactly (below);_
- _a day-by-day comparison of the Nifty 100 history with the Nifty 50 and Next
  50 histories together, from 2015 to 23 Dec 2026. They agree on every day
  except that the Nifty 100 also holds Tata Motors' DVR shares, from 29 Sep 2017
  to 29 Aug 2024. Those were a separate share class, which is why the official
  Nifty 100 file then listed 101 lines._

_No return was computed._

## Why

The paper's indices table jumps from the Nifty 50 to the Midcap 150. The Nifty
Next 50 sits between them: the 50 companies ranked just below the Nifty 50, where
companies move in and out of the top 100. The Nifty 100 is the two together and
is a common large-cap benchmark. Two more rows show whether the bias is steady
across the large-cap end or jumps at a boundary.

## Data, fixed now

- **Membership:** `broad/{intervals,changes,validation}/NIFTY100.csv` from
  marketcalls/india-index-pit-universe at commit `10bd1e2` (MIT, the same commit
  as every other list), copied unchanged to
  `backend/research_data/nifty_indices/NIFTY100/`. The Next 50 files were added
  on 23 Dec 2026 from the same commit.
- **Independent check:** archived official lists the upstream validation did
  not use, compared by ISIN with `indices_check.py`.
  - Next 50: 24 Apr 2023, 27 Aug 2026 and 30 Sep 2026 (checked 23 Dec).
  - Nifty 100: 27 Aug, 13 Sep and 30 Sep 2026.
  - All six are exact.
- **Prices, today's list, portfolios, bootstrap and factor model:** the indices
  study's, unchanged. Today's list is the members on 31 Dec 2025.

## Windows, fixed now

- **Common window:** May 2016 – December 2025, so the rows are comparable with
  the indices table.
- **Full window:** January 2015 – December 2025, since both histories start in
  2015.

## Questions, fixed now

**Primary:** for each list, the common-window gap with its interval.

- "**Shown**" if the gap is at least 1 point a year and its interval is above
  zero.
- "**Not shown**" otherwise.

**Secondary:**

1. **Next 50 against Nifty 50:** the paired difference of the two gaps on the
   common window, from the same bootstrap draws. If it is above zero, the bias
   grows just below the top 50.
2. **Nifty 100 against Nifty 50:** the same.
3. The Shapley split, coverage of member-months (overall and leavers) and the
   four-factor alpha of the gap, as in the indices table.
4. Both gaps on the full window.

## Expectation, written down now (not a test)

The Next 50 gap is larger than the Nifty 50's, because companies enter and
leave it more often. The Nifty 100 gap lies between the two.

## Check

`indices_study.py --check` rebuilds returns from NSE's cached files. It exits 1
if any gap moves by more than 0.3 points a year, including the two new rows.
Every earlier figure in `indices.json` must stay the same.

Output: a `more_indices` section added to `planning/research/indices.json`.
