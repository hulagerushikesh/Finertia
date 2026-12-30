# Brief: your rule's scorecard

_30 Dec 2026. For the author's approval. One PR, a day or two._

## The request
The author answered **"both"** to this proposal:

> "App: 'your rule's scorecard' in Finertia. In Lesson 5 you filled four lines by hand — compared with holding, Validation checks passed, today's list, members at the time. One button would fill the same card for any rule and stock, plus the cost headroom. It needs a backend, a frontend and a data part, so it's a real multi-part test for the team, and it gives a recruiter something to try in a minute."

## Who it is for and why
Anyone signed in who has a rule to judge: the author, a course reader at step 5, a recruiter. Today that takes four runs over two pages and copying numbers by hand. Afterwards one click puts them on one card.

## What exists today
- Lesson 5 table in `planning/USER-LESSONS.md`; course step 5 (`data-testid="scorecard"`, `frontend/src/pages/learn/course.jsx`).
- Workspace results have return against holding and Cost tolerance (`CostSensitivity.jsx`); the Validation tab has `VerdictCard.jsx`; `TrustChecklist.jsx` asks these questions.
- `ScanPage.jsx` runs today's list and members at the time, with the luck count.
- `backend/scripts/build_course_figures.py` already computes the whole card offline. Validations and scans already run through the job queue (`backend/jobs.py`), two at a time.

## In scope
- **Button** "Scorecard for this rule" on the workspace, beside "Scan an index with this set-up". The card opens there.
- **Backend:** one queued job that runs the backtest, validation and both Nifty 50 scans, using the existing functions. A failed job takes nothing from the allowance.
- **Lines:** rule against holding (₹1 lakh became, trades); Validation checks passed; earlier → later part; today's Nifty 50 and members at the time (beat holding, luck count, unpriced members); cost headroom.
- **Labels:** the first, second, third and last lines are about *this stock*. The two scan lines are about the *rule across the list*.
- **Data:** the card's logic moves out of the course script into one shared backend module, so course and app cannot disagree. A test holds its check count equal to `VerdictCard`'s.
- Each line links to the full result behind it. Course step 5 points to the button.

## Out of scope
- Shareable card link or image, saving cards, side-by-side comparison of rules.
- An overall score, grade, pass/fail or "best".
- Portfolios, watchlists, other indices, non-Indian stocks. Signed-out use.

## Done means
On the live site, Reliance 2015–2024 with the 200-day rule, one click shows the Lesson 5 column (₹3.04 lakh against ₹6.35 lakh; 1 of 5; +205.6% → −0.7%; 1 of 50; 0 of 70; 12.4× headroom). A price revision by Yahoo may move a figure slightly.

## Cost per click and time
- ₹0 expected. The work is one validation (hundreds of backtests) plus about 130 stock runs.
- **Time is not measured.** My estimate is under a minute. A 30 Nov staging test had 20 queued Nifty 50 scans at a median of 10.3 s each; members at the time is larger. Time it on staging before the merge. Over 90 s: stop and rethink.
- While one card runs it holds one of the two queue places, so others wait longer.

## Rules that apply
- No advice or forecast wording; the card says it describes the past. No ranking of rules.
- Free; existing login only. Fair-use limits stay as they are (10 validations, 100 runs a month).
- Scans use the nightly price copy only; no prices or index lists committed.
- No decision in `DECISIONS.md` changes.

## Open questions for the author
1. **Which stocks get the button?** Recommended: any Indian stock, single-stock mode. The scan lines always say "Nifty 50", including when the stock is not in it. US stocks have no members-at-the-time list, so leave them out for now.
2. **What does one click cost the user?** Recommended: 1 of the 10 validations and 1 of the 100 runs, stated beside the button. Running the four by hand costs 1 validation and 3 runs.
3. **How does a recruiter try it?** It needs sign-in, so "in a minute" includes making an account. Recommended: signed-in only, no share link in this PR; the public course table stays the no-account view. A public frozen example card can follow if wanted.

## Author's answers (30 Dec 2026)

"yes to all": every recommendation accepted.
1. Any Indian stock, single-stock mode only; the scan lines are labelled as describing the rule across the Nifty 50. No US stocks in this PR.
2. One click costs 1 of 10 validations (and counts as one job, not two scans), stated beside the button.
3. Signed-in only, no share link in this PR; the course's scorecard table stays the no-account view.

## API contract

Backend and frontend build against this at the same time. Change it only through the Team lead.

