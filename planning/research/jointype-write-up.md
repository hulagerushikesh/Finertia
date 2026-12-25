# Write-up: who joins, new listings or promotions?

_24 Dec 2026. Plan: [jointype-plan.md](jointype-plan.md), committed before the
first run. Results: [jointype.json](jointype.json). Script:
`backend/scripts/jointype_study.py`; its `--check` rebuilds everything from
NSE's cached files._

## The question

Look-ahead adds about 4.6 points a year to the shortcut. That is the return
from holding today's members before they joined the index. Does it come from
companies that joined soon after listing, or from long-listed companies that
grew into the index?

## Results

| | Joins | Median listing age at join | Median run-up, year before joining | Look-ahead (points a year) |
|---|---|---|---|---|
| New listings (under 24 months) | 256 | 7 months | 71.6% (21 joins with a full year) | 2.0 [0.2, 5.4] |
| Promotions (24 months or more) | 411 | 47 months (where known) | 27.0% (367 joins) | 3.0 [−0.1, 6.1] |

- **Primary reading, as fixed in the plan: "both".** New listings minus
  promotions is −1.0 points [−5.6, 5.1]. Neither group dominates.
- **New listings carry their share and no more:** 38% of the joins, 40% of the
  look-ahead.
- **The timing matters.** With a 12-month cut-off, new listings carry only 0.3
  points. A company that joins within months of listing has had little time to
  be held early. With 36 months they carry 2.0, about the same as with 24.
- **Skipping recent listings does not fix the shortcut.** Today's list with
  every company listed in the previous 24 months removed still beats the
  point-in-time index by 10.5 points [8.3, 13.1]. Without the filter the gap is
  10.8.

## What it means

The look-ahead return is not a quirk of IPOs. Long-listed companies that rise
into the index carry at least as much of it. A researcher cannot repair a
today's-list backtest by dropping recent listings. The only fix is the
membership at the time.

## Changed after the results

NSE's current equity list dates a company's *current* ISIN. That ISIN changes
with a split or a move between series. As a result, the first run counted 13
long-listed companies, such as Nestlé India, as new listings. The rule now takes
the earlier of that date and the company's first line in NSE's daily files. The
reading stayed "both", and the numbers before and after are in the plan.

## What it does not show

- **"New listing" means new to NSE.** A few companies had traded on BSE for
  years before listing on NSE, such as SpiceJet.
- **The new-listing run-up rests on 21 joins.** Only those had a full year of
  prices before joining, so 71.6% is a rough figure.
- **Demergers are counted but not split out** (count added after results, 25 Dec
  2026). Marked by hand from NSE's corporate-actions files: **38 of the 247
  new-listing companies (44 of 256 joins, 17%) are demerger spin-offs**, such as
  Jio Financial, ITC Hotels and the Raymond spin-offs. Seven more (7 joins) came
  to NSE through a merger scheme of an already-listed business, such as Max
  Healthcare and Gujarat Gas. The list is in jointype-demergers.csv. Many of
  these joins are mechanical: NSE's indices add a spin-off on the parent's
  ex-date, sometimes before it trades. The study was not re-run with demergers
  as their own group, so the headline split does not change.
- **The intervals are wide.** The study cannot rule out that one group carries
  most of the look-ahead. It only shows that neither clearly does.
