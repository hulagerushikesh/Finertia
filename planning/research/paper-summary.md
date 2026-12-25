# Testing on today's index list made Indian stocks look about 11 points a year better than they were

_Plain-language summary, updated 24 Dec 2026, of the working paper (January 2027 version) "When Today's Index
List Writes History: Survivorship and Look-Ahead Bias in Indian and US Equity
Backtests". Every figure below is one of the paper's own numbers, and
`frontend/src/lib/paperFigures.test.js` fails the build if this page and
`planning/research/paper/numbers.tex` ever disagree._

A common shortcut when testing a stock-picking idea: take the companies in an
index today, download their price history, and run the test back through the
years. The paper measures what that shortcut costs, using the Nifty 500 as it
really stood each month and NSE's own daily price files for every company,
including the ones that later left the index or stopped trading.

## The short answer

From 2015 to 2025, an equal-weight portfolio of today's Nifty 500 list returned
24.22% a year. The same portfolio built from the companies that were actually in
the index at each point returned 13.45% a year. The shortcut adds 10.8
percentage points a year, with a 95% range of 8.7 to 13.2 points.

Over eleven years that is the difference between money growing 4.0 times and
growing 10.9 times. The risk-adjusted score (Sharpe ratio) rises from 0.70 to
1.14, so the shortcut makes the portfolio look both richer and safer.

## Where the extra return comes from

Two mistakes are mixed together in the shortcut, and the paper splits the gap
between them.

- **Survivorship: 6.2 points a year.** Today's list leaves out every company
  that dropped out. Most of these did not go bust; they shrank and were moved
  out of the index. Of 939 companies that were ever members, 438 are not on
  today's list.
- **Look-ahead: 4.6 points a year.** Today's list also includes companies
  before they joined. Companies tend to join after a strong run, so the test
  quietly buys future winners early. In the year before joining, future members
  beat the index portfolio by a median of 30.7%.

## It is not just the Nifty 500

The same shortcut, measured over a common window, overstates the equal-weight
Nifty 50 by 7.1 points a year, the Midcap 150 by 7.1 and the Smallcap 250 by
12.9. The Nifty Next 50, the 50 companies just below the Nifty 50, is
overstated most of all, by 14.0 points. The error is largest just below the
top and among the smallest companies.

In the US, the same check on an equal-weight S&P 500 finds a smaller gap of
4.4 points a year.

## A plain size rule gives the same error

The paper also ignores NSE's lists entirely. Every six months it keeps the 500
companies with the most rupees traded a day. Testing on that rule's final list
overstates returns by 11.7 points a year, against 10.4 for the real Nifty 500
over the same months. So the error does not come from NSE's committee. It comes
from choosing the biggest companies at the end of the test, which means it can
be estimated in any stock market with public daily prices.

## Skipping new listings does not fix it

Companies that joined the index soon after listing, and long-listed companies
that grew into it, both carry the look-ahead part, roughly in proportion to how
often each joins. A test on today's list that leaves out every company listed
in the previous two years still overstates returns by 10.5 points a year. The
only fix is the list as it stood at the time.

## A factor model does not catch it

A standard check is to ask whether extra return is just exposure to well-known
styles: the market, small companies, cheap companies and recent winners. Those
four factors explain only 10% of the Nifty 500 gap. The rest shows up as alpha,
the part usually read as skill. The shortcut produces exactly the kind of
result a researcher hopes to find.

## It can flip a strategy's verdict

The paper tests four textbook stock-ranking rules on both lists, in India and
the US. Three give the same verdict either way. The fourth, holding the
least volatile stocks instead of the most volatile, changes. On the real
Nifty 500 lists the low-volatility spread is 0.0 points a year, neither good nor
bad. On today's list it is −18.3 points a year and looks like a clear failure.
The US shows the same flip.

## When bigger companies weigh more

Equal weight gives a small company the same say as a giant. Weighting each
company by how much of it trades each day, the closest size measure that free
Indian data allow, the Nifty 500 gap shrinks to 3.5 points a year over
2015–2025, and the mid- and small-cap gaps disappear. So the headline 10.8
points applies to tests that weight every company equally, which is how many
simple backtests are built.

## What this does not show

- It measures a testing error. It says nothing about which stocks or
  strategies will do well in future, and none of it is investment advice.
- Proper market-value weights were not available for free, so traded value
  stands in for them.
- No one outside this project has reviewed the paper yet.
- The US figures rest on free price sources that change over time. A fresh
  re-run moved some of them slightly, though none of the conclusions.

## Checking it yourself

The membership data and the code are in the project's
[public repository](https://github.com/hulagerushikesh/Finertia). So is
one command that downloads every public input and reproduces the paper's
numbers from empty folders. On a fresh run it matched every India figure
exactly. Eight analysis plans were written down and committed before any result
in the later sections was computed.

Finertia's [Scan](/scan) offers the Nifty 50 and the Nifty Next 50 as their
members were at the time, next to today's lists, so you can see the difference
on your own strategy.
