# Brief: compare two rules

_31 Dec 2026. For the author's approval. One PR, frontend only._

## The request
"go with compare two rules"

## Who it is for and why
Someone with two rules to judge, such as the slow and fast rules of course steps 5–6. Today a new run removes the previous card, so they copy figures by hand. Afterwards both cards sit side by side.

## What exists today
- The scorecard (PR 296, live): `RuleScorecard.jsx`, `DashboardPage.jsx`, `POST /jobs/scorecard`. Each card costs 1 validation and 1 run.
- One card is held, in browser memory (`lib/workspaceStore.js`); a new backtest clears it.
- [Course](https://finertia.hulage.in/learn/judge-a-trading-rule) steps 5–6; `planning/USER-LESSONS.md`.
- The 30 Dec brief left comparison out of scope. This adds it; no decision in `DECISIONS.md` changes.

## In scope
- **"Keep to compare"** on a finished card. Change the rule, run the backtest, press Scorecard: the two appear together. One card is kept at a time; it can be removed.
- **No new charge:** the kept card is shown again, not recalculated.
- **Same lines, same order**, each column headed by its rule in words. Keeping the same labels for "about this stock" and "across the Nifty 50".
- **Same stock, dates and settings.** If they differ, say which differs and show no comparison; the kept card stays.
- **Course step 6 and Lesson 6** gain one line on comparing the 200-day rule with the 2-day RSI rule.

## Out of scope
- Winner, score, ranking, "best", "better", differences or arrows; no number highlighted. The existing badge and check dots stay as they are on each card.
- Keeping cards after a page reload or sign-out; share links; more than two rules.
- Comparing two stocks, periods, portfolios or US stocks. Any backend change.

## Done means
On the live site, Reliance 2015–2024: the 200-day card (₹3.04 lakh, 74 trades, 12.4× headroom) beside the 2-day RSI card (₹0.94 lakh, 221 trades, 0.8×), with holding at ₹6.35 lakh in both. Readable at 390 px and 1280 px without sideways scrolling.

## Rules that apply
- No advice or forecast wording; the view says both cards describe the past and that neither rates a rule.
- Free; existing login and limits unchanged (10 validations, 100 runs a month).

## Open questions for the author
1. **What should it cost?** Recommended: reuse the kept card, so two rules cost 2 validations (one per card, as now) and nothing extra for comparing. Each backtest run first still counts as a run. The catch: a reload loses the kept card.
2. **Same stock and period only?** Recommended: yes, and same cost and sizing settings, so only the rule differs.
3. **Phone layout?** Recommended: one list of lines, with rule A then rule B stacked under each label; two columns on wider screens. Two columns at 390 px would squeeze the scan sentences.

## Author's answers
31 Dec 2026: "yes to all". All three recommendations stand.

## Acceptance checks

"Unit" = Vitest, API mocked. "E2E" = Playwright on the emulators. "Browser" = headless at 1280 px and 390 px. "Kept card" is the one saved by "Keep to compare" (rule A); "current card" is the scorecard of the run on screen (rule B).

### Keeping and removing
- **AC1** A finished current card has a button "Keep to compare". A waiting, running or failed card has none. _Unit._
- **AC2** Pressing it sends no request and changes no allowance figure. The card stays on screen once (not as two columns), marked as kept, with "Remove kept card". _Unit._
- **AC3** One card is kept at a time: while one is kept, no card offers "Keep to compare". After removal, a finished current card offers it again. _Unit._
- **AC4** While a card is kept and no comparison or mismatch view shows it, any result on screen carries one line naming its stock and rule in words, with "Remove kept card". This includes a US or portfolio result. _Unit._
- **AC5** "Remove kept card" works from that line, the comparison and the mismatch message. It leaves the current card as it is and sends no request. _Unit._

### Lifetime
- **AC6** The kept card survives: editing the rule, running a new backtest (the current card is still removed), switching single/portfolio mode, and leaving the page and returning. _Unit, one case each._
- **AC7** It also survives arriving by a History re-run (`location.state.params`) or a course link (URL parameters). _Unit, both._ The page ignores the stored workspace on a History re-run today, so the kept card must be read and saved apart from that.
- **AC8** It is held in memory only: nothing is written to `localStorage`, `sessionStorage` or the server. It is gone after a reload, after `clearWorkspace()` (sign-out) and for a different uid. _Unit._

### Same set-up
The comparison reads the request each card was made with (its `cfg`, the `ValidateRequest` body), not the live panel and not the result.
- **AC9** These must match: `ticker` (trimmed, upper case), `start`, `end`, `cost_model`, `sizing`, `stop_loss`, `take_profit` (missing, null and empty are the same "off"), `split_ratio`, `permutation_trials`, `rolling_folds` (missing equals the defaults 0.7, 500, 4). _Unit, table-driven, one field changed per case._
- **AC10** These must match only where they act: `transaction_cost` when `cost_model` is `flat`; `slippage_bps` when it is not; `trade_size_inr` when it is `auto` or `india`; `target_vol`, `vol_window`, `max_leverage` when `sizing` is `vol_target`; long-only or both sides (`longOnly(cfg)`) when both cards use a built-in strategy. A leftover value that does not act never blocks a comparison. _Unit, both directions._
- **AC11** These never block: `strategy`, `rule`, the `momentum_*`, `ma_window`, `macd_*` and `bb_*` parameters, and the client-only `mode`, `tickers`, `weighting`, `weight_window`, `max_weight`. _Unit._
- **AC12** On a mismatch there are no two columns. The current card shows alone, above it a message naming every differing setting in plain words with both values, for example "No comparison: the stock differs (kept RELIANCE.NS, this card TCS.NS). The kept card is still kept." No field names such as `cost_model` appear. _Unit, one and two differences._
- **AC13** After a mismatch, a matching finished card shows the comparison with the same kept card. _Unit._

### The comparison view
- **AC14** With a kept card and a matching finished current card from a later Scorecard press, both show together: each line label once, with rule A (kept) and rule B (current). No "Scorecard" press or request beyond the current card's own is needed. _Unit; E2E._
- **AC15** Lines and order are the single card's: Rule against holding, Validation checks, Earlier part → later part, Cost headroom, under "About RELIANCE.NS"; Today's Nifty 50, Members at the time, under "The rule across the Nifty 50". _Unit._
- **AC16** Each column is headed by its rule in words. For the two course rules: "Enter when Price is above SMA (200 days); exit when Price is below SMA (200 days)." and "Enter when RSI (2 days) is below 10; exit when RSI (2 days) is above 70." Indicator and operator names are those of `RuleBuilder.jsx`. _Unit._
- **AC17** The words also cover several conditions (joined "and" for `all`, "or" for `any`), a short direction (said in the heading), and built-in strategies (name and their own parameters). Two different rules never get a generic heading such as "Your rule". _Unit._
- **AC18** The view says: "These cards describe what each rule did on past prices. This is not a forecast and not advice, and it does not rate either rule." _Unit._
- **AC19** Outside that sentence, the view's text matches none of: better, worse, best, worst, winner, wins, score, grade, rank, higher, lower, difference, outperform, recommend (whole words, any case), and has no ▲ ▼ ↑ ↓. It shows no computed difference between A and B. _Unit._
- **AC20** A and B values have identical classes on every line, whichever figure is larger. Swapping the two results swaps the text only. The only colour that varies is the existing validation badge and check dots. _Unit._
- **AC21** Each column keeps its own skipped and unpriced note for the stored prices. _Unit._
- **AC22** The comparison view has no "See it on the Results tab" or "Open Scan" links (they would apply to rule B only). _Unit._

### In-flight and charging
- **AC23** While rule B is waiting or running, the kept card is not removed and the usual waiting text shows. The button stays disabled and a second click sends nothing. _Unit._
- **AC24** Leaving during B and returning resumes by job id: `resumeScorecard` once, `runScorecard` not again; the comparison appears when it finishes. _Unit._
- **AC25** A failed, incomplete or 404-on-resume job for B leaves the kept card in place, with today's error or button behaviour. Retry then compares against the same kept card. _Unit, each case._
- **AC26** One comparison is two `POST /jobs/scorecard` calls in all, one per card. Keep, remove, mismatch and showing the comparison call nothing; no `/jobs/validate` or `/jobs/scan`. _Unit; E2E._

### Course, figures, layout
- **AC27** Course step 6 and Lesson 6 each gain one line: to compare the 200-day rule with the 2-day RSI rule, press "Scorecard for this rule", then "Keep to compare", run the second rule and press Scorecard again; it uses one validation per card and is lost on a reload. No new figure is typed into the text. _Unit (`course.test.jsx`)._
- **AC28** Fed `courseFigures.json` (Reliance, 2015-01-01 to 2024-12-31), A shows ₹3.04 lakh, 74 trades, 12.4× headroom; B (`rsi_fast`) shows ₹0.94 lakh, 221 trades, 0.8×; holding reads ₹6.35 lakh in both. _Unit._
- **AC29** At 1280 px the two rules sit in two columns. At 390 px each label is followed by A then B, stacked, each value marked with which rule it is. _Browser; E2E._
- **AC30** At both widths: no horizontal page scroll and no text past the card's edge, including the headings, kept line and mismatch message. _E2E, as in `rule-scorecard.spec.mjs`._
- **AC31** All existing tests pass and `npm run build` passes. The diff touches no file under `backend/`, nor `openapi.json`, `api.gen.js` or `courseFigures.json`. _CI; diff review._
- **AC32** After the deploy, the two course set-ups on the live site give the AC28 figures and a readable comparison at both widths; a Yahoo revision is listed and explained. _QA, headless browser._

## Edge cases
- **Signed out:** no scorecard, so nothing to keep; sign-out drops the kept card (AC8).
- **Phone width:** AC29, AC30.
- **Failed or empty response, slow job:** AC23–AC25. After the 10-minute give-up the job may still be charged, as today.
- **Allowance used up:** the second card gets the existing 402 message; the kept card stays.
- **Missing price data:** B fails and A stays. Skipped rows differ per column (AC21). A scan line may rest on a different count of stocks in each.
- **Cost status:** `unprofitable` or `no_trades` in one column prints its existing sentence; no `NaN`. _Unit._
- **Unreadable earlier/later:** "not measured" in that column only.
- **Same rule kept and run again:** two identical columns are allowed; the user paid for the second card.
- **Very long rule** (8 conditions): the heading wraps (AC30).

## Conflicts
No clash with `DECISIONS.md`.
1. **The 2-day RSI card's validation and scan lines have no source.** `build_course_figures.py` builds `rsi_fast` with `scan: False, validate: False`, so `courseFigures.json` has only its total return (₹0.94 lakh), trades (221) and cost (breakeven 10 bps, 0.8×). Its checks, badge, earlier → later and both scan lines cannot be quoted or checked as figures. AC28 covers the sourced figures only; unit tests use made-up values for the rest, marked as such.
2. **No "rule in words" function exists** in the app. It has to be written (AC16, AC17).
3. **E2E allowance:** the switched-on API gives one free validation a month, and a comparison needs two. Recommended: the compare test answers the scorecard job routes with `page.route` fixtures (the real job is already covered by the current E2E). Raising the setting would change `free-validation.spec.mjs`.
4. **Cost to the user:** the full path is 2 validations and 4 runs (two backtests, two cards). Only comparing adds nothing.
5. **AC32 needs the author's production deploy** and a test account with 2 validations.
6. **The existing card test "one badge only"** stays true for a single card; the comparison has two badges and needs its own test.

## Touch list
- **Frontend (one group, little to split):** `components/RuleScorecard.jsx` and its test (Keep, Remove, two-column view); new `lib/ruleWords.js` and `lib/sameSetup.js` with tests; `pages/DashboardPage.jsx` and `DashboardPage.scorecard.test.jsx`; `lib/workspaceStore.js` if needed; `test/scorecardFixture.js` (a second, `rsi_fast` result); `pages/learn/course.jsx` and its test; `planning/USER-LESSONS.md`.
- **Can run in parallel:** the two `lib/` helpers with tests, and the course and lesson text. The E2E and browser checks come after.
- **Backend, data, research:** none.

## Team lead's rulings (31 Dec)
1. The BA's five unstated choices stand: no "Keep to compare" while one is kept; the kept card survives a mode switch, with a one-line kept notice; no Results/Scan links in the comparison; identical columns allowed; built-in vs own rule allowed, long-only matched only when both are built-in.
2. E2E: the new compare test answers the scorecard job routes with `page.route` fixtures (conflict 3). The real job stays covered by `rule-scorecard.spec.mjs`.
3. AC28 covers the sourced figures only; other 2-day RSI values in tests are made up and marked so (conflict 1).
4. AC32: frontend-only, so it goes live on merge. The live check needs a signed-in account with 2 validations; it is done when the author tries it, or noted as open.
