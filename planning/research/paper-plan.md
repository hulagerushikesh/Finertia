# Paper plan: where the 10.8% comes from, and how robust it is

_Written 22 Dec 2026, before any of the analyses below was run. Committed on its
own so the order can be checked in git history. Nothing below changes after the
first run; anything added later is marked as added after the results._

_Already known when writing (Studies 8 and 9, published in this repository):
on NSE prices, 2015–2025, equal-weight monthly, today's (31 Dec 2025) Nifty 500
list held back returned 24.2% a year and the point-in-time list 13.45%, a gap of
10.77% (95% range 8.66–13.24%). The halves were +10.3% (2015–2020) and +11.4%
(2021–2025). No figure below has been computed yet._

## Why

The paper turns Studies 8 and 9 into one working paper. A single gap number is
not enough for that. A reader will ask three things:

1. **Which error is it?** Using today's list makes two different mistakes at
   once. It drops companies that were members then but left (survivorship), and
   it holds companies that are members now before they joined (look-ahead, or
   "pre-inclusion" bias). The literature often treats these as one thing.
2. **Why does it happen?** If the look-ahead part dominates, the mechanism
   should be visible as strong returns in the months before a company joins,
   and weak returns before a company leaves.
3. **Is it robust?** To how often the portfolio rebalances, how long the
   backtest is, what is assumed about companies that stop trading, extreme
   months, trading costs and the bootstrap block length.

The closest published work (Ranse, arXiv 2603.19380, 2026) measures a 4.94% a
year survivor-only bias in the Nifty Smallcap 250, with membership
reconstructed from traded-value ranks rather than official changes, a complete
universe held for the whole period rather than point in time, and no split or
bonus adjustment. This paper uses official membership, adjusted total returns
and a month-by-month point-in-time universe.

## Data, fixed now

Unchanged from Studies 8 and 9: the Nifty 500 membership history
(`backend/research_data/nifty500/`, checked against six archived official
lists), and monthly total returns built from NSE's daily price files and
corporate actions exactly as `backend/scripts/nse_study.py` builds them.
2015-01 to 2025-12, 132 months. Equal weight, monthly rebalance, unless a
robustness item says otherwise.

## Definitions, fixed now

Each month m, for each company s that was ever a member in 2015–2025:

- **PIT(m, s):** a member on the last day of month m−1 (Study 8's rule).
- **TODAY(s):** a member on 31 Dec 2025.

Four equal-weight portfolios, each holding every eligible company with a return
that month:

| Portfolio | Holds | Meaning |
|---|---|---|
| P0 | PIT | the honest backtest |
| PS | PIT and TODAY | honest list with leavers removed: survivorship only |
| PU | PIT or TODAY | honest list plus future joiners: look-ahead only |
| T  | TODAY | the shortcut |

## The questions, fixed now

### 1. Decomposition (primary)

Gap = CAGR(T) − CAGR(P0), split two ways:

- path A: **survivorship** = PS − P0, then **look-ahead** = T − PS;
- path B: **look-ahead** = PU − P0, then **survivorship** = T − PU.

The headline split is the average of the two paths (the Shapley split, which
does not depend on order); both paths are reported. Each part gets a 95% range
from the same circular block bootstrap as Study 8 (block 6 months, 5,000 draws,
seed 2026), resampling the months of all four portfolios together.

**Reading:** a part is "material" if its Shapley value is at least 1% a year
and its 95% range (from the bootstrap distribution of the Shapley value) is
above zero; the part with the larger Shapley value is called the main source.

### 2. Who the leavers are

Each company that left the index before 31 Dec 2025 (and is not back in on that
date) is put in one of two groups by its NSE prices:

- **stopped trading:** no NSE price in December 2025 (delisted, merged,
  suspended or otherwise gone);
- **still trading:** has an NSE price in December 2025 (demoted but listed).

The survivorship part is split between the two groups the same way as in
question 1 (Shapley over the two groups: add back only one group, then only the
other). Reported with the number of companies and member-months in each group.

### 3. Mechanism: returns around joining and leaving

Event study on monthly returns in excess of P0 that month:

- **joins:** every month a company enters the index (a PIT spell starts),
  months −24 to +24 relative to the first month it is held by P0;
- **exits:** every month a spell ends, months −24 to +24 relative to the first
  month it is no longer held.

Average excess return per event month (equal weight across events with a
return), and the cumulative average from −24. A t-statistic per window uses
the cross-section of event-level cumulative excess returns for the windows
[−24, −13], [−12, −1], [0, +11] and [+12, +23]. Read as description only. No
claim that joining causes anything.

Also reported: the look-ahead part recomputed with future joiners held only in
the 12 months before they join, and only earlier than that. This shows how
much of the look-ahead bias comes from the run-up right before inclusion.

### 4. Robustness (each reported against the primary gap and split)

1. **Rebalancing:** quarterly and yearly instead of monthly (weights drift
   between rebalances; eligibility is still checked monthly for P0, i.e. a
   company leaving the index is sold that month, its weight given equally to
   the others).
2. **Backtest length:** the shortcut taken at the end of each year Y = 2016 …
   2025, over 2015 to Y, with today's list as of 31 Dec Y. The gap against
   horizon length; the literature predicts it grows with length.
3. **Companies that stop trading while members:** Studies 8–9 leave the
   missing month out. Here, the first missing member-month of a company that
   never trades again is given a return of −30% (roughly the average
   performance-related delisting return in Shumway 1997 for US stocks) and,
   as a bound, −100%.
4. **Extreme months:** monthly company returns winsorised at the 1st and 99th
   percentiles of the pooled panel.
5. **Costs:** net of trading costs (India's charges plus 2 bp slippage,
   0.1312% per rupee traded, from Study 4), turnover-based.
6. **Risk numbers:** volatility, Sharpe ratio (0% risk-free and a 6.5%
   risk-free rate), worst fall, for P0 and T.
7. **Bootstrap block length:** 3 and 12 months.

No reading is attached to the robustness items beyond reporting them; a
robustness item that flips the sign of the primary gap is said plainly.

## Output

`backend/scripts/paper_study.py` writes `planning/research/paper.json`, with
`--check` re-running from the cache and failing if the gap or either Shapley
part moves by more than 0.3% a year. The paper itself is
`planning/research/paper/` (LaTeX source and PDF). No product code changes.
NSE's files are not redistributed.

## Limits, said now

- **Equal weight only.** No free historical share counts exist for NSE, so a
  value-weighted version cannot be built honestly. Ranse (2026) found the sign
  of survivorship bias can flip under value weighting in small caps; this paper
  cannot test that.
- Rights issues, demergers and buybacks are not adjusted (Study 9).
- "Stopped trading" mixes failures with takeovers, which usually end at a
  premium; NSE's price files do not say which.
- One index, one decade, one country. Not advice; this describes the past, and
  Finertia is not registered with SEBI.
