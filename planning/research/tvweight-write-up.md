# Does the shortcut still cost money when big companies weigh more?

_Plan: [tvweight-plan.md](tvweight-plan.md), committed before any traded value
was opened. Results: [tvweight.json](tvweight.json). Also Section 5.6 of the
[working paper](paper/main.pdf). Not advice; this describes the past, and
Finertia is not registered with SEBI._

## The question

Every result so far gave each company the same weight. Index funds give bigger
companies more weight, and the closest earlier study found that doing so can
reverse the bias in small caps. NSE publishes no free history of company sizes,
but its daily files record how many rupees were traded in each stock, which
rises with size. Here each company is weighted by its average daily traded value
over the three months before.

## What happened

May 2016 to December 2025, points a year:

| Index | Equal weight | Weighted by traded value (95% range) | Reading |
|---|---|---|---|
| Nifty 50 | 7.1 | **4.9** [2.3, 8.1] | still there |
| Midcap 150 | 7.1 | **0.4** [−4.6, 5.5] | not shown |
| Smallcap 250 | 12.9 | **−0.1** [−5.8, 5.3] | not shown |
| Nifty 500 | 10.6 | **3.7** [2.1, 5.3] | still there |

Over the paper's longer window (February 2015 – December 2025) the Nifty 500
figure is **3.5 points** [2.1, 5.0], against 10.8 with equal weights.

- **For large-company lists the bias is smaller but still real.**
- **For mid and small caps it disappears** once bigger, busier stocks weigh
  more. Dropping the companies that later left still flatters the result, but
  holding today's members early now hurts: today's small-cap list includes
  companies that were bigger before they were demoted, and they fell. This is a
  likely reason; it was not tested directly.
- Built the closest study's way, the weighted Smallcap 250 figure is 2.9 points
  [−1.6, 7.7], not distinguishable from zero, against that study's −2.01.

## What it means

The equal-weight numbers are the right size for a researcher who treats every
stock alike, the usual design for stock-selection signals. For a size-weighted
portfolio the problem is smaller, and in mid and small caps it may vanish.

## What this does not show

- Traded value is not company size. Heavily traded stocks are also often recent
  winners, so these weights lean towards popular stocks as well as big ones.
- One decade, a strong one for mid and small caps.
- One code error was found after the first run and fixed to follow the plan
  (weights started two months late in the longer Nifty 500 window); the figure
  moved from 3.4 to 3.5 and no reading changed. The plan records it.

## Re-run

```bash
cd backend && .venv/bin/python scripts/nse_prices.py --traded-value   # once, about 40 minutes
cd backend && .venv/bin/python scripts/tvweight_study.py --check
```
