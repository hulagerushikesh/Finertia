# Study 7: does a better volatility forecast earn more?

_22 Dec 2026. Rules fixed beforehand in [sizing-plan.md](sizing-plan.md),
committed before the first run. Every figure below comes from
`backend/scripts/sizing_study.py`, which writes [sizing.json](sizing.json);
run it with `--check` to confirm the figures still match. No product code
changed._

## The short answer

**No difference shown.** Each stock's position was sized from a forecast of its
next-week volatility. Sizing from Linear-X, Study 6's most accurate forecast,
gave a Sharpe ratio of **1.03**. Sizing from HAR, the best classic forecast,
gave **1.06**. The difference is **−0.02**, with a 95% range of **−0.09 to
+0.05** (p = 0.46).

The more accurate forecast did one thing better: it kept each stock **closer to
its 25% volatility target**. But it also moved more, so it **traded more and
paid more in costs**, and no return advantage was left to show. Even **perfect foresight**
of next week's volatility raised the Sharpe ratio only from 0.98 to 1.13
against holding, and that was not significant either.

## What was tested

- **Forecasts:** Study 6's next-week forecasts, from the same code and
  settings, for 2016–2025, each made with past data only.
- **Sizing:** each stock aims for 25% volatility a year. The position is the
  target divided by the forecast volatility, never more than the full amount
  (no borrowing, no shorting). The rest sits in cash earning nothing.
- **Trading:** positions are reset every 5 trading days, traded at the close
  the day after the forecast, after India's costs (0.1312% of the money
  traded).
- **Portfolio:** the 43 stocks' sized positions held equally.

## Results, 2016–2025, after costs

| Sized by | Yearly return | Volatility | Sharpe | Worst fall | Average position | Costs a year | Distance from target |
|---|---|---|---|---|---|---|---|
| Recent average | 13.1% | 12.5% | 1.05 | −33% | 79% | 0.27% | 6.0 pts |
| EWMA | 13.0% | 12.4% | 1.05 | −32% | 79% | 0.24% | 6.0 pts |
| GARCH(1,1) | 12.6% | 12.2% | 1.04 | −33% | 76% | 0.34% | 6.2 pts |
| GJR-GARCH | 12.7% | 12.1% | 1.04 | −33% | 76% | 0.33% | 6.1 pts |
| **HAR** | **12.9%** | 12.2% | **1.06** | −31% | 76% | 0.33% | 6.2 pts |
| HAR-X | 12.9% | 12.1% | 1.06 | −31% | 77% | 0.31% | 6.1 pts |
| **Linear-X** | **12.6%** | 12.2% | **1.03** | −31% | 79% | 0.41% | **5.7 pts** |
| Gradient boosting | 12.7% | 12.5% | 1.02 | −31% | 80% | 0.43% | 5.7 pts |
| Holding (no sizing) | **17.9%** | 18.6% | 0.98 | **−52%** | 100% | 0.01% | 11.3 pts |
| Perfect foresight | 13.3% | 11.6% | 1.13 | −25% | 81% | 0.77% | 4.8 pts |

"Distance from target" is the average gap, in percentage points, between each
stock's actual volatility over each 22-day stretch and 25% a year.

## Secondary results

- **Against holding,** every sized portfolio had a higher Sharpe ratio, by 0.04
  to 0.08, and none was significant (p from 0.25 to 0.70). Perfect foresight
  was +0.15, also not significant (p = 0.32).
- **Forecast accuracy and Sharpe did not line up.** Ranking the eight models by
  Study 6's forecast loss and by Sharpe here gives a rank correlation of
  **−0.24**: if anything, the more accurate forecasts earned slightly less.
- **The halves agree.** Linear-X against HAR was −0.04 in 2016–2020 (p = 0.44)
  and −0.02 in 2021–2025 (p = 0.49). In 2021–2025, plain holding had the
  highest Sharpe of all (1.56).

## How to read it

1. **Accuracy showed up in risk control, not returns.** Linear-X and gradient
   boosting kept stocks closest to the target, 5.7 points away against 6.2 for
   HAR. That is what a better volatility forecast should do, and it did.
2. **A better forecast moves more, and moving costs money.** The machine-
   learning forecasts reacted faster, so their positions changed more: costs of
   0.41–0.43% a year against 0.33% for HAR. The extra 0.08% a year accounts
   for about a third of Linear-X's 0.02 Sharpe gap; the rest is within the
   noise. Accuracy measured in a forecast contest is not the same as value
   after trading.
3. **There was little to win in the first place.** Even knowing next week's
   volatility exactly added only 0.15 of Sharpe over holding, with a range
   that includes zero. Among large Indian stocks, the difference between good
   and very good volatility forecasts is too small to show up in returns over
   ten years.
4. **Sizing cut risk and returns together.** Every sized portfolio held about
   76–81% in stocks on average, so it made around 13% a year against 17.9% for
   holding. In exchange, its worst fall was about −31% against −52%. Because
   cash earned nothing here, this understates the sized portfolios. A liquid
   fund would have added a few percent a year on the 20% held in cash.

## What this study cannot show

- **One sizing rule.** A 25% target, weekly resets, no borrowing. A rule with a
  band (trade only when the position is far off), or one allowed to borrow,
  could rank the forecasts differently. A band would directly attack the cost
  problem found here.
- **Cash earns nothing,** as said above.
- **Free rebalancing between stocks,** the same for every model.
- **43 large stocks, one decade, Yahoo daily prices.**
- **Not advice.** This describes the past. It is not a recommendation to size
  any position this way, and Finertia is not registered with SEBI.

## What Studies 6 and 7 say together

Machine learning, or more exactly pooling stocks and adding market information,
gave measurably better volatility forecasts. Used to size positions in the
simplest way, those better forecasts did not earn more. They held risk closer
to target but traded more, and the whole prize was small. A forecast has to be judged by the decision it feeds, after costs, not
only by its error.
