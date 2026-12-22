# Study 7 plan: does a better volatility forecast earn more?

_Written 22 Dec 2026, before any position was sized. Committed on its own so
the order can be checked in git history. Nothing below changes after the first
run; anything added later is marked as added after the results._

_Known before writing: Study 6's results. Its forecasts are reused here
unchanged; no sizing, return or Sharpe ratio has been computed from them._

## The question

Study 6 found that some models forecast next week's volatility better than
others. Linear-X was the most accurate, and HAR was the best classic model.
A forecast is only worth something if it changes a decision. The decision here
is how much of a stock to hold.

**When each stock's position is sized from a volatility forecast, does the more
accurate forecast (Linear-X) give a better return for the risk than the best
classic one (HAR)?**

## The sizing rule, fixed now

- **Forecasts:** Study 6's next-week (h = 5) forecasts, from
  `backend/scripts/vol_study.py`, unchanged: refitted before each year on past
  data only, unseen years 2016–2025.
- **Target:** each stock aims for **25% volatility a year**. The forecast
  becomes a yearly volatility, `σ = √(252 × forecast)`, and the position is
  `min(1, 0.25 ÷ σ)` of the stock's money. The rest sits in cash earning
  nothing. The position is never above 1: no borrowing, and no shorting, as for
  an Indian retail investor.
- **Timing:** positions are reset every 5 trading days, from the first trading
  day of 2016. A forecast made at a day's close is traded at the **next** day's
  close, so no trade uses a price it could not have seen.
- **Between resets** the position drifts with the stock price and is not
  topped up.
- **Costs:** India's charges plus 2 bps of slippage, **0.1312% of the money
  traded**, the same as Study 4.
- **Portfolio:** the 43 stocks' sized positions held equally. Each day's
  portfolio return is the average of the stocks' returns that day, which
  assumes the stocks are rebalanced against each other for free. This applies
  to every model alike.

## What is compared, fixed now

- **Sized by each model:** recent average, EWMA, GARCH, GJR-GARCH, HAR, HAR-X,
  Linear-X and gradient boosting. The neural network is left out because its
  Study 6 forecasts were not stable.
- **Holding:** a position of 1 throughout. This is the plain buy-and-hold of
  all 43 stocks.
- **Perfect foresight:** sized from the variance that actually happened over
  the next 5 days. Nobody can trade this; it shows the most a perfect forecast
  could add.

## The verdict rule, fixed now

**The one primary test:** the portfolio sized by Linear-X against the one sized
by HAR, on the Sharpe ratio after costs, 2016–2025. The difference is tested
with a circular block bootstrap of the two daily return series together (block
22 days, 5,000 draws, seed 2026), two-sided.

- **"The better forecast earned more"** if Linear-X's Sharpe is higher and
  p < 0.05.
- **"The classic forecast earned more"** if HAR's is higher and p < 0.05.
- **"No difference shown"** otherwise.

**Secondary results, reported and never quoted as the answer:**

- every portfolio's yearly return, volatility, Sharpe, worst fall, average
  position, and costs per year;
- each sized portfolio against holding (same bootstrap);
- **how close each stock came to its 25% target:** the average distance between
  a stock's actual volatility over each 22-day stretch and 25% a year;
- whether the ranking of models by Study 6's forecast loss matches their
  ranking by Sharpe here (Spearman rank correlation across the eight models);
- the two halves, 2016–2020 and 2021–2025.

## Output

`backend/scripts/sizing_study.py` writes `planning/research/sizing.json`;
`--check` re-runs it and fails if any Sharpe ratio moved by more than 0.03 or
the verdict changed. A write-up follows in
`planning/research/sizing-write-up.md`. No product code changes.

## Limits, said now

- **One sizing rule.** A different target, reset frequency or a rule that
  allows borrowing could rank the models differently.
- **Cash earns nothing.** In India, cash in a liquid fund earned about 4–7% a
  year over this period. Counting that would raise every sized portfolio
  against holding, but not change Linear-X against HAR much, since both hold
  similar amounts of cash.
- **Free rebalancing between stocks,** as said above.
- **43 large stocks, one decade, Yahoo daily prices,** as in Study 6.
- Not advice. This describes the past. It is not a recommendation to size any
  position this way, and Finertia is not registered with SEBI.