### Submit and poll
- **Submit:** `POST /api/v1/jobs/scorecard` (also under `/api`, like every route). Signed in (`Authorization: Bearer`). Answers **202** with the job, as `POST /jobs/validate` does.
- **Poll:** the existing `GET /api/v1/jobs/{id}`. Job view: `{id, kind: "scorecard", status: "queued"|"running"|"done"|"failed", createdAt, startedAt, finishedAt, result?, error?, error_status?}`.
- **Names:** Python operation `start_scorecard`, job kind `scorecard`, generated client `startScorecard` (`api.gen.js`), wrapper in `frontend/src/api.js`: `runScorecard(params, onStatus)`, built on `runJob` like `validateStrategy`. The page shows "Waiting in line" while `onStatus` says `queued`.

### Request body
`ValidateRequest` (`backend/schemas.py`), unchanged: the workspace's `params` for the run on screen (`ranParams`), not the live panel. Extra keys such as `mode` are ignored, as for validation. No universe field: the server always scans `nifty50` and `nifty50_history`, building each scan from the same fields (strategy, rule, dates, costs, sides, risk settings).

### Finished `result`
Returns are fractions (2.0375 = +203.75%). Costs are fractions per side (0.001312 = 13 bps).

```
{
  "ticker": string, "start": "YYYY-MM-DD", "end": "YYYY-MM-DD",
  "strategy": string, "rule": object | null,
  "holding": { "rule_total_return": number, "holding_total_return": number, "trades": integer },
  "verdict": {
    "passed": integer, "counted": integer,
    "badge": "Holds up" | "Mixed" | "Not proven" | "Nothing to judge",
    "checks": { "<check name as VerdictCard shows it>": "gain" | "warn" | "loss" | "faint" },
    "earlier": number | null, "later": number | null
  },
  "today":   ScanLine,      // nifty50
  "members": ScanLine,      // nifty50_history
  "cost": { "assumed": number, "breakeven": number | null, "headroom": number | null,
            "status": "measured" | "unprofitable" | "no_trades" },
  "detail": {
    "validation": <the body POST /validate returns>,
    "today":      <the body POST /scan returns for nifty50>,
    "members":    <the body POST /scan returns for nifty50_history>
  },
  "duration_ms": integer,
  "free_validations_remaining": integer     // only when a free slot was taken, as for validation
}

ScanLine = { "universe": string, "universe_title": string, "universe_as_of": string,
             "beats_holding": integer, "tested_against_holding": integer,
             "ran": integer, "skipped": integer, "unpriced": integer,
             "expected_by_chance": number, "survives_correction": integer }
```

- The card prints "`beats_holding` of `tested_against_holding`", as the course table does. `ran` is a different number (members: 74 ran, 70 tested).
- `ran`, `skipped` and `tested_against_holding` count rows. In the members scan a row is one membership spell. `unpriced` is the length of the scan's `unpriced` list and is included in `skipped`.
- `breakeven` is 0 and `headroom` null when `unprofitable`; both null when `no_trades`.
- `detail` exists so each line can open its full result without another run or charge.

### Errors
Refused at submit (HTTP status, `detail` message, **no job and nothing charged**):

| Status | When | Message |
|---|---|---|
| 401 | no or bad token | existing |
| 403 | suspended account | existing |
| 422 | body fails `ValidateRequest` | existing |
| 400 | ticker does not end `.NS` or `.BO` (`fees.INDIAN_SUFFIXES`) | "The scorecard is for Indian stocks only (symbols ending .NS or .BO)." |
| 402 | 10 validations used, or validation switched off | existing |
| 402 | 100 runs used | existing |
| 409 | another validation is taking a slot | existing |
| 429 | rate limit, with `Retry-After` | existing |
| 503 | queue will not take the job (slot given back) | existing |

Failures while running arrive on the job (`status: "failed"`, `error`, `error_status`): 400 bad ticker or too little history, 503 price data unavailable or "No stored prices for this index and range yet.", 500 anything else. A failed job gives the validation slot back and records no run. A failed scan fails the whole job; there is no partial card.

