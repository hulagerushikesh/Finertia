# Study 4: does buying last year's winners work on India's largest companies?

_22 Dec 2026. Rules fixed beforehand in [xsmom-plan.md](xsmom-plan.md),
committed before the first run. Every figure below comes from
`backend/scripts/xsmom_study.py`, which writes [xsmom.json](xsmom.json); run
it with `--check` to confirm the figures still match._

## The short answer

**No, not well enough to tell apart from luck.** Each month the study bought
the third of the 2011 Nifty 50 that had risen most over the past year (skipping
the latest month). From February 2012 to December 2025, after India's trading
costs, that portfolio beat an equal-weight portfolio of all the stocks by
**1.7% a year**. The 95% range runs from **−4.5% to +7.7%** a year, and the
t-statistic is **0.57**, far short of the 2 the plan required. By the plan's
rule, **it did not work.**

## What was tested

- **Universe:** the 43 stocks of the 1 January 2011 Nifty 50 that Yahoo still
  has, including the ones that later collapsed (Reliance Communications,
  Reliance Power, Suzlon). The other 7 are missing: five were mergers, and two
  collapsed (Jaiprakash Associates and Reliance Capital). Leaving those two out
  flatters every portfolio here.
- **Signal:** each stock's return from 12 months back to 1 month back.
- **Portfolios, rebalanced at every month end:** the top third (Winners), the
  bottom third (Losers), and all the stocks (the benchmark), each in equal
  weight.
- **Costs:** India's charges plus 2 bps of slippage, 0.13% each time a stock is
  bought or sold, paid by every portfolio, the benchmark included.

## Results, February 2012 to December 2025

| After costs | Winners | Benchmark (all stocks) | Losers |
|---|---|---|---|
| Yearly return | **18.2%** | **16.0%** | 11.0% |
| ₹1 became | ₹10.2 | ₹7.9 | ₹4.3 |
| Sharpe | 0.94 | 0.83 | 0.49 |
| Worst fall | −27% | −47% | −71% |

| Winners minus benchmark | Yearly | 95% range | t-statistic |
|---|---|---|---|
| Whole period | +1.7% | −4.5% to +7.7% | 0.57 |
| 2012–2018 | +0.6% | −7.9% to +8.0% | 0.16 |
| 2019–2025 | +2.9% | −7.4% to +12.8% | 0.59 |
| 9-month lookback (robustness) | +0.05% | −4.0% to +4.5% | 0.02 |
| 6-month lookback (robustness) | −0.3% | −4.8% to +4.7% | −0.11 |

## How to read it

1. **The gap is too small and too noisy to count.** The Winners did end up
   ahead, and the gap was positive in both halves. But the range of plausible
   values is wide on both sides of zero, and the 6- and 9-month lookbacks show
   almost nothing. If the effect were strong, nearby versions would show it
   too.
2. **Avoiding the Losers mattered more than picking the Winners.** The Losers
   fell 71% at their worst and made 11% a year, against 16% for the benchmark.
   Winners minus Losers was +4.1% a year, but with a t-statistic of 0.60, so it
   was not significant either. It is also a portfolio an Indian retail investor
   cannot hold, because the Losers would have to be shorted.
3. **The worst fall was the clearest difference.** At −27% against −47% for the
   benchmark, both bottoming in March 2020, Winners fell much less in the
   2020 crash. That is one event. It is
   a reason to look further, not a finding.
4. **Equal weight did well on its own.** The benchmark made 16.0% a year. The
   Nifty 50 index made 12.3% a year on price over the same months (about 13.5%
   with dividends). Part of the gap comes from equal weighting and part from the
   two missing collapses.

## What this study cannot show

- **A fixed group.** It covers the 2011 members only. Companies that joined
  the Nifty later are not in it, so it is not the index month by month.
- **About 14 stocks per portfolio.** Academic momentum studies rank hundreds of
  stocks. With 43 stocks, one stock can move a whole month. Reliance
  Infrastructure, Tata Steel and Suzlon gave the Winners the most.
- **One period, one data source.** Prices are Yahoo's adjusted closes, trades
  fill at the month-end close, and there is no tax.
- **It describes the past.** It says nothing about what any stock or portfolio
  will do, and it is not advice. Finertia is not registered with SEBI.

## What a next study would need

A larger universe with month-by-month index membership (the Nifty 200 or 500,
built from NSE's own change notices), so each portfolio holds 40 or more stocks
and later joiners are included. On 43 fixed stocks, an effect of a few percent
a year cannot be told apart from noise. That is why this study answers "not
shown" rather than "momentum does not exist".
