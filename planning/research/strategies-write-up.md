# Does today's index list change which strategies look like they work?

_Plan: [strategies-plan.md](strategies-plan.md), committed before any strategy
return was computed. Results: [strategies.json](strategies.json). Also Section 6
of the [working paper](paper/main.pdf). Not advice; this describes the past, and
Finertia is not registered with SEBI._

## The question

A researcher testing a stock-selection idea has to pick which stocks to test it
on. The easy choice is today's index list. The working paper shows that choice
inflates an equal-weight Nifty 500 portfolio by 10.8 points a year. This study
asks the question a researcher actually cares about: does the easy choice change
the **verdict** on a strategy?

Four textbook signals were tested in two markets, India (Nifty 500) and the US
(S&P 500), January 2016 to December 2025. Each was tested on the stocks that were
really in the index each month and on today's (31 Dec 2025) list. The test is the
best fifth of stocks minus the worst fifth, equal weight, monthly.

## What happened

| Market | Strategy | Real lists | Today's list | Difference | Verdict changes |
|---|---|---|---|---|---|
| India | Momentum | +15.3% a year (t 2.67) | +15.8% (t 2.85) | +0.4 | no |
| India | Short-term reversal | +4.5% (t 1.12) | +0.9% (t 0.20) | −3.6 | no |
| India | Low volatility | +0.0% (t 0.00) | −18.3% (t −2.44) | **−18.4** | **yes** |
| India | 52-week high | +9.2% (t 1.67) | +4.7% (t 0.95) | **−4.5** | no |
| US | Momentum | −1.5% (t −0.32) | +0.3% (t 0.08) | +1.8 | no |
| US | Short-term reversal | +1.9% (t 0.57) | +0.1% (t 0.03) | −1.7 | no |
| US | Low volatility | −5.4% (t −1.10) | −13.9% (t −2.91) | **−8.6** | **yes** |
| US | 52-week high | −2.7% (t −0.66) | −5.7% (t −1.61) | −3.0 | no |

Bold differences are "material" by the plan: at least 2 points a year with a 95%
range that excludes zero.

- **The same strategy flips in both markets: low volatility.** On the real lists,
  calm stocks did neither better nor worse than volatile ones. On today's list
  they appear to lose significantly. The reason is in the volatile fifth: today's
  list keeps the volatile companies that later succeeded and drops the ones that
  did not. India's volatile fifth returned 34.6% a year on today's list against
  14.1% on the real lists; in the US, 25.4% against 15.6%.
- **Long-only momentum looks better on today's list in both markets** (India 6.5%
  to 9.8% a year over its own universe; US −0.5% to 2.6%), a material distortion
  in each, although the long-short verdict does not change.
- **US momentum did not work over this decade on either list.**

## How sure

- India's prices and membership are the paper's: 99.95% of member-months priced.
- US prices are **incomplete** by the plan's rule: Yahoo plus Tiingo price 97.8%
  of member-months but only 87.9% for companies that left; 40 companies, among
  them failed banks such as First Republic, could not be priced. A bound that sets
  every missing month to that company's worst month changes no verdict.
- One mistake in the US membership file was found and fixed before the US
  strategy results were seen: five renames that handed an old ticker to a
  different company on the same day (Ingersoll-Rand and Gardner Denver, 21st
  Century Fox and Fox Corp, Under Armour's share classes). The plan records it.
- Equal weight, four signals, one decade. Not evidence for or against these
  strategies; evidence about the universe choice.
