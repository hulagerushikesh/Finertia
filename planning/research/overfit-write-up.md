# Study 5: do Finertia's luck checks catch luck?

_22 Dec 2026. Rules fixed beforehand in [overfit-plan.md](overfit-plan.md),
committed before the first run. Every figure below comes from
`backend/scripts/overfit_study.py`, which writes [overfit.json](overfit.json);
run it with `--check` to confirm the figures still match. No product code
changed: every check is the product's own, called unchanged._

## The short answer

**The checks rarely pass luck, but they also miss most real edges.**

On 3,000 made-up stocks with no timing edge (long-only, all three strategies),
the full set of checks let through **2**. Every p-value check stayed within its
stated 5% level. So a strategy that survives Finertia's checks is very unlikely
to be pure luck of the kind tested here.

The price of that strictness is detection. On made-up stocks with a planted
trend worth a Sharpe of **1.0**, a strong edge, the momentum strategy survived
the checks on only **7.4%** of them. A strategy that fails Finertia's checks
has not been shown to have no edge; the checks often cannot tell.

PBO, by the plan's rule, is **not a pass/fail test on its own**: it passed on
**49%** of stocks with nothing to find.

## What was tested

- **Made-up stocks.** Each is 3,750 trading days (about 15 years) of daily
  returns drawn at random, with replacement, from one of the 43 stocks of the
  2011 Nifty 50, Yahoo adjusted closes 2011–2025. Drawing in random order keeps
  real fat tails and drift and removes any pattern in the order of days.
- **Four worlds, 500 stocks each:**
  - **A0:** no drift, no edge anywhere;
  - **A1:** real drift, no timing edge;
  - **B1:** A1 plus a planted 60-day trend worth Sharpe 0.5;
  - **B2:** the same trend worth Sharpe 1.0.
- **On each stock:** momentum, MACD and Bollinger with the product's built-in
  grids (16, 4 and 12 settings), 0.1% cost, the product's 70/30 walk-forward
  with its purge gap, and the timing test with 500 shuffles. Long-only is
  graded; long-and-short is reported beside it.
- **The checks:** the unseen years (the pick beats holding there), Deflated
  Sharpe above 0.95, PBO below 0.5, the whole-grid test against holding, the
  timing test on default settings over the whole period as the product runs it
  (T1) and on the pick over the unseen years (T2). "Survives" is the Nifty
  study's rule: the pick beats holding on both halves, and T2, the Deflated
  Sharpe and PBO all pass.

## False passes: stocks with nothing to find

Long-only, three strategies pooled, 1,500 stocks per world. 95% Wilson ranges
in brackets.

| Check | A0: no drift | A1: real drift | Plan's reading |
|---|---|---|---|
| Unseen years | 45% | 31% | no stated level; at or below a coin flip |
| Deflated Sharpe | **0.7%** [0.4–1.3%] | 11% | within 5% in A0 (A1 not graded) |
| PBO | **49%** | 51% | not a pass/fail test on its own |
| Whole grid | **0%** [0–0.3%] | 0.6% [0.3–1.1%] | within its level |
| Timing T1 (product) | **2.6%** [1.9–3.5%] | 2.7% [2.0–3.7%] | within its level |
| Timing T2 (on the pick) | **3.1%** [2.4–4.1%] | 2.8% [2.1–3.8%] | within its level |
| **Survives** | **0 of 1,500** [0–0.3%] | **2 of 1,500** [0.04–0.5%] | not letting noise through |

Long-and-short gave the same picture: Survives 0 of 1,500 in both A0 and A1,
and every timing and grid rate between 0% and 4.4%.

## Detection: stocks with a real edge

Long-only, the two trend rules, 500 stocks each.

| Check | B1 momentum | B1 MACD | B2 momentum | B2 MACD |
|---|---|---|---|---|
| Unseen years | 45% | 30% | 66% | 30% |
| Deflated Sharpe | 37% | 31% | 68% | 43% |
| PBO | 63% | 52% | 81% | 50% |
| Whole grid | 2.4% | 1.8% | 9.2% | 1.4% |
| Timing T1 (product) | 9.8% | 2.4% | 38% | 3.0% |
| Timing T2 (on the pick) | 4.0% | 3.2% | 11% | 3.0% |
| **Survives** | **0.6%** | **0%** | **7.4%** | **0.2%** |

With long-and-short, B2 momentum survived on 7.8% and T1 found the edge on 52%.

## How to read it

1. **The funnel is strict, and that held up.** Across 3,000 no-edge stocks it
   let through 2. If real prices behaved like these made-up ones, the four
   Nifty survivors out of 129 would be far more than luck alone produces. That
   last step needs care, because real prices have calm and stormy spells that
   this study removed (see below).
2. **Most of that strictness comes from the timing test on the unseen years.**
   T2 found the strong momentum edge on only 11% of stocks, and the whole-grid
   test on 9%. About 4½ unseen years is too short for a shuffle test to tell a
   Sharpe-1.0 rule from noise most of the time. T1, which runs on all 15 years,
   found it on 38%. That is the same trade-off as before: more data gives more
   power, but T1 tests the default settings, not the tuned pick.
3. **MACD barely caught a trend it should suit.** Its four-setting grid and
   faster signals mostly missed a 60-day push. A planted edge only counts as
   "there" for a rule shaped to see it, so detection here measures the rule and
   the checks together.
4. **PBO measures whether the ranking holds, not whether there is an edge.** It
   passed on about half the no-edge stocks. In B2, Bollinger, which bets
   against trends and lost to holding there, still passed PBO on 55% long-only
   and 81% long-and-short: its settings were consistently bad in the same order.
   PBO is useful alongside the other checks, not as a verdict.
5. **The Deflated Sharpe tests against zero, not against holding.** In A1 it
   passed 11% of long-only runs (MACD 22%), because owning a rising stock earns
   a positive Sharpe with no timing skill. That is what it measures; in A0,
   with no drift, it passed 0.7%.

## What this means for Finertia

- A strategy that **passes** the checks on a single stock has cleared a high
  bar. That supports the Nifty study's funnel.
- A strategy that **fails** has often not been shown to be worthless. On one
  stock with a 70/30 split, the checks have little power, and the Validation
  tab cannot yet say so. A next product step could show how often the checks
  catch an edge of a given size, so "failed" is not read as "proven useless".
  Nothing in the product was changed by this study.

## What this study cannot show

- **No calm and stormy spells.** Drawing days in random order removes them.
  Real prices have them, and they can make luck look like skill more often, so
  false-pass rates on real prices may be higher than here.
- **One shape of edge.** Only a 60-day trend was planted. An edge of another
  shape could be easier or harder to catch.
- **Small grids only.** The Nifty study's 834-setting search was not repeated.
- **The rolling walk-forward** on the Validation tab was not graded.
- **Made-up stocks.** This says how the checks behave, not what to trade. It is
  not advice, and Finertia is not registered with SEBI.

## What a next study would need

The same grading on made-up stocks that keep calm and stormy spells (a block
bootstrap or a fitted volatility model), to see whether false passes rise when
volatility clusters. That is the main gap between these figures and real
prices.
