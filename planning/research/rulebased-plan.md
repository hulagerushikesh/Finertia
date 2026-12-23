# Plan: does a plain size rule produce the same bias? A rule-based top 500

_Written 24 Dec 2026, before any return or ranking below was computed. Committed
on its own so the order can be checked in git history. Nothing below changes
after the first run; anything added later is marked as added after the results._

_Seen before writing: the line counts of NSE's cached daily files by series (EQ
4.53 million, BE 0.42 million, BZ 0.06 million) and by ISIN prefix (INE company
shares 4.70 million, INF funds 0.30 million, IN9 partly paid and other classes
0.01 million); 3,341 INE ISINs belonging to 2,688 issuers; 1,396 to 2,237
issuers trading a day; and 166 issuers that trade under two INE ISINs on some
day (one of them on 1,346 days, the rest on at most 29). No traded value was
ranked and no return was computed._

## Why

The paper shows that testing on today's Nifty 500 list adds about 11 points a
year. A reviewer will ask why. One answer is mechanical: any index that keeps
the biggest companies will, by the end of a window, be full of companies that
grew, and short of those that shrank or stopped trading. If that is the cause,
the bias does not need NSE's committee or its free-float rules. It would then
appear in any market and could be measured where no one has rebuilt the real
membership history. If the rule-based index shows a much smaller gap, the paper
says that the official index's own choices matter, which is also a finding.

## Data, fixed now

- **Universe:** every company share line (ISIN starting INE) in NSE's daily
  files, series EQ, BE and BZ, from 3 November 2014 to 31 December 2025: the
  files the paper already uses. Funds (INF) and other share classes (IN9) are
  left out.
- **Company:** the ISIN's issuer code, its first seven characters. A company
  keeps its issuer code when it changes name, ticker or face value, so these
  do not break its history.
- **One line a day:** if a company trades under two ISINs on the same day, its
  price is the line with the larger traded value that day; its traded value is
  the sum of both.
- **Returns:** built from these lines and NSE's corporate actions exactly as in
  the paper (`nse_study.daily_returns`, at least 15 closes in a month).

## The rule, fixed now

- **Reviews** take effect at the start of every May and November, from May 2015.
  The first review uses NSE files from November 2014 to April 2015.
- **Score:** a company's rupees traded over the six calendar months before the
  review, divided by the number of NSE trading days in those months. Days it did
  not trade count as zero, so a company listed for two months scores about a
  third of one with the same daily trading that was listed all six.
- **Eligible:** at least 20 trading days in those six months, and at least one
  in the last of them.
- **Members:** the 500 eligible companies with the highest scores. No buffer,
  no committee, no free-float adjustment. Members stay until the next review,
  even if they stop trading. (Then they have no return and drop out of the
  portfolio, as in the paper.)
- **Today's list:** a review as of 1 January 2026, using July–December 2025.

## Measures, fixed now (the paper's, unchanged)

The window is **May 2015 – December 2025** (128 months). Membership in a month is
membership at the end of the month before, as in the paper. Equal-weight
portfolios rebalanced monthly:

- point in time (P0);
- point in time and on today's list (PS);
- point in time or on today's list (PU);
- today's list (T).

The **gap** is T's yearly growth minus P0's. It is split into survivorship and
look-ahead with the Shapley method. 95% intervals come from a circular block
bootstrap of months (block 6, 5,000 draws, seed 2026).

The real Nifty 500 is run through the same code on the same 128 months.

## Questions, fixed now

**Primary:** the rule-based gap S, its interval, and the paired difference
D = real gap − S, with an interval from the same bootstrap draws.

- "**The rule reproduces it**": S is at least 1 point a year, S's interval is
  above zero, and D's interval includes zero.
- "**The rule gives a smaller bias**": S is at least 1 point with its interval
  above zero, and D's interval is above zero.
- "**The rule gives a larger bias**": S's interval is above zero and D's
  interval is below zero.
- "**Not produced**": otherwise.

**Secondary:**

1. **Split.** S's survivorship and look-ahead parts next to the real index's on
   the same months.
2. **Overlap.** The average share of the real Nifty 500's members that are also
   in the rule-based index, by month.
3. **Turnover.** Companies joining at an average review, rule-based and real.
4. **Buffer.** The same rule with a buffer: a member stays while it ranks in the
   top 600, and the free places go to the best-ranked non-members. Reported
   with its gap and interval.
5. **Size.** On the indices study's common window (May 2016 – December 2025):
   the rule-based top 50 and the rule-based ranks 251–500. These are shown
   next to the real Nifty 50 and Smallcap 250 gaps from `indices.json`. No
   paired test.
6. **Price errors.** The broader universe holds many small companies whose
   splits or bonuses NSE's action list may describe in words the paper's code
   does not read. The primary run is repeated with every daily move below −50%
   or above +100% removed, not only those on days with an action the code cannot
   adjust. The gap is reported next to the primary. The primary reading uses the
   primary run.

## Expectation, written down now (not a test)

A rule-based gap of the same sign and a similar size, perhaps larger, because
ranking by traded value favours recently popular stocks and changes members
more often than NSE does. Traded value is not market value, so the rule-based
index tilts towards attention as well as size. The paper will say so.

## Check

`rulebased_study.py --check` rebuilds everything from NSE's cached files. It
exits 1 if the primary gap S or the real gap on the same months moves by more
than 0.3 points a year.

Output: `planning/research/rulebased.json`.

## Two details settled while writing the code, before the first run

- A review "taking effect at the start of May" means the list chosen from data
  up to April is held from May. This keeps the window at May 2015 – December
  2025 as written above.
- With the buffer, if more than 500 members rank in the top 600, the 500 best
  ranked stay.
