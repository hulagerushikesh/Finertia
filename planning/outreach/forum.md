# Trading forum post — draft 2

_For TradingQnA (Zerodha's forum). Its guidelines say "No promotions" and name
blogs, so this version has **no link and no site name**; the finding stands on
its own. Share the link only if someone asks for the method. Do not
attach [funnel.png](funnel.png): it carries the site's name and address._

---

**Title:** Backtested 129 Nifty strategies with out-of-sample testing. 4 survived, all on collapsed Reliance group stocks

I wanted to know how many simple strategies actually beat buy-and-hold on
Indian large caps once you test them honestly, so I wrote the rules down
first and then ran it.

**Setup**

- Momentum, MACD crossover and Bollinger mean-reversion, each with a small
  parameter grid.
- The Nifty 50 **as it stood on 1 Jan 2011**, not today's list, so the
  companies that later fell out are still in. Seven have no price history
  any more (Cairn India, HDFC, IDFC, Jaiprakash Associates, Ranbaxy,
  Reliance Capital, Sterlite) and are left out. That leaves 43 stocks, 129
  pairs.
- Daily prices, Jan 2011 to Jan 2026, 0.1% cost per trade (also run at half
  and double).
- Tuned on the first 70% of each stock's history, judged on the rest, with a
  gap between them.
- "Survives" = higher Sharpe than buy-and-hold on both stretches, plus three
  luck checks: a timing test against shuffled trades, the Deflated Sharpe,
  and the probability of backtest overfitting.

**Result**

| Step | Pairs left |
|---|---|
| Tested | 129 |
| Beat buy-and-hold on the tuning years | 50 |
| Still ahead on the unseen years | 7 |
| Passed all three luck checks | 4 |

The typical pair had a Sharpe of 0.09 on its tuning years and −0.18 after.
Just holding the typical stock gave 0.59 over the same unseen years.

**The four survivors**: Reliance Communications (momentum and MACD),
Reliance Infrastructure (MACD), Reliance Power (MACD). Those three lost 91% to
98% over the tuning years, so holding them was a very low bar. The rules also
go short, and were short about half the time, which an ordinary share account
can't do overnight. With the shorts swapped for cash, all four still beat
holding. RCom also had 295 days with no volume, so its unseen-years Sharpe of
3.04 isn't something anyone could have earned.

**834 settings on one stock.** I also tried 834 combinations on Reliance
Industries, chosen in advance. None beat holding it, on either stretch. The
best on the tuning years (Bollinger, 40 days, 3.0 wide) ranked 623rd of 834
on the unseen years.

**Survivorship bias went the other way from what I expected.** On today's
Nifty 50 list, buy-and-hold looks better (Sharpe 0.51 vs 0.28 on the tuning
years), because today's members are the ones that rose. That raised the bar,
and hid the collapsing stocks that produced all four survivors.

I also found a flaw in my own timing test (it got easier to pass as costs
rose) and re-ran it with a fairer shuffle. The same four survive.

Not advice; three textbook strategies, one period, one split, Yahoo prices.

Where is the method wrong? And has anyone here had a simple rule hold up on
years they had not looked at?
