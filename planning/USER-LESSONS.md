# Using Finertia as a user: the lesson course

_Written 29 Dec 2026 for the author, who is learning to judge trading rules with
Finertia before showing it to anyone. Every expected number below was produced by
Finertia's own code on the local price cache, which reproduces Lesson 1 exactly
(203.7% total return, 74 trades). None was checked on the live site signed in, so
small differences can appear if Yahoo has revised a price since._

This course teaches how to judge a rule. It never says what to buy or sell, and a
good score describes only the past.

## The set-up every lesson uses

Reliance (RELIANCE.NS), 1 Jan 2015 to 31 Dec 2024, Own rule, cost "By market"
(about 0.13% each way on Indian stocks), slippage 2 bps, fixed size. Start from
[the Lesson 1 workspace](https://finertia.hulage.in/dashboard?ticker=RELIANCE.NS&start=2015-01-01&end=2024-12-31&strategy=rules&cost_model=auto&slippage_bps=2&rule=%7B%22direction%22%3A%22long%22%2C%22entry%22%3A%7B%22all%22%3A%5B%7B%22left%22%3A%7B%22ind%22%3A%22close%22%7D%2C%22op%22%3A%22%3E%22%2C%22right%22%3A%7B%22ind%22%3A%22sma%22%2C%22n%22%3A200%7D%7D%5D%7D%2C%22exit%22%3A%7B%22all%22%3A%5B%7B%22left%22%3A%7B%22ind%22%3A%22close%22%7D%2C%22op%22%3A%22%3C%22%2C%22right%22%3A%7B%22ind%22%3A%22sma%22%2C%22n%22%3A200%7D%7D%5D%7D%7D&sizing=fixed)
and change only what a lesson asks.

## Done so far

| Lesson | What it taught | The author's answer |
|---|---|---|
| 1. Backtest | The 200-day rule turned ₹1 lakh into ₹3.04 lakh; simply holding Reliance gave ₹6.35 lakh | — |
| 2. Validation | "1 of 5 checks passed", "Not proven": +205.6% in the earlier part, −0.7% in the later part | "I'd drop it for losing to holding" |
| 3. Scan, today's Nifty 50 | Beat holding on 1 of 50 stocks, where luck alone gives about 2.5 | "Most stocks rose so holding won" |
| 4. Scan, members at the time | Beat holding on 0 of 70, where luck alone gives about 3.5 | "Today's list only has the winners" |

## Lesson 5: test a rule of your own

1. **Write the rule down before running anything.** Changing it after seeing the
   result fits it to these years, the trap from Lesson 2.
2. Open the workspace link above, change the Entry and Exit boxes, and run the four
   tests: Backtest, Validation (once; the limit is 10 a month), Scan on today's
   Nifty 50, then "Scan the members at the time instead" and Run scan again.
3. Fill in your column. The two example columns are already worked out, so if you
   pick one of those you can check your screen against it.

| Test | Your rule | 200-day average | Buy the dip | Breakout |
|---|---|---|---|---|
| ₹1 lakh became (holding: ₹6.35 lakh) | | ₹3.04 lakh, 74 trades | ₹1.36 lakh, 26 trades | ₹2.11 lakh, 50 trades |
| Validation | | 1 of 5, Not proven | 1 of 4, Not proven | 1 of 5, Mixed |
| Earlier part → later part | | +205.6% → −0.7% | +28.5% → +5.8% | +91.5% → +10.0% |
| Today's Nifty 50: beat holding | of 50 (luck: 2.5) | 1 | 0 | 0 |
| Members at the time: beat holding | of about 70 (luck: about 3.5) | 0 of 70 | 2 of 73 (luck 3.6) | 0 of 72 (luck 3.6) |

The two example rules:

- **Buy the dip:** enter when RSI (14 days) is below the number 30; exit when RSI
  is above 50. The Validation card counts 4 checks, not 5, because "Above zero"
  shows "cannot say": 26 trades are too few to tell.
- **Breakout:** enter when Price is at or above the Highest close (50 days); exit
  when Price is at or below the Lowest close (20 days).

**How to read it.** A rule earns a closer look only if it beats holding *and* beats
the luck count on the members-at-the-time list. None of the three does. Buy the dip
beat holding on 2 stocks where luck alone gives about 3.6, and none survives the
correction for testing many stocks at once, so those two are what luck looks like.
The breakout held up better than the 200-day rule in the later part (+10.0% against
−0.7%) and still lost to holding by a wide margin. This is the normal result.

## Lesson 6: how wrong can the cost be?

On the Backtest page, find the **Cost tolerance** box under the results.

| Rule | Assumed | Breakeven | Headroom |
|---|---|---|---|
| 200-day average | 13 bps | 162 bps | 12.4× |
| Buy the dip | 13 bps | 131 bps | 10.0× |
| Breakout | 13 bps | 161 bps | 12.3× |

Breakeven is the charge per trade at which the rule's yearly return falls to zero.
All three rules trade a few times a year, so costs could be ten times what was
assumed before they stopped making money. **Costs are not why these rules fail;
losing to holding is.** Costs matter for rules that trade every few days. Try one:
RSI (2 days) below 10 in, above 70 out. Expected: 221 trades, ₹1 lakh becomes
₹0.94 lakh, breakeven 10 bps, **0.8× headroom**, shown in red: at the assumed
cost it already loses money.

**Question:** which number on this box would worry you, and why?

## Lesson 7: the same trap, measured on 500 stocks

Lesson 4 showed that testing on today's list flatters a rule. Open
[the paper page](https://finertia.hulage.in/writeup/paper) and find how big that
effect is when nothing but the list changes. Expected: an equal-weight portfolio
of today's Nifty 500 returned 24.22% a year from 2015 to 2025; the companies
actually in the index at each point returned 13.45%. **The shortcut adds 10.8
points a year** (95% range 8.7 to 13.2).

**Question:** if a website shows a strategy tested on "the Nifty 50 stocks" over
the last ten years, what is the first thing you would ask?

## The checklist to keep

Before believing any backtest, Finertia's or anyone else's:

1. Was the rule written down before the test, or tuned on these years?
2. Does it beat simply holding, not just make money?
3. Does it hold up in the later part it was not built on?
4. Across many stocks, does it beat the luck count?
5. Were the stocks the ones in the index *at the time*, not today's winners?
6. How much higher could costs be before it stops making money?

A rule that passes all six has passed a test of the past. It is still not a
forecast.

## After the course

The LinkedIn post was paused on 17 Dec until the author is confident in the
results. That decision is the author's; nothing here assumes it.
