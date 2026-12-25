# Plan: where does the look-ahead return come from? New listings or promotions

_Written 24 Dec 2026, before any return below was computed or any join was
classified. Committed on its own so the order can be checked in git history.
Nothing below changes after the first run; anything added later is marked as
added after the results._

_Seen before writing: the paper's published figures (668 joins; future members
beat the index by a median of 30.7% in the year before joining; look-ahead 4.6
points, 5.0 by path a). Also the column layout and row count of NSE's current
equity list (`EQUITY_L.csv`, 2,663 companies, with a "DATE OF LISTING" column),
downloaded on 24 Dec 2026 to `backend/research_data/nse_cache/listing/`, which
is git-ignored and not redistributed. No listing date was matched to a company._

## Why

The paper finds that look-ahead (holding today's members before they joined)
adds about 4.6 points a year. Future members rise sharply in the year before
they join. A reviewer will ask who these companies are. They could be recent
stock-market listings that enter the index soon after listing. Or they could be
long-listed companies that grow into it. The answer tells a practitioner which
shortcut does the damage. It also tells a researcher whether excluding recent
listings from a backtest universe would remove most of the bias.

## Data, fixed now

- **Joins:** the paper's 668 Nifty 500 joins (January 2015 – December 2025, the
  first month a company is held after joining). Returns, portfolios and
  membership are exactly as in the paper.
- **Listing date** of each joining company, in this order:
  1. its "DATE OF LISTING" in NSE's current equity list, matched by ISIN, then
     by any ticker the company traded under;
  2. otherwise its first day in NSE's daily files (from 3 November 2014);
  3. a company present in the first daily file and not in the current list is
     treated as listed before November 2014.
- A company that listed after a demerger counts as a new listing. Their number
  is reported.

## Groups, fixed now

**Listing age at join:** months from the listing date to the join month.

- **New listing:** under 24 months.
- **Promotion:** 24 months or more.

## Measures, fixed now

1. **Counts:** joins and companies in each group, and the median listing age
   at join.
2. **Run-up:** the paper's event study for each group. The main figure is the
   cumulative return above the point-in-time index over months −12 to −1, as a
   mean and a median, with the event-level t-statistic.
3. **Look-ahead split.** The paper's look-ahead by path a is T minus PS. It
   comes from the cells (company, month) where a company on today's list is
   held before it joined. Each such cell is assigned to the group of the
   company's next join. Then two portfolios are formed: PS plus the new-listing
   cells, and PS plus the promotion cells. The look-ahead is split between the
   two groups by the Shapley method. 95% intervals come from the paper's
   bootstrap (block 6, 5,000 draws, seed 2026). The paired difference between
   the two parts uses the same draws.

## Questions, fixed now

**Primary:** the look-ahead parts of the two groups and their paired
difference, new listings minus promotions.

- "**Mostly new listings**" if the difference's interval is above zero.
- "**Mostly promotions**" if it is below zero.
- "**Both**" otherwise.

**Secondary:**

1. **Per join.** Each group's share of the joins next to its share of the
   look-ahead.
2. **Cut-off.** The split repeated with cut-offs of 12 and 36 months, reported
   without a reading.
3. **The practical shortcut.** Today's list with every company listed in the
   last 24 months before each month removed. That is, a backtest that skips
   recent listings, compared with the point-in-time index (gap and interval).
   This tests whether that common filter removes most of the bias.

## Expectation, written down now (not a test)

Promotions are the larger part, because most joins are long-listed companies.
New listings have the larger run-up per join, because a company that enters
soon after listing has usually risen fast from its listing price.

## Check

`jointype_study.py --check` rebuilds everything from NSE's cached files. It
exits 1 if either group's look-ahead part moves by more than 0.3 points a year.

Output: `planning/research/jointype.json`.

## Details settled while writing the code, before the first run

- A company "treated as listed before November 2014" counts as a promotion at
  every join. Its listing age is unknown, so it is left out of the median
  listing age.
- The median listing age uses only companies with a known listing date.

## Added after the results

**Listing dates, corrected after the first run.** The first run's list of new
listings included long-listed companies such as Nestlé India, Manappuram and
Avanti Feeds. NSE's current equity list gives the listing date of a company's
*current* ISIN. That ISIN changes with a face-value split or a move between
series, so the date can be years after the company first traded. The rule now
takes the earlier of that date and the company's first line in NSE's daily
files, under any ISIN with the same issuer code or any of its tickers. A company
seen in the first daily file counts as listed before November 2014.

This moved 13 companies from new listings to promotions. The first run gave
1.5 points of look-ahead for new listings and 3.5 for promotions, a difference
of −1.9 [−5.4, 1.8], read as "both". The corrected run gives 2.0, 3.0 and −1.0
[−5.6, 5.1], also "both". The primary reading did not change.

"New listing" means new to NSE. A few companies had traded for years on BSE
before listing on NSE (SpiceJet, for example). They count as new listings,
because the rule uses NSE's own files.

**Demergers counted after results (25 Dec 2026).** The plan said the number of
demerger listings would be reported. No free source marks them, so they were
marked by hand from NSE's corporate-actions files after the results were in:
38 of the 247 new-listing companies (44 of 256 joins) are demerger spin-offs,
and 7 more listed through a merger scheme. The list is in
jointype-demergers.csv. This is a count only; the split was not re-run, and
the paper's numbers are unchanged.
