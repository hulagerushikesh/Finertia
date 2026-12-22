# Is the shortcut's extra return just a factor tilt?

_Plan: [factors-plan.md](factors-plan.md), committed before any regression was
run. Results: [factors.json](factors.json). Also Section 7 of the
[working paper](paper/main.pdf). Not advice; this describes the past, and
Finertia is not registered with SEBI._

## The question

The working paper shows that building a backtest on today's index list inflates
returns, and the strategies study shows it can flip a strategy's verdict. A
quant researcher's first objection: maybe the shortcut only tilts the portfolio
towards things a standard model already explains, such as small stocks or
stocks that were rising. If so, a researcher who adjusts for those factors is
protected.

Every return series was regressed on the four-factor model (market, size, value,
momentum): IIMA's Indian factors for India and Kenneth French's factors for the
US. "Alpha" is the return left over after the factors, in points a year.

## What happened: the gap

| Market | What | Raw gap | Alpha after factors (t) | Share the factors explain |
|---|---|---|---|---|
| India | Today's list minus real lists | 9.1 | **8.2 (11.3)** | **10%** |
| US | Today's list minus real lists | 4.4 | **4.2 (12.0)** | **5%** |

- The real member portfolio is priced almost exactly by the factors: alpha
  0.3 (t 0.21) in India and −1.5 (t −1.37) in the US.
- The today's-list portfolio shows a significant alpha: 8.5 (t 7.45) in India
  and 2.7 (t 2.73) in the US.
- Both halves of the gap, survivorship and look-ahead, survive adjustment on
  their own in both markets. The plan's verdict is "not explained" in both.

So adjusting for factors does not clean up the bias. It shows up as alpha,
which is exactly the number a researcher reads as skill.

(The raw India gap here is the average of monthly differences, 9.1 points; the
paper's 10.8 is the difference in yearly growth. The US gap is new to this
study and comes from incomplete prices for companies that left the index, so it
may be understated.)

## What happened: strategy verdicts after factors

| Market | Strategy | Real lists | Today's list | Difference | Verdict changes |
|---|---|---|---|---|---|
| India | Low volatility | +6.7 (t 1.86) | −9.3 (t −2.51) | **−15.9 (t −7.26)** | **yes** |
| US | Low volatility | −0.4 (t −0.17) | −8.4 (t −2.82) | **−8.0 (t −4.95)** | **yes** |
| India | 52-week high | +4.0 (t 0.99) | −0.7 (t −0.16) | **−4.6 (t −2.48)** | no |
| US | 52-week high | +1.1 (t 0.43) | −2.9 (t −1.33) | **−4.0 (t −2.98)** | no |
| India | Short-term reversal | +7.8 (t 1.87) | +4.2 (t 0.93) | **−3.6 (t −2.05)** | no |

Momentum and US reversal show no material difference. The low-volatility flip
survives the factor adjustment in both markets.

## An expectation that was wrong

Before the run the plan wrote down that much of the low-volatility distortion
would be market exposure (volatile survivors of a rising market carry high
betas). It is not: the distortion's market loading is −0.04 in both markets and
not significant.

## What this does not show

- The Indian factors are built by IIMA from all listed companies, not from the
  Nifty 500. The four-factor model is the richest available for India.
- US prices for companies that left the index are incomplete (88% of their
  months), so the US figures are labelled incomplete.
- Momentum's alpha against a model that already contains a momentum factor is
  mechanically small, so those rows are not read either way.
- This is about the choice of stock list, not evidence for or against any
  strategy.

## Re-run

```bash
cd backend && .venv/bin/python scripts/factors_study.py --check
```

Downloads the factor files again and re-runs; it passed on 23 Dec 2026 with every
primary alpha within 0.3 points a year and all four factor files unchanged.
