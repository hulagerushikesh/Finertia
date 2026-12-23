# Plan: is the shortcut's extra return just factor exposure?

_Written 23 Dec 2026, before any regression below was run. Committed on its own
so the order can be checked in git history. Nothing below changes after the
first run; anything added later is marked as added after the results._

_Seen before writing: the paper's and the strategies study's published results
(paper.json, strategies.json); the layouts of the factor files named below; and
one data check on the Indian market column. Over 2016–2025 the IIMA market
column plus the risk-free column averages 1.4 points a year above the Nifty 500
price index (dividends), while the market column alone averages 4.1 points
below it. So the market column is already an excess return (market minus the
91-day T-bill), as the IIMA working paper defines it. No regression was run._

## Why

The paper shows today's Nifty 500 list adds 10.8 points a year to an
equal-weight portfolio, and the strategies study shows the shortcut flips the
low-volatility verdict in India and the US. A quant reader's first question is:
is that extra return a new "alpha", or only a tilt towards known factors
(market, size, value, momentum) that a standard model already prices? If the
shortcut's extra return loads on known factors, a researcher who controls for
them is partly protected; if it survives as alpha, the shortcut fabricates
skill that factor models do not catch.

## Factor data, fixed now

| | India | United States |
|---|---|---|
| Source | IIMA Indian Fama-French-Momentum data library (Agarwalla, Jacob and Varma), release 2026-09, file `2026-09_FourFactors_and_Market_Returns_Monthly_SurvivorshipBiasAdjusted.csv` | Kenneth French data library: `F-F_Research_Data_Factors_CSV.zip`, `F-F_Momentum_Factor_CSV.zip`, `F-F_Research_Data_5_Factors_2x3_CSV.zip` (built from the 202610 CRSP database) |
| Factors | MF (market minus risk-free), SMB, HML, WML, RF | Mkt-RF, SMB, HML, Mom, RF; RMW, CMA for the robustness model |

SHA-256 of the files as downloaded on 23 Dec 2026:

- IIMA monthly: `80ab2f7581561d95f6416fbec6f2f10d2589fb2dda786e932d383cf4cdd7f9f3`
- French 3 factors: `f1a8f8fbe751f733e5d4382744cbf0732160a288f10af8aba400867d8fa029ba`
- French momentum: `ea83a1f0152077a624330ebe273e38b7e2c817c51950acf5365fd299b25ac60b`
- French 5 factors: `d261c5ca313a95388bd06ccbd619ab2ea89e903460542ae7b3afe1ee8e4a9422`

The files are downloaded by the script into `backend/research_data/factor_cache/`
(git-ignored, not redistributed). Both libraries are cited in the paper. All
values are percent a month and are divided by 100.

Portfolio returns are the ones already published: India from NSE's daily files
(as in the paper), US from the cached Yahoo/Tiingo prices that the strategies
study's check reproduced.

## Models, fixed now

1. CAPM: market.
2. Three-factor: market, SMB, HML.
3. **Four-factor (primary):** market, SMB, HML, momentum (WML in India, Mom in
   the US). This is the richest model available for India, so it is the primary
   model in both markets.
4. US only, robustness: five factors plus momentum.

Each regression is ordinary least squares of a monthly return on the factors
with an intercept. **Alpha** is the intercept × 12, in percent a year, with a
Newey-West t-statistic (6 lags, as in the strategies study). Loadings are
reported with their Newey-West t-statistics, and R².

## Part A: the index gap

Equal-weight portfolios rebalanced monthly, exactly as in the paper: point in
time (P0), point in time and still on today's list (PS), and today's list (T).

- India: the paper's portfolios, January 2015 – December 2025 (132 months).
- US: the same three portfolios on the S&P 500, built here from the strategies
  study's membership and prices, January 2015 – December 2025. This US gap is a
  new figure; because US prices for leavers are incomplete (87.9% of their
  member-months), it is reported with that coverage and called incomplete.

Series regressed:

- **The gap:** T − P0 (a zero-cost difference, so no risk-free deduction).
- **Survivorship part:** PS − P0. **Look-ahead part:** T − PS. (These are the
  monthly differences along one path, not the paper's Shapley split of yearly
  growth, so they need not match it exactly.)
- P0 and T on their own, as returns minus the risk-free rate, to show each
  portfolio's loadings.

**Primary reading for the gap, per market, under the four-factor model:**

- "**Explained by factor tilts**" if the alpha's |t| < 2 and |alpha| is at most
  half of the raw mean gap (mean monthly gap × 12).
- "**Not explained**" if the alpha has t ≥ 2 in the raw gap's direction and is
  more than half of the raw mean gap.
- "**Partly explained**" otherwise.

The share explained is reported as 1 − alpha ÷ raw mean gap.

## Part B: strategy verdicts after factors

The long-short (best fifth minus worst fifth) monthly series of the four
strategies in the strategies study (momentum 12−1, short-term reversal, low
volatility, 52-week high), on each list and in each market, January 2016 –
December 2025, rebuilt with the strategies study's own functions.

- The **alpha conclusion** on a list is "works" if the four-factor alpha's
  t ≥ 2, "reversed" if t ≤ −2, and "not shown" otherwise.
- The shortcut **changes the alpha conclusion** if the two lists differ.
- The **alpha distortion** is the four-factor alpha of (today's list − point in
  time); it is **material** if at least 2 points a year with |t| ≥ 2.

Known limitation, stated now: the momentum strategy's alpha against a model
that contains a momentum factor is mechanically small; it is reported but not
read as evidence either way.

## Expectations, written down now (not tests)

- The gap loads positively on momentum (companies that stayed or joined had
  been rising) and may load on size.
- Much of the low-volatility distortion is market exposure: on today's list the
  high-volatility fifth is full of high-beta survivors of a rising market.

## Check

`factors_study.py --check` downloads the factor files again and re-runs; it
exits 1 if any primary alpha (the four-factor gap alpha per market and every
strategy's four-factor long-short alpha on each list) moves by more than 0.3
points a year. The French library revises its files monthly, so small moves are
possible; the check reports any changed file hash.

Output: `planning/research/factors.json`.
