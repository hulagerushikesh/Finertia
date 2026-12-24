# Two weeks before the paper goes out (24 Dec 2026 – 6 Jan 2027)

_Written 23 Dec 2026. The paper is posted on SSRN in the week of 11 Jan 2027
(decision D-0019). This plan uses the two weeks before then to make it deeper.
The aim is not more tables. It is two new results, each answering a question a
quant reviewer would ask, plus a replication package that lets anyone check every
number._

Each study keeps the paper's working rules:

- Its plan is written and committed before the first run.
- Anything changed after seeing results is marked "added after the results".
- A check script re-runs it with a set tolerance.
- Its figures reach the paper only through `paper_numbers.py`.
- Everything costs ₹0 and uses only data the project already holds or can
  download for free.

## The order

| Days | Study | The question it answers |
|---|---|---|
| 24–27 Dec | 1. Rule-based rebuild | Is the bias caused by how indexes are built, so it would appear in any market? |
| 28–30 Dec | 2. Who joins: new listings or promotions | Where exactly does the look-ahead return come from? |
| 31 Dec | 3. Nifty Next 50 and Nifty 100 | Does the result hold for the two lists between the Nifty 50 and the Midcap 150? |
| 1–3 Jan | 4. Replication package | Can a stranger reproduce every number from an empty folder? |
| 4–6 Jan | 5. Read-through and freeze | Is the paper consistent, short and dated January? |

25 Dec and 1 Jan are kept light. If a study runs over, study 3 is cut first,
then study 2. Studies 1 and 4 are the ones worth the time.

## 1. Rule-based rebuild (the main new result)

**Question.** The paper shows today's list overstates returns. A reviewer will
ask why. Is it something peculiar to NSE's committee decisions, or does any rule
that ranks companies by size produce it?

**Design.**
- Ignore the real membership. Every six months, build a synthetic "top 500" from
  NSE's daily price files alone: rank every listed stock by its average daily
  traded value over the previous six months.
- Then repeat the paper's comparison on the synthetic index. An equal-weight
  portfolio of the companies in it at the end is compared with the companies in
  it at each point in time, using the same months, bootstrap and decomposition.

**Why it matters.** If the synthetic index shows a gap close to the real
10.8 points, the bias comes from the ranking rule itself. Any researcher can
then measure it in a market where no one has reconstructed membership. That
makes the paper a method, not just one measurement.

**What would count against it.** If the synthetic gap is far smaller, committee
decisions or the free-float rules matter. The paper would say so, and that is
still a finding.

**Data.** NSE daily price files from Nov 2014 onward, already cached (prices and
traded value).

## 2. Who joins: new listings or promotions

**Question.** Future members beat the index by a median of 30.7% in the year
before joining. Is that mostly recent stock-market listings that join soon after
listing, or long-listed companies rising through the ranks?

**Design.**
- Split joins by how long the company had been listed when it joined (first
  appearance in the NSE files). The cut-off is fixed in the plan before any run:
  under two years versus two years or more.
- Repeat the event study and the look-ahead share for each group.

**Why it matters.** It shows where the look-ahead return sits, and it tells a
practitioner which shortcut to avoid. For example, adding recent listings to a
backtest universe early could do most of the damage.

**Data.** As above.

## 3. Nifty Next 50 and Nifty 100

**Question.** The paper covers the Nifty 50, Midcap 150, Smallcap 250 and
Nifty 500. The Next 50, the 50 companies ranked just below the Nifty 50, sits
between the first two. The Nifty 100 is the two together.

**Design.** The same method as section 5.5. These are two more rows in its
table. The Next 50 history was added and checked on 23 Dec for the Scan: three
archived official lists, all exact. The Nifty 100 history comes from the same
source. It is checked the same way before it is used.

## 4. Replication package

**Question.** Can someone with no access to this machine reproduce the paper?

**Deliverable.**
- One command that starts from empty caches. It downloads the public NSE files
  and the factor files, rebuilds the membership and returns, re-runs every study
  and rewrites `numbers.tex`.
- A check that the rewritten file equals the committed one.
- A replication section in the repository README with how long the run takes
  and the disk space it needs.
- The checksums of every downloaded input.
- No NSE, Tiingo or Yahoo data is redistributed. The package downloads it.

**Why it matters.** Reviewers and hiring managers are more likely to trust a
result they could re-run, and this is the cheapest thing that makes the paper
more credible.

## 5. Read-through and freeze

- Fold studies 1–3 into the paper and update the abstract and conclusion. Stay
  at about 14 pages.
- Change the date line to January 2027.
- Update the paper page on the site and its figure test.
- Freeze the PDF. After this, only typo fixes until it is posted.

## Considered and left out

- **Market-value weights.** NSE's free daily files do not include shares
  outstanding. Traded-value weights stay as the paper's size check.
- **Years before 2015.** The membership reconstruction starts in 2015.
- **Full US delisting coverage.** It needs paid CRSP data. The paper keeps its
  coverage bounds.
- **A test of the tradable "index inclusion" effect.** It is a different paper.

## What this plan does not change

The headline result, its plan and its checks stay as they are. New studies add
sections; they do not re-tune old ones.

## Status (24 Dec 2026): all five done, paper frozen

All five studies ran ahead of schedule:

| Study | Result | PR |
|---|---|---|
| 1. Rule-based rebuild | A plain top-500-by-traded-value rule shows 11.7 points against 10.4 for the real index on the same months: "the rule reproduces it". | 281 |
| 2. Who joins | New listings 2.0 and promotions 3.0 points of look-ahead: "both". Dropping recent listings leaves 10.5 points. | 282 |
| 3. Next 50 and Nifty 100 | 14.0 and 10.5 points. The Next 50 is the most overstated list measured. | 283 |
| 4. Replication package | A clean run reproduced all 244 India figures exactly. 30 of 40 US figures moved slightly, with no verdict changed. | 284 |
| 5. Read-through and freeze | Abstract, introduction (now six contributions), limitations and conclusion updated. Date line is January 2027. Paper page updated. | this PR |

**Frozen:** `planning/research/paper/main.pdf`, 14 pages, sha256
`1c5eb6dd53bf22309ea206cf31bc08aa9fb3e00d7414048e42a070cb28c00218` as built on
24 Dec 2026. Until it is posted on SSRN in the week of 11 Jan 2027 (D-0019),
only typo fixes are allowed. No new analysis and no changed numbers. Any change
gets a line here.
