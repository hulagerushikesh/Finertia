# Study 5 plan: do Finertia's luck checks catch luck?

_Written 22 Dec 2026, before any result was computed. Committed on its own so
the order can be checked in git history. Nothing below changes after the first
run; anything added later is marked as added after the results._

_Seen before writing: one timing run of the product's validation on a single
random-walk series (to size the job: about 0.4 seconds per strategy). No
figure from that run is used below._

## The question

Finertia's Validation tab runs a set of checks on a tuned strategy. Five are
graded here: the unseen years, the Deflated Sharpe, the probability of backtest overfitting (PBO), the
whole-grid test against holding, and the timing test. The Nifty study used
them as a funnel and trusted what came out.

Nobody has measured how often those checks pass **when there is nothing to
find**, or how often they catch a real edge **when there is one**. On real
prices the truth is unknown, so the checks cannot be graded there. This study
grades them on made-up stocks where the truth is set by construction:

1. **False passes.** On stocks with no edge, how often does each check say
   there is one?
2. **Detection.** On stocks with an edge of known size planted in them, how
   often does each check find it?

Every check is the product's own code, called unchanged.

## Made-up stocks, fixed now

- **Raw material.** The daily returns of the 43 stocks of the 2011 Nifty 50
  that have Yahoo history (`START_2011`, as in Studies 2 and 4), adjusted
  closes, 1 Jan 2011 to 1 Jan 2026.
- **One made-up stock** = 3,750 trading days (about 15 years), built by picking
  one of the 43 at random and drawing its daily returns at random, with
  replacement. That keeps real fat tails and each stock's real drift, and
  destroys any pattern in the order of days, so no timing rule can have an
  edge on it. (It also destroys calm and stormy spells, which real prices have;
  see Limits.)
- **Four worlds, 500 made-up stocks each**, seed 2026:

  | World | What it is | The truth |
  |---|---|---|
  | A0 | random order, each draw's average removed (no drift) | no edge anywhere; every strategy's true Sharpe is zero or below |
  | A1 | random order, real drift kept | no timing edge; a long-only rule earns only what holding earns, less costs |
  | B1 | A1 plus a planted trend worth Sharpe 0.5 | trend rules have a real edge |
  | B2 | A1 plus a planted trend worth Sharpe 1.0 | trend rules have a strong edge |

- **The planted trend.** Each day, the stock gets an extra push of size *a* in
  the direction of its own last 60 days: return = random draw + *a* × sign(sum
  of the previous 60 days' returns). The push is zero for the first 60 days.
  *a* = (target Sharpe ÷ √252) × the standard deviation of that stock's draws,
  so a trader who knew the rule exactly and could go long and short would earn
  the target Sharpe from the push. Long-only rules can capture at most part of
  it. Bollinger, which bets on reversals, should do badly in B1 and B2; that
  is a prediction, not a check.

## What runs on each made-up stock, fixed now

- **Strategies:** momentum, MACD and Bollinger, each with the product's own
  small grid (16, 4 and 12 settings).
- **Sides:** long-only (the workspace default for Indian stocks since #261) is
  the main run. Long-and-short is run beside it and reported, not graded.
- **Cost:** 0.1% a side, the product default. Split 70/30 with the product's
  purge gap.
- **The product's `walk_forward`**, unchanged, gives the pick, its unseen-years
  result, the Deflated Sharpe, PBO and the whole-grid test.
- **Timing test, two ways** (500 run shuffles, seed 42, the product's
  `permutation_test` unchanged):
  - **T1, as the product runs it:** the strategy's default settings, whole
    period;
  - **T2, on the pick:** the walk-forward's pick, unseen years only.

## Pass rules, fixed now

| Check | Passes when |
|---|---|
| Unseen years | the pick's Sharpe on the unseen years beats holding the stock there |
| Deflated Sharpe | above 0.95 (grid size as the number of tries) |
| PBO | below 0.5 |
| Whole grid | the product's verdict is "grid beats benchmark" |
| Timing T1 / T2 | p below 0.05 |
| Survives | the Nifty study's rule: the pick beats holding on the tuning years and on the unseen years, T2 passes, Deflated Sharpe passes, PBO passes |

## How the answers will be read, fixed now

Each rate is reported with a 95% Wilson interval, per strategy and pooled.

- **A p-value check (T1, T2, whole grid) is "too lenient"** if, in world A0 or
  A1, the lower end of its false-pass interval is above 5%. Otherwise it is
  "within its stated level".
- **Deflated Sharpe** is graded the same way in A0 only, at 5%. In A1 a
  long-only rule's true Sharpe can be above zero just from owning a rising
  stock, so a pass there is not a false pass; it is reported as what the check
  measures.
- **PBO is "not a pass/fail test on its own"** if at least 30% of A0 stocks
  pass it.
- **Unseen years** has no stated level; with no edge it should pass about as
  often as a coin flip or less, and the rate is reported.
- **Survives is "letting noise through"** if, in A0 or A1, the lower end of
  its interval is above 1%.
- **Detection** in B1 and B2 is reported for momentum and MACD, the trend
  rules. No bar is set: the point is to measure it.

## Output

`backend/scripts/overfit_study.py` writes `planning/research/overfit.json`,
and `--check` re-runs it and fails if any rate moved. The made-up stocks are
rebuilt from the seed, so the only thing that can move is Yahoo's revisions to
the raw material. A write-up follows in `planning/research/overfit-write-up.md`.
No product code changes in this study.

## Limits, said now

- Random reordering removes calm and stormy spells. Real prices have them, and
  they can make luck look like skill more often, so false-pass rates here may
  be lower than on real prices.
- One planted edge (a 60-day trend). An edge of another shape could be easier
  or harder to catch.
- The small built-in grids only. The Nifty study's 834-setting search is not
  repeated here.
- The rolling walk-forward on the Validation tab is not graded.
- Not advice. Made-up stocks say how the checks behave, not what to trade.
