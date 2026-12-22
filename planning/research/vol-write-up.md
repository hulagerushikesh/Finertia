# Study 6: can machine learning forecast Indian stock volatility better than the classic models?

_22 Dec 2026. Rules fixed beforehand in [vol-plan.md](vol-plan.md), committed
before the first run. Every figure below comes from
`backend/scripts/vol_study.py`, which writes [vol.json](vol.json); run it with
`--check` to confirm the figures still match. No product code changed._

## The short answer

**By the plan's rule, machine learning won, but a plain linear model with the
same inputs did at least as well.**

Forecasting each stock's volatility over the next week, from 2016 to 2025,
gradient boosting's average loss was **11% lower** than HAR-X, the strongest
classic model given the same market information. The difference has a
Diebold-Mariano t-statistic of **−2.72 (p = 0.007)**, which passes the plan's
5% bar.

The more useful finding came from the comparison the plan added on purpose.
**Linear-X**, ordinary least squares on the same inputs, had a loss **16%
lower** than HAR-X, lower than gradient boosting's. The model confidence set
kept Linear-X, gradient boosting and the neural network, and could not separate
them. So the gain comes mainly from **what the models are given and how they
are fitted**: all stocks pooled, in logs, with India VIX and the index. It does
not come from the non-linear model itself.

## What was tested

- **43 stocks** of the 2011 Nifty 50, plus the Nifty index and India VIX, Yahoo
  daily prices 2011–2025.
- **Daily variance** from the open, high, low and close (the overnight move plus
  the Garman-Klass range). 0.6% of stock-days fell back to the close-to-close
  return because the range was missing or flat.
- **Target:** the average daily variance over the next 1, 5 or 22 trading days.
  Next week (5 days) is the primary horizon.
- **Nine models.** Six are classic, fitted one stock at a time: the recent
  average, EWMA, GARCH, GJR-GARCH, HAR and HAR-X. Three are pooled across all
  stocks: Linear-X, gradient boosting and a neural network. Every setting was
  fixed in the plan, and none was tuned on a scored year.
- **Unseen years 2016–2025.** Every model was refitted before each year on
  everything before it. About 106,000 stock-days were scored at each horizon.
- **Loss:** QLIKE, which ranks models correctly even when the variance itself is
  only estimated. Squared error is reported beside it.

## The primary test: next week, QLIKE

| Model | Average loss | Against HAR-X | DM t vs HAR-X |
|---|---|---|---|
| Recent average | 0.285 | +11% | 2.22 |
| EWMA | 0.257 | +0.4% | 0.09 |
| GARCH(1,1) | 0.269 | +5% | 1.38 |
| GJR-GARCH | 0.267 | +4% | 1.11 |
| HAR | 0.253 | −1% | −0.31 |
| **HAR-X (benchmark)** | **0.256** | — | — |
| Linear-X | **0.215** | **−16%** | −3.45 |
| **Gradient boosting (challenger)** | **0.228** | **−11%** | **−2.72** |
| Neural network | 0.229 | −11% | −2.06 |

A negative t means the model's loss was lower than HAR-X's. The model
confidence set at 10% kept **Linear-X, gradient boosting and the neural
network** (the network's figures turned out to be unstable; see below). HAR-X
was the last model removed (p = 0.056), and every GARCH model
was removed early.

## Secondary results

These are reported as the plan required. None of them is the answer.

| Next week, gradient boosting vs HAR-X | Losses | DM t | p |
|---|---|---|---|
| 2016–2020 | 0.251 vs 0.284 | −1.69 | 0.09 |
| 2021–2025 | 0.205 vs 0.228 | −3.59 | 0.0003 |
| March–May 2020 | 0.890 vs 1.581 | −2.53 | 0.01 |
| Squared error, whole period | about equal | 0.07 | 0.94 |
| Stocks where it won | 27 of 43 | | |

| Other horizons | Best model | Gradient boosting vs HAR-X |
|---|---|---|
| Next month (22 days) | Linear-X, 12% below HAR-X (p = 0.04) | 5% lower, not significant (p = 0.30) |
| Next day (1 day) | HAR, 0.424 | worse than HAR (0.676) |

At one day, HAR-X broke. Its regression is fitted in raw variance, one stock
at a time. On some days for thinly traded, price-limited stocks it forecast
at or below zero, and the plan's rule raised those forecasts to a floor near zero. In
2020 alone, 30 of about 10,800 stock-day forecasts hit the floor, which made
its average loss explode. The neural network had milder blow-ups of the same
kind. The one-day comparisons against HAR-X therefore mean nothing. Against
plain HAR, no machine-learning model was better at one day.

## Added after the results: the neural network's figures are not stable

The plan's re-run check downloads fresh prices. Yahoo's adjusted prices came
back different by **under one part in a million**, and that alone moved the
neural network past the check's tolerance. Its next-week t against HAR-X went
from **−2.06 to −1.74**, which is no longer significant at 5%, and its
one-day loss went from 5.6 to 4.3. Gradient boosting, every other model and
the verdict stayed within tolerance. The network's figures above are from the
saved run and should be read as unstable. The check now skips the network and
says so in the script. A model whose result moves this much on rounding-level
changes is not one to rely on.

## How to read it

1. **The rule was met, and the right lesson is narrower.** Gradient boosting
   beat the benchmark the plan named, at the horizon the plan named, by the test
   the plan named. A linear model on the same inputs did as well or better.
   Read honestly, "machine learning helps" means pooling across stocks, fitting
   in logs and adding market information help. Trees and networks added nothing
   measurable on top.
2. **The gain is in calm periods and relative errors, not the big spikes.**
   QLIKE punishes forecasts that are too low relative to what happened. On
   squared error, which is dominated by the largest stormy weeks, gradient
   boosting and HAR-X were level (t = 0.07).
3. **It was stronger in the second half.** In 2016–2020 the gap was not
   significant on its own (p = 0.09). It became clear in 2021–2025, and it held
   in the 2020 crash.
4. **Among the classic models, HAR led and GARCH trailed.** Adding VIX and the
   index to HAR, one stock at a time in raw variance, did not help (HAR-X 0.256
   against HAR 0.253). The same information did help once it went into the
   pooled log models. How a model is fitted mattered as much as what it is
   given.
5. **At one day, nothing beat HAR.** The machine-learning gain appears at a
   week and, for Linear-X, at a month.

## What this study cannot show

- **Daily prices only.** True realised volatility uses minute prices, which
  are not free for Indian stocks. A cleaner target could change the ranking.
- **Fixed settings.** Gradient boosting and the network were not tuned. Tuned
  fairly, with another held-out period, they might pull ahead of Linear-X, or
  might not.
- **43 large stocks, one decade, one data source.**
- **Accuracy only.** Whether a better forecast earns more, for example in
  volatility-targeted holding, was not tested.
- **Not advice.** A volatility forecast says how much a price may move, not
  which way. Finertia is not registered with SEBI.

## What a next study would need

Two follow-ups, each with its own plan written first:

- **Does a better forecast earn more?** Volatility-targeted holding of the same
  stocks, sized by each model's forecast, scored after costs.
- **Is the non-linear model worth it once tuned?** Tune gradient boosting on
  2016–2020 only, then score it on 2021–2025 against Linear-X.
