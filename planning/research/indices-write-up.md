# Does the shortcut's cost depend on the index?

_Plan: [indices-plan.md](indices-plan.md), committed before any return was
computed. Results: [indices.json](indices.json). Also Section 5.5 of the
[working paper](paper/main.pdf). Not advice; this describes the past, and
Finertia is not registered with SEBI._

## The question

The working paper measured the cost of backtesting on today's list for the
Nifty 500 only. Is that a quirk of one index? This study repeats the same
measurement on the Nifty 50 (largest companies), the Midcap 150 and the
Smallcap 250, over the same months for all four: May 2016 to December 2025.

## The member lists

Taken from the same open reconstruction as the Nifty 500. Checked against eight
official lists saved by the Wayback Machine that the reconstruction's author did
not use: **all eight match exactly**. Six of the eight are from 2025–26, so this
checks the recent lists more than the old ones. NSE's own price files cover
99.7% or more of the months for companies that left each index.

## What happened

| Index | Real lists | Today's list | Overstatement (95% range) | From dropping leavers | From holding joiners early | Left after factor adjustment |
|---|---|---|---|---|---|---|
| Nifty 50 | 15.2% a year | 22.4% | **7.1** [4.5, 10.2] | 3.4 | 3.8 | 4.9 (t 4.61) |
| Midcap 150 | 17.8% | 25.0% | **7.1** [3.7, 11.0] | 4.8 | 2.3 | 4.5 (t 3.70) |
| Smallcap 250 | 14.5% | 27.4% | **12.9** [9.1, 17.4] | 9.3 | 3.6 | 10.2 (t 7.85) |
| Nifty 500 | 15.8% | 26.4% | **10.6** [8.2, 13.4] | 6.1 | 4.5 | 8.0 (t 9.90) |

- **Even the Nifty 50 is overstated by 7.1 points a year** (7.7 over the
  paper's full 2015–2025 window), although only a few companies change each
  year.
- **Small caps are overstated most, 12.9 points**, mostly from dropping the
  companies that later left.
- The plan expected the overstatement to grow as companies get smaller. It does,
  but only from mid caps to small caps: the Nifty 50 and Midcap 150 figures are
  the same. The Smallcap 250 figure is 5.8 points above the Nifty 50's, with a
  95% range of 1.7 to 9.9.
- In every index most of the overstatement survives a standard four-factor
  adjustment, as in the factor study.

## Comparison with the closest study

Ranse (2026) reports 4.94 points a year for the Smallcap 250 over 2016–2025, by
comparing today's members with every company that was ever a member. Built
that way here, the figure is **7.5 points** (95% range 4.9 to 10.3). The member
lists, price adjustments and months differ, so this is the same direction and
size range, not a replication.

## What this does not show

- Equal weight only; no free share-count history exists for NSE to build a
  value-weighted version, and Ranse finds the sign can reverse under value
  weighting in small caps.
- One decade, a strong one for mid and small caps.
- The member lists are an independent reconstruction, not exchange data.

## Re-run

```bash
cd backend && .venv/bin/python scripts/indices_check.py          # member lists against the eight archived official lists
cd backend && .venv/bin/python scripts/indices_study.py --check  # rebuilds from NSE's cached files
```

Both passed on 23 Dec 2026.