### Allowance and rate limit
- **Admission, in this order:** `inject_user(limit=(validate_limiter, "validation runs", 1))`, `check_validation_allowed`, the Indian-ticker check, `enforce_quota`, `take_validation_slot` last.
- **One click is one validation and one run.** Call `core.record_run` exactly once, only on success (the job's `ON_DONE`), for free and unlimited accounts alike. Validation today records no run, so this is new; the two scans must not record their own.
- **`scan_limiter` is not charged.** The click costs one token of `validate_limiter` (5 a minute) and nothing else.
- **Queue:** one job, holding one of the two places.

## Acceptance checks

"Unit" = pytest on fakes or Vitest. "E2E" = Playwright on the emulators. "Browser" = headless at 1280 px and 390 px. Reference figures are from `frontend/src/lib/courseFigures.json`, rule `sma200`, Reliance, 2015-01-01 to 2024-12-31.

### Button and card
- **AC1** A single-stock result for a `.NS` or `.BO` ticker shows a button "Scorecard for this rule" beside "Scan an index with this set-up", for own rules and built-in strategies. _Unit._
- **AC2** No button for a US ticker or a portfolio result. _Unit._
- **AC3** Beside the button, before clicking: "Uses 1 validation and 1 run." _Unit._
- **AC4** One click sends exactly one POST, to `/api/v1/jobs/scorecard`, with the parameters of the result on screen even if the panel was edited since. No `/jobs/validate` or `/jobs/scan` request is sent. _Unit; E2E._
- **AC5** While queued the card says it is waiting in line; while running it says it is working; the button is disabled and a second click sends nothing. _Unit._
- **AC6** The card opens on the workspace with these lines: rule against holding (₹1 lakh became, both sides, and trades); validation checks "N of M" with badge; earlier → later part; today's Nifty 50; members at the time; cost headroom. _Unit._
- **AC7** Each scan line shows "beat holding on X of Y" (Y = `tested_against_holding`), the luck count, how many survive correction, and, when above 0, how many could not be priced. _Unit._
- **AC8** The holding, validation, earlier → later and cost lines are labelled as about this stock; the scan lines as about the rule across the Nifty 50, including when the stock is not in it. _Unit._
- **AC9** The card says it describes the past and is not a forecast or advice. It has no score, grade, "best" or overall pass/fail beyond the existing validation badge. _Unit._
- **AC10** `unprofitable` shows that the rule loses before costs, `no_trades` that it never trades; neither prints a headroom number. _Unit, both cases._
- **AC11** Running a new backtest or switching mode removes the old card; leaving the page and returning keeps the current one. A result arriving after a newer run is not shown on it. _Unit._

### Links to the full results (no further charge)
- **AC12** The holding and cost lines lead to the Results tab. _Unit._
- **AC13** The validation and earlier → later lines open the Validation tab showing `detail.validation`, with no new request. _Unit; E2E._
- **AC14** Each scan line opens `/scan` showing that scan from `detail`, with the matching index selected and no new request. _Unit; E2E._
- **AC15** Course step 5 (next to `data-testid="scorecard"`) says the workspace button fills this card and links there; Lesson 5 in `USER-LESSONS.md` says the same. _Unit (`course.test.jsx`)._

### Backend
- **AC16** A successful job in sync mode and in thread mode returns every field in the contract with the stated types. _Unit._
- **AC17** `detail.validation`, `detail.today` and `detail.members` equal what `/validate` and `/scan` return for the same inputs, apart from `duration_ms`, `data_source` and the allowance field. _Unit._
- **AC18** One successful job: `validationsThisPeriod` +1, `runsThisPeriod` +1 (not 2 or 3), `totalRuns` +1, and today is in `activeDays`. _Unit._
- **AC19** A job that fails in the validation, in either scan, or with no stored prices gives the slot back and leaves `runsThisPeriod` unchanged. _Unit, one case each._
- **AC20** Each refusal in the error table returns its status, creates no job and changes no counter; the US-ticker case (`AAPL`) returns 400 with the message above. _Unit._
- **AC21** One submit takes one `validate_limiter` token and none from `scan_limiter`; the sixth within a minute gets 429 with `Retry-After`. _Unit._
- **AC22** The result stored for a 10-year request is under `jobs.MAX_RESULT_BYTES` (900,000); the PR states the measured size. _Script run, recorded in the PR._
- **AC23** The scans read the stored price copy only and never call the price provider; no price or index-list file is added to the repository. _Unit; diff review._

### One card logic
- **AC24** `verdict_card`, the cost block and the scan-row building (including members-at-the-time spells) live in one backend module, `backend/scorecard.py`, used by both `build_course_figures.py` and the new route; neither keeps its own copy. `POST /scan` uses the same row building. _Unit; diff review._
- **AC25** A shared set of validation payloads gives the same passed, counted, badge and check tones in the Python function and in `VerdictCard.jsx`, covering: a rule; a built-in strategy with all six checks, including "Overfit odds"; an inconclusive check; and zero counted checks ("Nothing to judge"). _Unit: pytest and Vitest read one fixture file._
- **AC26** The moved pieces are unit-tested with synthetic prices: a rule with 5 checks, a spell-limited member, an unpriced member, each cost status. Running `build_course_figures.py --check` is **not** required (it needs local prices). `courseFigures.json` is unchanged in the diff. _Unit._
- **AC27** All existing tests pass, and `python -m api_contract check` passes with the regenerated `openapi.json` and `api.gen.js`; `compat` reports no break. _CI._

### Figures, layout, time
- **AC28** Fed the reference figures, the card reads: rule ₹3.04 lakh against holding ₹6.35 lakh, 74 trades; 1 of 5, Not proven; +205.6% → −0.7%; today 1 of 50 (luck 2.5); members 0 of 70 (luck 3.5); 12.4× headroom. _Unit._
- **AC29** On the deployed site with a test account, the same set-up gives those figures (a Yahoo revision or a difference in which members the store can price may move them; any difference is listed and explained). _QA, headless browser._
- **AC30** At 390 px and 1280 px the button, its cost note and the card have no horizontal page scroll or clipped text. _Browser._
- **AC31** An E2E test runs the card from click to finished result on seeded synthetic prices for one Indian stock and both Nifty 50 lists. _E2E._
- **AC32** The PR records the wall-clock time of one scorecard run for Reliance 2015–2024 with cached prices: machine, cold and warm, and `duration_ms`. Over 90 s: stop and report to the Team lead. _Local timing._
- **AC33** After merge, the Team lead times one queued run on staging (submit to `done`) and records it in the PR. `staging.yml` deploys automatically on a push to `main` touching `backend/**`, after tests pass. If staging lacks the stored prices, record that instead of a time. _Team lead._

## Edge cases
- **Signed out:** the workspace already needs sign-in; the POST returns 401 (AC20). The public course table stays the no-account view.
- **Phone width:** AC30.
- **Empty or failed response:** the card shows the server's message and a way to retry; a 402 shows the allowance message. No half-filled card and no `NaN` or `undefined` on screen. _Unit._
- **Slow job:** `runJob` gives up after 10 minutes with its existing message. The job may still finish and be charged, as for validation today.
- **Missing price data:** no prices for the stock fails the job (400 or 503); individual unpriced index members are counted and shown; no stored prices for a whole list fails the job with 503. Nothing is charged for a failed job.
- **Too little history** for the indicator: job fails with 400, nothing charged.
- **Stock listed after the start date:** the card covers the days that exist, as a backtest does.
- **Saved or shared workspace state** from before this change has no scorecard and must still load. _Unit._

## Conflicts
No clash with `DECISIONS.md`. The rest:
1. **"0 of 70" is not out of `ran`.** It is out of `tested_against_holding`; 74 rows ran. The contract carries both.
2. **The script's card is not the same as `VerdictCard` today.** `verdict_card` has no "Overfit odds" check, uses only the own-rule check names, and says "Not proven" where the page says "Nothing to judge". It must be completed when moved (AC25), or built-in strategies would disagree.
3. **"Time it on staging before the merge"** (brief) does not fit automatic staging, which deploys from `main`. Planned instead: local timing before merge (AC32), staging after (AC33). `staging.yml` also allows a manual run on a branch, if the Team lead wants the original order.
4. **"Each line links to the full result"** would mean re-running and paying again unless the result carries it. Solved by `detail` and a `/scan` page that accepts a ready result.
5. **The app scans stored prices; the course script can download from Yahoo.** The two can price a different set of members, so figures may differ for that reason too.
6. **"On the live site"** needs a production deploy, which is the author's manual step. AC29 cannot close before it, and needs a test account.

## Touch list
- **A. Backend and data (parallel with B):** new `backend/scorecard.py`; new or extended route (`backend/api/routes/scorecard.py`, added to `ROUTERS` in `backend/main.py`); `api/routes/scans.py` (row building shared, computing separated from `record_run`); `scripts/build_course_figures.py`; `scripts/seed_e2e.py` (Indian stock and both Nifty 50 lists, synthetic); tests and the shared verdict fixture; **generated** `frontend/openapi.json` and `frontend/src/api.gen.js`; `planning/JOB-QUEUE.md` (new job route).
- **B. Frontend (parallel with A):** `frontend/src/api.js`, `pages/DashboardPage.jsx`, a new scorecard component and its tests (mock `runScorecard`), `pages/ScanPage.jsx` (accept a ready result), `pages/learn/course.jsx` and its test, `utils`/`lib/workspaceStore.js` if needed, `planning/USER-LESSONS.md`. B does not edit the generated files; its `npm run build` passes only once A's client is merged.
- **C. After A and B merge (not parallel):** Vitest half of AC25, E2E (AC31), build, browser checks, timing.
- **Research:** none.

## Team lead's rulings on the conflicts (30 Dec 2026)

1. Carry both `ran` and `tested_against_holding`; the card's "x of y" uses `tested_against_holding`, as the Scan page does.
2. The shared verdict-card module mirrors `VerdictCard.jsx` in full (including "Overfit odds" and "Nothing to judge"). `build_course_figures.py` uses it; regenerate `courseFigures.json` locally and report any changed course figure to the team lead before committing it.
3. Local timing before merge (AC32); staging timing after merge to main (AC33). Not a blocker if staging lacks stored prices; report it.
4. **Cut from scope:** no `detail` block and no change to `/scan`. The card shows its lines; the existing "open in workspace / Scan" routes are enough. Drop any check that depends on it: **AC13, AC14 and AC17 are dropped**, and the `detail` block is removed from the contract.
5. The card states that the scans use stored prices (and how many were skipped); no new handling.
6. AC on the live site is checked after the author's deploy.
