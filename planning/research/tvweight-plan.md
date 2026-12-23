# Plan: does the shortcut still cost money when big companies weigh more?

_Written 23 Dec 2026, while the traded-value files were downloading and before
any of them was opened or any return below was computed. Committed on its own so the order can be checked in git history.
Nothing below changes after the first run; anything added later is marked as
added after the results._

_Seen before writing: the column layout of one old-format (29 Jun 2018) and one
new-format (30 Jun 2025) NSE daily file, to find the traded-value column
(`TOTTRDVAL` and `TtlTrfVal`). No traded value was aggregated and no return was
computed._

## Why

Every result so far is equal weight: each company counts the same. Real index
funds and most institutional backtests weight by company size. Ranse (2026)
finds that under value weighting the Smallcap 250 bias can reverse sign (−2.01
points), because companies that graduate out of a small-cap index after growing
carry large weights. If that holds here, the paper's headline is an equal-weight
result only. No free history of share counts or free-float factors exists for
NSE, so market-cap weights cannot be built honestly. Traded value (rupees traded
a day) is public in NSE's own daily files and is strongly related to company
size; it is the closest weight that can be built from free data.

## Data, fixed now

- **Traded value:** NSE's daily files for the same 2,756 days as the paper, the
  same EQ, BE and BZ lines, keeping the traded-value column (rupees), downloaded
  by `nse_prices.py --traded-value` into `backend/research_data/nse_cache/tv/`
  (git-ignored, not redistributed). A company's traded value on a day is the sum
  over the ISINs and tickers the paper already links to it.
- **Returns and membership:** exactly as in the paper and the indices study.

## Weights, fixed now

For holding month t, a company's weight is proportional to its **average daily
traded value over months t−3, t−2 and t−1** (days with a file in which the
company appears), among the companies the portfolio holds that month. A company
with fewer than 20 such days is left out of the weighted portfolio that month
(and its member-months are counted as not covered). Weights are reset each month
(no drift).

## Windows and portfolios, fixed now

- **Nifty 500:** February 2015 – December 2025 (the first month with three full
  months of files before it).
- **Nifty 50, Midcap 150, Smallcap 250 and Nifty 500:** the indices study's
  common window, May 2016 – December 2025.
- Portfolios as in the paper: point in time (P0), point in time and on today's
  list (PS), point in time or on today's list (PU), today's list (T), each
  traded-value weighted. Gap = T's yearly growth − P0's; Shapley split; 95%
  intervals from a circular block bootstrap (block 6, 5,000 draws, seed 2026).

## Questions, fixed now

**Primary:** for each index, the traded-value-weighted gap and its interval.

- "**Survives**" if the gap is at least 1 point a year and its interval is above
  zero.
- "**Reverses**" if the interval is entirely below zero.
- "**Not shown**" otherwise.

**Secondary:**

1. The change from equal weight: traded-value gap minus equal-weight gap on the
   same months, with a paired bootstrap interval.
2. The Smallcap 250 Ranse-style figure (today's members against every company
   ever a member, held whenever priced) under traded-value weights, next to
   Ranse's value-weighted −2.01.
3. How concentrated the weights are: the average share of the ten largest
   weights in P0.

## Expectation, written down now (not a test)

The gap shrinks under traded-value weighting, because large companies move in
and out of the index less, and may shrink most in the Smallcap 250. Traded value
is not market value: heavily traded stocks also tend to be recent winners, so
the weights tilt towards attention as well as size. The paper will say so.

## Check

`tvweight_study.py --check` rebuilds returns and weights from NSE's cached files
and exits 1 if any index's traded-value gap moves by more than 0.3 points a
year.

Output: `planning/research/tvweight.json`.

## Added after the results

The first run left the Nifty 500 full-window portfolios empty in February and
March 2015: the code dropped the November and December 2014 files before
computing three-month averages, so weights started two months later than this
plan says. Fixed to follow the plan; the Nifty 500 full-window gap moved from
3.4 to 3.5 points a year and no reading changed. The common-window figures did
not change.
