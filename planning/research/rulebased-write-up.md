# Write-up: a plain size rule gives the same bias

_24 Dec 2026. Plan: [rulebased-plan.md](rulebased-plan.md), committed before
the first run. Results: [rulebased.json](rulebased.json). Script:
`backend/scripts/rulebased_study.py`; its `--check` rebuilds everything from
NSE's cached files._

## The question

Testing on today's Nifty 500 list adds about 11 points a year. Is that caused
by NSE's own choices (its committee, free-float rules and buffers), or by any
index that keeps the biggest companies?

## What was done

The real membership was ignored. Every May and November, all 2,688 companies in
NSE's daily files were ranked by how many rupees they traded a day over the
previous six months, and the top 500 were kept. "Today's list" is the same rule
applied to July–December 2025. The paper's portfolios, split and bootstrap were
then run on this rule-based index, and on the real Nifty 500 over the same
months (May 2015 – December 2025).

## Results

| | Point in time | Today's list | Gap (points a year) | Survivorship | Look-ahead | Joins per review |
|---|---|---|---|---|---|---|
| Rule: top 500 by traded value | 14.6% | 26.3% | **11.7** [9.6, 14.0] | 6.6 | 5.1 | 74 |
| Rule with a 600 buffer | 14.7% | 25.9% | 11.2 [9.1, 13.7] | 6.5 | 4.7 | 36 |
| Real Nifty 500, same months | 14.3% | 24.7% | **10.4** [8.2, 13.0] | 6.2 | 4.1 | 31 |

- **Primary reading, as fixed in the plan: "the rule reproduces it".** The
  rule-based gap is above zero. The real gap minus the rule's is −1.3 points
  [−3.2, 0.4], an interval that includes zero.
- **The two lists share 80% of their members** in an average month.
- **The rule changes members faster:** 74 joins a review, against 31 for the
  real index. A buffer that keeps members while they rank in the top 600
  brings this down to 36 and barely moves the gap.
- **Price errors do not drive it.** Removing every daily move below −50% or
  above +100%, in case a split was missed, gives 11.6.
- **Size:** on the common window (May 2016 – December 2025), the rule's top 50
  shows 15.6 points [10.2, 21.5]. That is about twice the real Nifty 50's 7.1.
  Its ranks 251–500 show 11.4 [8.6, 14.3], against 12.9 for the real Smallcap
  250. Ranked by traded value, the top 50 keeps changing towards stocks that
  have recently been popular. The Nifty 50 does not.

## What it means

The bias does not need NSE's committee. It follows from choosing the biggest
companies at the end of the window. Anyone with daily prices and traded value
can estimate it, in a market where no one has rebuilt the real index history.
That makes the paper's result a method, not only a measurement of one index.

## What it does not show

- **Traded value is not market value.** The rule tilts towards stocks that are
  heavily traded, which are often recent winners. Its top 50 shows this
  clearly. A market-value rule needs share counts, which NSE does not publish
  free.
- **The agreement could hide offsetting differences.** The rule changes
  members more often, which could raise its gap. It may also miss some
  committee choices, which could lower it. The buffer run suggests turnover
  alone moves the gap by about half a point.
- **One market, one window.** The claim that the rule works in other markets
  is an implication. It is not tested here.

## Changed after the results

Nothing. Two details were settled while writing the code, before the first
run, and are recorded at the end of the plan.
