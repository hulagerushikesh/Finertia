# Study 8: a survivorship-free Nifty 500, and how much the shortcut costs

_22 Dec 2026. Rules fixed beforehand in [nifty500-plan.md](nifty500-plan.md),
committed before the first run. Every figure below comes from
`backend/scripts/nifty500_study.py`, which writes
[nifty500.json](nifty500.json); run it with `--check` to confirm the figures
still match. No product code changed._

## The short answer

**Using today's Nifty 500 list instead of the list as it stood each month
overstated returns by 9.6% a year.** From 2015 to 2025, an equal-weight
portfolio of the companies that were actually in the Nifty 500 each month made
**14.6% a year**. The same portfolio built from the companies in the index at
the end of 2025, the usual shortcut, made **24.2% a year**. The 95% range for
the gap is **7.3% to 12.3% a year**. By the plan's rule, survivorship bias here
is **material**.

The membership history is sound, but **free prices fall short**. Yahoo prices
**93.6%** of member-months, below the plan's 95% bar for "usable". Coverage is
**99%** for companies still in the index but only **80%** for the 425 that left
it. Later studies on this universe must report that gap, or close it with
NSE's own daily files.

## What was built

- **Membership:** the Nifty 500 as it stood on every day from 2015, from an
  open reconstruction of every NSE Indices change notice (MIT License, pinned).
  Before this study, we checked it against six archived official lists it had
  not been checked against. Five matched exactly, and one differed by a single
  swap on the day the change took effect. It is in
  `backend/research_data/nifty500/`, with a helper
  (`backend/scripts/universe.py`) and the check (`universe_check.py`).
- **939 companies** were members at some point in 2015–2025, and 66,716
  member-months in all.

## Coverage: what free data reaches

| | Companies | Member-months | Covered by Yahoo |
|---|---|---|---|
| All | 939 | 66,716 | **93.6%** |
| Still members at the end of 2025 | 514 | 47,136 | 99.3% |
| Left before 2026 | 425 | 19,580 | **79.9%** |

Coverage by year rises from **85% in 2015** to **99% in 2025**: the further
back, the more companies have since disappeared. 107 companies have no Yahoo
prices at all. The ones missing the most member-months mix three kinds:

- mergers (HDFC, Mindtree, IDFC, Hexaware);
- collapses (DHFL, Lakshmi Vilas Bank, Reliance Capital);
- a few, like J.B. Chemicals and Gujarat State Petronet, that Yahoo does not
  price under any ticker in the history (both have been part of later merger
  deals).

## Survivorship bias: the shortcut against the truth

Equal weight, rebalanced monthly, January 2015 to December 2025, no costs.

| | Point in time | Today's list | Nifty 500 index |
|---|---|---|---|
| Yearly return | **14.6%** | **24.2%** | 12.1% |
| ₹1 became | ₹4.5 | ₹10.9 | ₹3.5 |
| Volatility | 20.9% | 21.1% | 16.4% |
| Worst fall | −47% | −38% | −30% |
| Companies held (average) | 466 | 402 | — |

| Today's list minus point in time | Gap a year | 95% range |
|---|---|---|
| **Whole period (primary)** | **+9.6%** | **+7.3% to +12.3%** |
| 2015–2020 | +8.2% | +5.6% to +12.0% |
| 2021–2025 | +11.4% | +7.5% to +16.1% |
| With India's costs | +9.6% | +7.4% to +12.3% |

The index itself is weighted by company size, so it is not directly comparable.
Its 12.1% is a sanity check that the point-in-time portfolio is in the right
range, with the extra coming from equal weight's tilt toward smaller companies.

## How to read it

1. **The shortcut picks the winners in hindsight.** A company is in the
   Nifty 500 in 2025 largely because it grew. Holding today's list back to 2015
   means holding, from the start, the companies that were going to grow, and
   leaving out the ones that were going to shrink. That is worth almost 10% a
   year on paper and nothing in reality. Any Indian backtest built on a current
   index list carries this.
2. **The gap is not about a few failures.** It is positive in both halves and
   larger in the second. It also comes with a smaller worst fall, which makes
   the shortcut look safer as well as richer.
3. **The point-in-time figure is not exact either.** It leaves out the
   member-months Yahoo cannot price. The missing companies include both
   failures, which would lower its return, and companies bought at a premium in
   mergers, which would raise it. So the direction of that error is not known,
   and the 9.6% should not be read to the decimal. Against a gap this large, it
   is unlikely to change the reading.

## Added after the results

- **Retries.** On the first run, Yahoo answered "no data" for some companies it
  does price, such as Pidilite and Suzlon, when asked for many at once. The
  script now retries every miss one at a time, twice, before counting it as
  uncovered. That run gave 92.8% coverage and a 9.5% gap; the figures above are
  from the run with retries. The method is otherwise unchanged.
- **The worst-case rule could not bite.** The plan's worst case counts a member
  as lost if its Yahoo history stops while it is still in the index. No such
  case occurred: Yahoo drops a departed company's **whole** history instead of
  cutting it short. So Yahoo alone cannot bound the error from missing
  companies. NSE's daily files, which keep every listed company, would.

## What this study cannot show

- **Yahoo only.** The 6.4% of member-months it cannot price are out of both
  portfolios.
- **Equal weight, not the index's weights.**
- **Yahoo's adjusted prices,** which are sometimes wrong around splits and
  bonuses.
- **2015 onwards,** where the membership history begins.
- **Not advice.** This describes the past, and Finertia is not registered with
  SEBI.

## What comes next

1. **Close the coverage gap with NSE's own daily files (bhavcopies),** which
   price every company that traded, including the ones Yahoo has dropped. With
   that, the universe would pass the 95% bar, and the error from missing
   companies would be measured, not guessed.
2. **Re-run Study 4, buying last year's winners, on this universe:** about 460
   stocks a month instead of 43, so the result has a chance to be told apart
   from noise.
