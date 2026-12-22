# Plan: does the current-list shortcut change which strategies look like they work?

_Written 22 Dec 2026, before any strategy return below was computed, on either
market. Committed on its own so the order can be checked in git history.
Nothing below changes after the first run; anything added later is marked as
added after the results._

_Seen before writing: the file layouts of the S&P 500 membership data (column
names, the rename rows) and Tiingo's public list of tickers it supports, used
only to confirm that delisted US companies such as CELG, TWTR and XLNX are
listed (SIVB and FRC are not). Yahoo returned no data for ten delisted US
companies tried (SIVB, FRC, BBBY, ATVI, TWTR, XLNX, CELG, MON, RAI, YHOO). No
return was computed._

## Why

The working paper shows that using today's Nifty 500 list overstates an
equal-weight portfolio by 10.8 points a year. Quant researchers care less about
an index return than about whether a bias creates false strategies or hides real
ones. This study asks: if a researcher tests the textbook stock-selection
strategies on today's list instead of the real member lists, do they reach a
different conclusion? It asks this in two markets, India and the United States,
so the answer is not tied to one country.

## Markets and data, fixed now

| | India | United States |
|---|---|---|
| Universe | Nifty 500 | S&P 500 |
| Membership | `backend/research_data/nifty500/` (as in the paper) | fja05680/sp500 (MIT), commit `f4ded53`, `S&P 500 Ticker Intervals.csv`; renames linked through `inputs/sp500_changes.csv` (reason `rename`) so one company is one series |
| Prices | NSE daily files + corporate actions (as in the paper) | Yahoo adjusted closes through the product's `data.fetch_ohlcv` (current ticker); for companies Yahoo cannot price, Tiingo's adjusted end-of-day prices (free account), kept on the author's machine only |
| Today's list | members on 31 Dec 2025 | members on 31 Dec 2025 |

Months: returns from January 2015 to December 2025; strategy portfolios start in
January 2016, the first month with 12 months of history behind every signal
(120 holding months).

**US coverage rule:** US results are called "complete" if prices cover at least
95% of member-months, both overall and for companies that left. Otherwise they
are reported with the coverage figures and called "incomplete", and a bound is
added: every uncovered member-month of a leaver set to the leaver's own worst
covered monthly return.

## Strategies, fixed now

Each month t, for every company in the universe that month with returns in all
12 months t−12 … t−1 (signals use a company's own past prices, whether or not it
was a member then):

1. **Momentum (12−1):** compound return over months t−12 … t−2 (Jegadeesh and
   Titman 1993). High is good.
2. **Short-term reversal:** return in month t−1 (Jegadeesh 1990). Low is good.
3. **Low volatility:** standard deviation of the 12 monthly returns t−12 … t−1
   (in the spirit of Ang, Hodrick, Xing and Zhang 2006; monthly rather than daily
   to keep one rule for both markets). Low is good.
4. **52-week high:** price at the end of t−1 divided by the highest month-end
   price over t−12 … t−1 (George and Hwang 2004, on month-ends). High is good.

Companies are sorted into fifths by the signal. Equal weight within each fifth,
held for month t, rebalanced monthly.

- **Long-short:** best fifth minus worst fifth.
- **Long-only:** best fifth minus the equal-weight universe that month.

Each strategy is built twice per market: on the **point-in-time** universe
(members at the end of month t−1) and on **today's list** (members on
31 Dec 2025), so 4 strategies × 2 markets × 2 lists.

## The questions, fixed now

**Primary:** for each strategy and market, the long-short return in percent a
year (mean monthly × 12) and its Newey-West t-statistic (6 lags), on each list.

- The **conclusion** on a list is "works" if t ≥ 2, "reversed" if t ≤ −2, and
  "not shown" otherwise.
- The shortcut **changes the conclusion** if the two lists give different
  conclusions.
- The **distortion** is today's list minus point in time, with a 95% range from
  a circular block bootstrap of the paired months (block 6, 5,000 draws, seed
  2026). It is **material** if at least 2 points a year in size with a range
  that excludes zero.

**Secondary:** the same for long-only (best fifth minus universe); Sharpe ratios
of the long-short legs; the best and worst fifths' returns separately, to show
which leg the shortcut moves; results net of costs (India 0.1312% per rupee
traded, as before; US 0.05% per dollar traded, an assumption for a
commission-free broker plus slippage); and the two halves 2016–2020 and
2021–2025.

No prediction is written here about which way any strategy moves; the paper's
event study suggests the shortcut flatters past winners, but the strategies
rank within the list, so the effect on a long-short spread is not obvious.

## Output

`backend/scripts/strategies_study.py` writes `planning/research/strategies.json`
with a `--check` that fails if any primary long-short figure moves by more than
0.3 points a year; US prices are cached locally and git-ignored. Results go into
the working paper as a new section, and into a short write-up.

_Added after the results (US price coverage was seen before the fix; India's
strategy results were seen, US strategy results were not):_
- _Five S&P 500 renames handed the old ticker to a different company on the same
  day (Ingersoll-Rand to TT while Gardner Denver took IR; 21st Century Fox to
  TFCFA while Fox Corp took FOXA/FOX; Under Armour's share-class swap). The
  upstream file keeps one unbroken spell for the old ticker, which priced
  Ingersoll-Rand's 2017–2020 months with Gardner Denver's prices. Those spells
  are now split on the day (`us_universe.py`), and the 12 affected companies
  were re-priced._
- _US coverage came out at 97.8% of member-months but 87.9% for leavers, so by
  the rule above the US results are "incomplete" and the bound is reported. 40
  companies could not be priced by either source; several are renames or mergers
  the membership file does not link (for example GPS to GAP, STI to TFC)._

## Limits, said now

- Equal weight; monthly; four textbook signals, not a search. A researcher
  using value-weighting or other signals could see different effects.
- US prices: companies that neither Yahoo nor Tiingo can price (failed banks
  such as SVB and First Republic among them) are missing; the coverage rule and
  bound above say how much that can matter.
- Yahoo and Tiingo adjust prices for dividends and splits by their own methods.
- Not advice. This describes the past, and Finertia is not registered with SEBI.
