# Study 6 plan: can machine learning forecast Indian stock volatility better than the classic models?

_Written 22 Dec 2026, before any forecast was computed. Committed on its own so
the order can be checked in git history. Nothing below changes after the first
run; anything added later is marked as added after the results._

_Seen before writing: Yahoo has daily open, high, low and close for the 2011
Nifty 50 stocks, the Nifty 50 index (`^NSEI`) and India VIX (`^INDIAVIX`) from
January 2011 to December 2025; Reliance had 3 days with high equal to low. No
model was fitted and no forecast was made._

## The question

How much a stock will move matters to anyone sizing a position or managing risk,
and unlike the direction of a price, it can be forecast: calm and stormy spells
last. The classic models (GARCH, 2001's HAR) are hard to beat. Many papers claim
machine learning beats them; many of those compare against a weak benchmark or
tune on the test years.

This study asks one question, with the benchmark and every setting fixed now:
**on India's largest stocks, does a gradient-boosted model forecast next week's
volatility better than the best classic model given the same information?**

## Data, fixed now

- **Stocks:** the 43 stocks of the 1 January 2011 Nifty 50 that have Yahoo
  history (`START_2011`, as in Studies 2, 4 and 5). Yahoo adjusted daily open,
  high, low, close and volume, 1 Jan 2011 to 1 Jan 2026.
- **Market series:** the Nifty 50 index and India VIX, same dates.
- **Daily variance of a stock** (the building block of every target and most
  features): the overnight move squared plus the Garman-Klass range estimate
  for the trading day,
  `v = ln(O/C_prev)² + 0.5·ln(H/L)² − (2·ln2 − 1)·ln(C/O)²`.
  If high is not above low, or `v` is not positive, the squared close-to-close
  log return is used instead. Every `v` is floored at 1e-8. No other cleaning.
- **Target:** at the close of day *t*, the average daily variance over the next
  *h* trading days. **h = 5 (next week) is the primary horizon**; h = 1 and
  h = 22 are reported.

## Models, fixed now

Every model forecasts the target as a variance. Settings below are fixed: no
model is tuned on any year it is scored on.

**Classic, fitted one stock at a time:**

1. **Recent average** (naive): the average `v` of the last 22 days.
2. **EWMA** (RiskMetrics): exponentially weighted `v`, λ = 0.94.
3. **GARCH(1,1)** on daily close-to-close log returns (mean removed), Gaussian
   quasi-likelihood, then the average of its next-*h*-day forecasts.
4. **GJR-GARCH(1,1)**: GARCH with a larger response to falls.
   GARCH and GJR model close-to-close variance, which is not exactly `v`, so
   each is multiplied by one scale factor per stock, fitted on the training
   years only (average target ÷ average forecast).
5. **HAR** (Corsi): least squares of the target on the last day's `v`, the
   last week's average and the last month's average.
6. **HAR-X: the primary benchmark.** HAR plus three market inputs: India VIX
   squared (as a daily variance), and the Nifty index's last-day and last-month
   variance. This is the strongest classic model allowed the same market
   information the machine-learning models get.

HAR forecasts below a floor (the smallest training target) are raised to it.

**Machine learning, pooled across all 43 stocks:**

Inputs, all known at the close of day *t*: the logs of the stock's `v` averaged
over 1, 5, 22 and 66 days; its return that day and the fall part of it
(the return if negative, else zero); its average absolute return over 5 days;
the logs of the Nifty index's `v` over 1, 5 and 22 days; the log of India VIX
squared and its change over 5 days; the log of the day's volume over its
22-day average; and the stock's average log `v` to date (so the pooled model
knows which stocks are usually calm). The target is the log of the forecast
target; the forecast is the exponential of the prediction times the training
average of the exponential of the residuals (the smearing correction).

7. **Linear-X:** least squares on those inputs. It separates what the extra
   inputs bring from what the non-linear model brings.
8. **Gradient boosting: the primary challenger.** scikit-learn 1.10.0
   `HistGradientBoostingRegressor`, 300 rounds, learning rate 0.05, 31 leaves,
   at least 200 rows a leaf, L2 1.0, no early stopping, seed 0.
9. **Neural network:** scikit-learn `MLPRegressor`, layers of 32 and 16,
   ReLU, Adam, alpha 1e-3, inputs standardised on the training years, early
   stopping on 10% of the training rows, up to 200 passes; the average of three
   networks with seeds 0, 1, 2.

## How the models are scored, fixed now

- **Unseen years: 2016 to 2025** (ten years). Before each calendar year, every
  model is refitted on all data from 2011 up to the end of the previous year,
  and the last *h* training days are dropped so no training target overlaps the
  year being forecast. The first 66 days of each stock are a warm-up.
- **Loss:** QLIKE, `y/f − ln(y/f) − 1`, the primary loss (it ranks models
  correctly even though the daily variance is only an estimate; Patton 2011).
  Squared error on variance is reported beside it.
- **Comparison:** for a pair of models, each day's loss difference averaged
  across the stocks trading that day, then a Diebold-Mariano test with
  Newey-West errors, lag max(5, 2h).
- **Model confidence set** (Hansen, Lunde and Nason 2011), at h = 5 on QLIKE,
  the max-t version with a block bootstrap (block 22 days, 2,000 draws, seed
  2026), at 10%: the set of models not shown to be worse than the best.

## The verdict rule, fixed now

**The one primary test:** gradient boosting against HAR-X, h = 5, QLIKE.

- **"Machine learning won"** if gradient boosting's average QLIKE is lower and
  the Diebold-Mariano p-value is below 0.05.
- **"Classic won"** if HAR-X's average QLIKE is lower with p below 0.05.
- **"No difference shown"** otherwise.

Everything else is secondary and labelled so: every other pair, h = 1 and
h = 22, squared error, the confidence set, the two halves (2016–2020,
2021–2025), March to May 2020, and the share of stocks on which gradient
boosting beat HAR-X. A secondary result is never quoted as the answer.

## Output

`backend/scripts/vol_study.py` writes `planning/research/vol.json`; `--check`
re-runs it and fails if any average loss moved by more than 2% or any
Diebold-Mariano t-statistic by more than 0.3 (Yahoo revises adjusted prices a
little). A write-up follows in `planning/research/vol-write-up.md`. scikit-learn
is a research-only requirement (`backend/requirements-research.txt`); the
product's requirements and code do not change.

_Added after the results: the first re-run check moved the neural network's
figures past the tolerance on prices that differed by under one part in a
million, so `--check` no longer compares the network. Every other model and the
verdict are still checked. Details are in the write-up._

## Limits, said now

- **Daily data only.** True realised volatility uses minute prices, which are
  not free for Indian stocks. The range estimate is noisier, which makes every
  model look worse and makes differences harder to show.
- **Fixed settings.** Gradient boosting and the network might do better with
  tuning; tuning them fairly would need a further held-out period. Fixed
  settings are the honest first step.
- **43 large stocks, one period.** It says nothing about small companies or
  other markets.
- **Forecast accuracy only.** Whether a better forecast earns more (for example
  in volatility-targeted holding) is not tested here.
- Not advice. A volatility forecast says how much a price may move, not which
  way. Finertia is not registered with SEBI.
