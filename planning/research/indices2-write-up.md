# Write-up: Nifty Next 50 and Nifty 100

_24 Dec 2026. Plan: [indices2-plan.md](indices2-plan.md), committed with the
membership files and the archive check before any return was computed. Results:
the `more_indices` section of [indices.json](indices.json). Script:
`backend/scripts/indices_study.py`; its `--check` covers the new rows._

## Data checks (before any return)

- Three newer archived Nifty 100 lists (27 Aug, 13 Sep and 30 Sep 2026) match
  the reconstruction exactly. The upstream project's own check matched 10 of 10.
- On every trading day from 2015 to 23 Dec 2026, the Nifty 100 history equals
  the Nifty 50 and Next 50 histories together, with one exception. It also holds
  Tata Motors' DVR shares, a separate share class, from Sep 2017 to Aug 2024.

## Results, May 2016 – December 2025

| Index | Point in time | Today's list | Gap (points a year) | Survivorship | Look-ahead | Reading |
|---|---|---|---|---|---|---|
| Nifty 50 (earlier) | 15.2% | 22.4% | 7.1 [4.5, 10.2] | 3.4 | 3.8 | |
| **Nifty Next 50** | 14.6% | 28.5% | **14.0** [7.9, 21.0] | 7.1 | 6.9 | shown |
| **Nifty 100** | 14.9% | 25.4% | **10.5** [7.3, 14.2] | 5.1 | 5.4 | shown |
| Midcap 150 (earlier) | 17.8% | 25.0% | 7.1 [3.7, 11.0] | 4.8 | 2.3 | |

- **The Next 50 has the largest gap of any list measured.** It is 6.8 points
  [0.3, 13.9] more than the Nifty 50 on the same months. Over the full window
  (2015–2025) it is 12.2.
- **The Nifty 100 lies between,** 3.4 points [0.3, 6.9] above the Nifty 50.
  Over the full window it is 10.0.
- **Both gaps survive the four-factor model:** alpha 11.4 points (t 5.0) for the
  Next 50 and 8.2 (t 6.1) for the Nifty 100.
- **Prices cover essentially every leaver's member-months:** 100.0% for the Next
  50 and 99.9% for the Nifty 100.
- **The expectation held:** the Next 50 is above the Nifty 50, and the Nifty 100
  is between them.

## What it means

The bias is not a simple slope with company size. It is largest just below the
top, where companies pass on their way into and out of the largest 50, and
among small caps. A backtest on today's Next 50 is the worst case measured.

## What it does not show

- **The reason is not tested.** "Companies pass through it" is a likely
  explanation, not a measured one.
- **The Next 50's interval is wide** (7.9 to 21.0), because the list holds only
  50 stocks.

## Also changed

- Finertia's Scan note for today's Next 50 now gives this measured figure
  ("about 14 points a year"). It used to say the list had not been measured.
- The paper's plain-language page adds the Next 50 figure.

## Changed after the results

One sentence in the paper was softened. The first draft gave the "passes
through" explanation as fact; it now says it is not tested.
