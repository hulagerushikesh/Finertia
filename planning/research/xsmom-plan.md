# Study 3 plan: ranking stocks against each other on the 2011 Nifty 50

_Written 23 Dec 2026, before any result was computed. Committed on its own so
the order can be checked in git history. Nothing below changes after the first
run; anything added later is marked as added after the results._

_Corrections, added after the results. Nothing in the method changes: (1) this
was written on 22 Dec 2026, not 23 Dec, as the commit time shows; (2) the
research plan already uses "Study 3" for the check of the Nifty survivors on
2026, so this study is called Study 4 everywhere else._

## The question

Studies 1 and 2 timed one stock at a time. Professional equity research mostly
ranks many stocks against each other instead. The best-documented ranking is
**12–1 month momentum** (Jegadeesh and Titman 1993): stocks that rose most over
the past year, skipping the latest month, keep beating the stocks that rose least
for some months after.

**Did that ranking work on India's largest companies in 2011–2025, after
India's real trading costs, for an investor who can only buy?**

## Universe

- The Nifty 50 as it stood on 1 January 2011 (`backend/scripts/nifty_universe.py`,
  `START_2011`), the same universe as Study 2. Stocks that later collapsed
  (Reliance Communications, Reliance Power, Suzlon, Jaiprakash) are in it, so
  later losers are not removed.
- 43 of the 50 have Yahoo history. The other 7 are listed in the results with
  what happened to them. Five were mergers. Two (Jaiprakash Associates and
  Reliance Capital) collapsed, and leaving them out flatters any portfolio that
  could have held them.
- **This is a fixed 2011 group, not the index month by month.** Companies that
  joined the Nifty later (Bajaj Finance, Titan, Adani Ports and others) are not
  in it. The results say what the ranking did inside one fixed group of large
  companies.

## Method, fixed now

- **Prices:** Yahoo adjusted daily closes, 1 Jan 2011 to 1 Jan 2026, from a
  fresh download. Month-end closes give monthly returns.
- **Signal:** at each month end, each stock's return from 12 months back to
  1 month back (the latest month is skipped). A stock needs all 12 months of
  history to be ranked that month.
- **Portfolios, rebalanced monthly at the month-end close and held for the next
  month:**
  - **Winners:** the top third by signal, equal weight. This is the main test.
  - **Losers:** the bottom third, equal weight.
  - **Benchmark:** every rankable stock, equal weight, rebalanced monthly.
- **Costs:** India's per-side charges from `backend/fees.py` with 2 bps of
  slippage, charged on monthly turnover. The benchmark pays them too.
- **Main measure:** Winners' monthly return minus the benchmark's, after costs.
  Mean, t-statistic with Newey-West standard errors (lag 3), and a 95% stationary
  block-bootstrap interval for the yearly figure (block 6 months, 2,000
  resamples, fixed seed).
- **Also reported:** yearly return, volatility, Sharpe and worst fall for all
  three portfolios; Winners minus Losers (the academic long-short measure, which
  an Indian retail investor cannot hold); the two halves 2012–2018 and 2019–2025
  separately; and the same test with 6- and 9-month lookbacks, shown as a
  robustness check and never used to pick a winner.

## What counts as a result

- **Worked:** Winners beat the benchmark after costs with a Newey-West
  t-statistic above 2, and the excess is positive in both halves.
- **Did not work:** the t-statistic is below 2, or the sign flips between halves.
- Anything in between is reported as "not shown either way". A t-statistic
  above 2 on one universe and one period is evidence, not proof. Study 2 found
  that a single good number on this universe could come from one group of
  stocks, so the results also say which stocks carried the Winners portfolio.

## What it cannot show

The results are for one universe, one period and one data source, with every
trade filled at the month-end close and no tax. They describe what the ranking
did in the past. They say nothing about what it will do, and they are not
advice. Finertia is not registered with SEBI.
