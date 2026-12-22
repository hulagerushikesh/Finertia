# Study 9 plan: closing the Nifty 500 gap with NSE's own daily prices

_Written 22 Dec 2026, before any NSE price was processed for it. Committed on
its own so the order can be checked in git history. Nothing below changes after
the first run; anything added later is marked as added after the results._

_Seen before writing: one NSE daily price file from each of the two formats,
used only to read the column names, and the corporate-actions entry for
Infosys's September 2018 bonus, used to confirm that NSE's "previous close" is
not adjusted (it was 1,434.25 on the ex-date against a close of 737.15). No
return was computed._

## Why

Study 8 found that Yahoo prices only 93.6% of the Nifty 500's member-months
since 2015, and only 80% for companies that left the index. Yahoo drops a
company's whole history once it is gone. NSE's daily price files
(bhavcopies) list every security that traded each day, including ones that
later collapsed, merged or delisted. If they close the gap, the Nifty 500
universe becomes usable for cross-sectional studies, and the error from missing
companies can be measured instead of guessed.

## Data, fixed now

- **Daily prices:** NSE's equity bhavcopies for every trading day from
  3 November 2014 to 31 December 2025, from `nsearchives.nseindia.com`: the
  older format up to 5 July 2024, the newer one after. Series EQ, BE and BZ
  (shares under surveillance or in trouble move to BE or BZ, and dropping them
  would drop failing companies again). Downloaded one file at a time with a
  pause, kept on the author's machine only (not in the repository).
- **Corporate actions:** NSE's corporate-actions list, fetched month by month
  for the same period. From each entry's text:
  - **bonus a:b** (a new shares for every b held): the price before the
    ex-date is multiplied by b ÷ (a + b);
  - **split** from face value X to Y: multiplied by Y ÷ X;
  - **dividends** (interim, final or special, in rupees per share, summed when
    an entry lists more than one): added to the ex-date's close, so returns
    include dividends like Yahoo's adjusted prices.

  Rights issues, demergers, buybacks and mergers are **not** adjusted.
- **Linking to the membership history:** by ISIN, through the history's ticker
  and ISIN spans (`symbol_map.csv`), so ticker changes and ISIN changes are
  followed. If a company has more than one listed line on a day, the EQ line
  is used, then BE, then BZ.
- **Daily return:** (close + dividend) ÷ (previous trading day's close ×
  bonus and split factor) − 1. Any day with a return below −50% or above +100%
  that falls on the ex-date of an action that was not adjusted is treated as
  missing and counted. No other cleaning.
- **Monthly return** from daily returns; a company-month is **covered** if it
  has at least 15 prices that month, the same rule as Study 8.

## The questions, fixed now

1. **Coverage.** The share of Nifty 500 member-months, 2015–2025, covered by
   NSE's files alone, and by NSE and Yahoo combined (NSE first). Same splits as
   Study 8: by year, still members against leavers.
2. **Do NSE-built returns agree with Yahoo's?** For every company-month that
   both cover, the difference between the two monthly returns.
3. **Does Study 8's answer hold on NSE prices?** The same two equal-weight
   portfolios (point in time and today's list), rebalanced monthly, 2015–2025,
   built from NSE returns only.

## How the answers will be read, fixed now

- **Coverage is "usable"** if NSE alone covers at least 95% of member-months.
- **The two sources "agree"** if at least 90% of shared company-months differ by
  less than 1 percentage point. If they do not, the larger differences are
  listed and the portfolios in question 3 are reported with that caveat.
- **Study 8's answer "holds"** if the NSE-built gap (today's list minus point in
  time) is still at least 1% a year with a 95% range above zero (circular block
  bootstrap of monthly differences, block 6 months, 5,000 draws, seed 2026).
  The point-in-time return on NSE prices is also compared with Study 8's 14.6%,
  which shows how much the missing companies had moved it.

## Output

`backend/scripts/nse_prices.py` downloads and caches the files (resumable,
polite); `backend/scripts/nse_study.py` builds the returns and writes
`planning/research/nse.json`, with `--check` re-running from the cache and
failing if coverage moved by more than 0.5 points or the gap by more than 0.3%
a year. A write-up follows in `planning/research/nse-write-up.md`. No product
code changes. The NSE files are not redistributed.

_Added after the results: the agreement check found two corporate-action
matching bugs (an abbreviated split wording, and entries whose ISIN is not in
the ticker history, now also matched by ticker). Both were fixed; the
write-up gives the figures before and after._

## Limits, said now

- **Rights issues, demergers and buybacks are not adjusted.** A demerger makes
  the parent's price drop on the ex-date; the rule above removes only the
  largest of those days.
- **Corporate-action text is parsed by rules,** so an unusually worded entry
  can be missed. The agreement check with Yahoo is there to catch that where
  both sources exist.
- **Closing prices only,** no intraday data.
- **2015 onwards,** where the membership history begins.
- Not advice. This describes the past, and Finertia is not registered with
  SEBI.
