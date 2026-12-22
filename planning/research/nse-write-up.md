# Study 9: closing the Nifty 500 gap with NSE's own daily prices

_22 Dec 2026. Rules fixed beforehand in [nse-plan.md](nse-plan.md), committed
before the first run. Every figure below comes from
`backend/scripts/nse_study.py`, which writes [nse.json](nse.json), from NSE
files downloaded by `backend/scripts/nse_prices.py`. NSE's files are kept on
the author's machine and not redistributed. No product code changed._

## The short answer

**NSE's own daily files close the gap.** They price **99.95%** of the
Nifty 500's member-months from 2015 to 2025, against 93.6% for Yahoo. For
companies that left the index, the figure is **99.9%**, against 80%. By the
plan's rule, the universe is now **usable**.

**Where both sources have a price, they agree.** **98.7%** of the 62,437
shared company-months differ by less than 1 percentage point, above the plan's
90% bar.

**Study 8's answer holds, and grows.** With the missing companies back in, the
point-in-time portfolio made **13.4% a year**, not 14.6%. The companies Yahoo
had lost had done worse than average. Today's list still made **24.2%**. The
gap is **10.8% a year**, with a 95% range of **8.7% to 13.2%**.

## What was built

- **2,756 daily NSE price files**, every trading day from 3 November 2014 to
  31 December 2025, about 5 million lines in all. Shares in the EQ, BE and BZ
  series are included, so companies that moved to the surveillance series on
  their way down stay in.
- **24,517 corporate-action entries** from NSE's own list:
  - bonuses and splits adjust the price before the ex-date;
  - dividends are added on the ex-date, so returns include dividends, like
    Yahoo's adjusted prices;
  - rights issues, demergers and buybacks are not adjusted.
- **Linking:** each Nifty 500 company is matched to NSE's lines by ISIN,
  following ticker and ISIN changes. **938 of 939 companies** have NSE prices.

## Coverage

| Member-months covered | NSE | Yahoo |
|---|---|---|
| All, 2015–2025 | **99.95%** | 93.6% |
| Companies still in the index | 99.98% | 99.3% |
| Companies that left | **99.87%** | 79.9% |
| 2015 | 100% | 85% |
| 2025 | 99.7% | 99.0% |

The few uncovered member-months are mostly a company's first or last month:
newly listed or demerged companies such as Jio Financial, ITC Hotels and the
Raymond spin-offs, or merged ones such as HDFC and IDFC, with fewer than 15
trading days in that month.

## Agreement with Yahoo

| Shared company-months | Within 1 point | Median difference | Average difference |
|---|---|---|---|
| 62,437 | **98.7%** | 0.00 points | −0.01 points |

The largest differences are of two kinds:

- **Yahoo errors.** Months where Yahoo shows no move at all (stale prices for
  HCL Infosystems and Firstsource in 2015–16), and a 193% jump for Ahluwalia
  Contracts in September 2017 that NSE's prices do not show.
- **Actions this study does not adjust.** Siemens fell 45% on NSE prices in
  April 2025 because of its energy demerger, which Yahoo adjusts.

## Study 8 again, on NSE prices

Equal weight, rebalanced monthly, January 2015 to December 2025, no costs.

| | Point in time | Today's list |
|---|---|---|
| Yearly return | **13.4%** | **24.2%** |
| ₹1 became | ₹4.0 | ₹10.9 |
| Volatility | 21.3% | 21.2% |
| Worst fall | −50% | −39% |
| Companies held (average) | 497 | 404 |

| Today's list minus point in time | Gap a year | 95% range |
|---|---|---|
| **Whole period (primary)** | **+10.8%** | **+8.7% to +13.2%** |
| 2015–2020 | +10.3% | +8.0% to +13.6% |
| 2021–2025 | +11.4% | +7.5% to +16.0% |

## How to read it

1. **The missing companies were not random.** Adding them back lowered the
   point-in-time return by 1.2 points a year, from 14.6% to 13.4%. Today's list
   did not move. So Study 8, on Yahoo alone, slightly **understated** the
   survivorship gap, as its write-up warned it might.
2. **The universe is now fit for cross-sectional work.** Nearly every
   member-month is priced, including the companies that failed, and the prices
   agree with Yahoo where both exist.
3. **The remaining error is known and small.** Unadjusted demergers and rights
   issues make a few parents look worse on their ex-dates. With about 500
   companies in each month, one such day moves the portfolio by roughly a tenth
   of a percent at most.

## Added after the results

The agreement check found two bugs in matching corporate actions, which is
the job it was there to do. Both were fixed, and the figures above are after
the fixes:

- NSE writes some splits as "fv splt frm rs 10 to re 1", which the first rule
  missed. JSW Steel's 2017 split, for example, showed as an 88% fall.
- Some of NSE's entries carry an ISIN that the ticker history does not have,
  so actions are now also matched by ticker. Britannia's 2018 split was one.

Before the fixes, agreement was 98.3%, the point-in-time return 13.0% and the
gap 10.6% a year. The method is otherwise as planned.

## What this study cannot show

- **Rights issues, demergers and buybacks are not adjusted.**
- **Corporate-action text is parsed by rules.** About 75 entries with no amount
  or unusual wording were not read. The agreement check bounds the effect where
  Yahoo also has prices.
- **Closing prices only.**
- **2015 onwards.**
- **Not advice.** This describes the past, and Finertia is not registered with
  SEBI.

## What comes next

Re-run Study 4, buying last year's winners, on this universe: about 500
companies each month, priced through their failures, instead of 43 survivors.
