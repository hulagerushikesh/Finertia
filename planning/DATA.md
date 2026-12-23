# Phase 1: the nightly price load, and staging

Written 27 Nov 2026, when the author chose both as the next build. Part of
[PRODUCT-PLAN.md](PRODUCT-PLAN.md) section 5, Phase 1 and Phase 0.

## Why

Every price today is fetched from Yahoo the first time someone asks for it,
then cached in Firestore for six hours. That puts Yahoo, the least reliable
part of the system, in the path of users' requests, and it means an index
scan (Phase 2) would make hundreds of Yahoo calls on one click. The plan's
gate for this phase: **no request for a tracked ticker calls Yahoo.**

## What is tracked

`backend/universes/`: one JSON file per index, each naming its source and
date, refreshed by hand when membership changes (a few times a year).

| List | Count | Source |
|---|---|---|
| S&P 500 | 503 | Wikipedia, List of S&P 500 companies |
| Nasdaq-100 | 101 | Nasdaq's published list |
| Nifty 50 | 50 | the list the Nifty studies use |
| Nifty Next 50 | 50 | members today in the same reconstruction as the history lists (checked exact against the official list of 30 Sep 2026); until 23 Dec 2026 a Wikipedia copy that had missed the 30 Sep changes |
| Nifty 50, members since 2015 | 83 priced of 87 | the working paper's membership history (`scripts/index_history.py`); each company carries its membership dates, and the four Yahoo cannot price (merged or delisted, e.g. HDFC Ltd.) are listed but not loaded |
| Nifty Next 50, members since 2015 | 144 priced of 151 | the same, from the reconstruction's Nifty Next 50 history; seven unpriced (e.g. Piramal Enterprises, MindTree) |
| **All, without overlaps** | **700** | |

The point-in-time lists let the Scan test each company only while it was in
the Nifty 50 or Nifty Next 50 (one row per membership spell). Scans on the other lists use
today's members and say so on the page, with the size of that shortcut from
the paper.

## Design

- **Storage stays Firestore** (`prices/<ticker>_<year>`, the existing L2 in
  `data.py`), not Parquet files as the plan first said. It is already in
  production, already read by every request, and fits in the free tier:
  618 tickers × 22 years × ~15 kB ≈ 200 MB of the 1 GB allowance. A second
  store would mean two copies of the truth. Revisit only if the index scan
  needs columnar reads across hundreds of tickers at once.
- **One job, once a day:** `python -m nightly_prices` as a Cloud Run job,
  started by Cloud Scheduler at 22:30 UTC Monday to Friday, after the US
  close (India closed twelve hours earlier). Same image as the API.
- **Same rule as on request:** each ticker's whole history (2005 onwards,
  plus any older year someone has asked for) is downloaded once and
  rewritten under one batch id, so adjusted prices are never stitched across
  two downloads.
- **Checks before writing:** missing or non-positive closes, dates out of
  order → not written, yesterday's copy stays. Daily moves over 50%, gaps
  longer than seven weekdays, a last bar more than five weekdays old →
  written, listed as warnings.
- **Gentle on Yahoo:** one ticker at a time, one second apart, two retries
  with backoff. That is 618 downloads a day however many people use the
  site, where today every first request per ticker per six hours is one.
- **A summary per run** in `price_loads/<date>`: written, failed, warnings,
  duration.
- **Evening alerts after a full load** (`backend/alerts.py`, 30 Nov): each
  active alert runs its saved rule on its watchlist from the store just
  written, saves what changed on the alert, and, once SMTP is set on the job
  (`ALERT_SMTP_URL`, `ALERT_FROM`), emails each user once. A failure there
  never fails the load. About 50 reads per alert a night.
- **The author's daily report** (`backend/digest.py`, 2 Dec): after the
  alerts, one email to `DIGEST_TO` (support@hulage.in). The subject says "OK"
  or "needs a look". The body covers the load (updated, failed, minutes), the
  alerts (active, changes, emails), and, since the last report (Monday's
  covers the weekend), sign-ups, active members, saved runs and queued jobs
  (admins left out) and the ERROR lines the API and the job logged, read
  through the Logging API (the runtime account needs `roles/logging.viewer`). Counts only; no member is named. It
  never fails the load, and `DIGEST=off` turns it off. A morning with no
  report means the job did not run.
- **Serving:** with `NIGHTLY_PRICES=on` on the API, a tracked ticker's
  current year is served from Firestore for 30 hours instead of 6. Off by
  default, switched on once the job has run cleanly.

### Free-tier budget per night

| Resource | Use | Free allowance |
|---|---|---|
| Firestore writes | ~13,600 (618 × 22 docs) | 20,000 a day |
| Firestore reads | ~13,600 (listing cached years) | 50,000 a day |
| Cloud Run job | ~20 min of 1 vCPU, 1 GiB | 180,000 vCPU-s and 360,000 GiB-s a month, shared with the API |
| Cloud Scheduler | 1 job | 3 jobs |

Writes are the tight one. If the list grows past ~800 tickers, write only
the years whose bars changed (a dividend changes every year's adjusted close,
so this needs care) before adding more.

## Terms

The legal checklist (PRODUCT-PLAN section 6) says personal, non-commercial
use of Yahoo data and **no bulk download of raw prices offered to users**.
This load keeps prices inside our own cache to compute results; it does not
offer raw prices to anyone, and it replaces many on-demand calls with one
daily call per ticker. It is still more automated use of Yahoo than today,
so it stays paced and small, and it stops if Yahoo objects.

## Slices

1. **Loader, checks, universe, tests** — this PR. Dry run by hand on 27 Nov
   on all 618 tickers: **618 checked, 0 failed, 57 warned** (all of them a
   daily move over 50%, e.g. crash days, spin-offs and old splits — worth a
   look one day, not a reason to block), **17 minutes**.
2. **The job and the schedule** (needs the author's "deploy"): deploy the
   job from the same image in `deploy.yml`, create the Scheduler trigger,
   run it once by hand, read the summary, then switch `NIGHTLY_PRICES=on`.
3. **Visible status:** the last run's summary on the admin page and in
   `release-check.sh`.

## Staging (Phase 0)

A second API that matches production, for trying a change before users see
it. Agreed by the author on 27 Nov.

- **Service** `finertia-api-staging`, us-central1, min 0, max 1 instance.
  Deployed automatically on every push to `main` that touches `backend/`;
  production stays a manual "deploy".
- **Its own data:** a separate Firestore database named `staging` in the
  same project, chosen by a `FIRESTORE_DATABASE` setting. Runs, users'
  usage counts and the price cache never mix with production. Sign-in is the
  same Firebase project, so the same accounts work in both.
- **Cost:** only one Firestore database per project gets the free tier, so
  `staging` is billed at list price. At staging's traffic that is cents a
  month (₹0–10); the service itself is inside Cloud Run's free tier.
- **Front end:** Vercel preview builds point at staging instead of
  production. That needs one setting in the Vercel project (an environment
  variable for Preview), which is the author's part.
- **Gate (from the plan):** staging deploys automatically and the load test
  reports real numbers against it.

### Staging, as built (27 Nov)

- Service `finertia-api-staging` (https://finertia-api-staging-818037622374.us-central1.run.app),
  deployed by `.github/workflows/staging.yml` on every backend push to
  `main`; first deployed by hand from the PR branch.
- Firestore database `staging` (nam5, like production) with production's four
  `runs` indexes. Checked: a share card on staging cached KO's prices in
  `staging`, not in `(default)`.
- `/api/health` says `"environment": "staging"`; preview origins pass CORS,
  other origins do not.
- First numbers: 150 requests to the public share route, 10 at a time:
  34 a second, median 282 ms, 95th percentile 339 ms — and 32 refused by the
  per-address limit, which is working as intended. A proper load test needs
  signed-in backtests against staging with a test account; that is the next
  step for the gate.
- Still to do by the author: in Vercel, set `VITE_API_BASE_URL` for
  **Preview** only to the staging URL. Email sign-in works on preview
  addresses; Google sign-in needs each preview address added to Firebase's
  authorised domains, so use email there.

## Index scan (Phase 2), first numbers on staging (27 Nov)

Staging's own price store was filled for the three scannable indexes with
the nightly loader run by hand (201 tickers, 0 failed). The scan API
(#231) was deployed to staging by hand and called as the test account,
momentum, 2016–2026:

| Index | Server time, first scan | Server time, repeat | Ran | Skipped |
|---|---|---|---|---|
| Nasdaq-100 | 8.4 s (15.5 s with a cold start) | 2.7 s | 99 | 2 (HONA, SPCX: listed in 2026, no bars in range) |
| Nifty 50 | 5.4 s | — | 50 | 0 |

The first scan's time is mostly reading prices from Firestore (sixteen at a
time); a repeat reads them from the instance's memory and is the engine
alone (~2.5 s for 99 stocks). Momentum's result on both: no stock beat
holding (0 of 99 against ~5 expected by chance; 0 of 50 against 2.5).

Firestore reads per first scan: about one per stock per year (~1,000 for
Nasdaq-100 over ten years), so the free 50,000 a day allows ~50 cold
scans of that size a day before repeats are served from memory.

### The S&P 500 in the scan (28 Nov)

503 stocks is ~5,000 Firestore documents per first scan (ten years). Read one
ticker at a time that took 38 s from a laptop; batched (250 documents per
request, eight requests at once) and asking for the close column only, it
takes 14 s from the same laptop, and less from Cloud Run next to the
database. The engine then needs ~8 s on a laptop for 499 stocks. The scan
keeps its own close-only cache (~30 MB for three S&P scans) so it never
evicts the frames backtests use, and a repeat scan reads nothing.

Momentum, 2016–2026, on the S&P 500: 0 of 499 beat holding, against ~25
expected by chance; 4 skipped (listed too recently for the range).

Reads budget: a first S&P 500 scan costs ~5,000 of the 50,000 free reads a
day; repeats on the same instance cost none.

### Close bundles and a lighter scan (28 Nov)

Production logs put a first S&P 500 scan at 37 s: 15 s reading prices and
16 s of engine. Both halves were waste rather than work.

- **Engine.** Each stock drew one bootstrap resample the scan never read
  (it reports the HAC p-value). That was three quarters of each stock's
  time; `sharpe_difference_test(..., bootstrap=False)` now skips it and
  returns the same HAC figures (tested equal to the full test's).
- **Prices.** The read was CPU, not network: ~5,500 year documents and
  ~2.7 million list values for the client library to decode. Every write
  of a ticker's year documents now also writes `price_bundles/<TICKER>` in
  the same commit: the closes and dates of that write as two byte strings,
  plus its batch, provider and the years it covers. A write that is not one
  batch deletes the bundle. So a bundle only ever claims the years whose
  documents hold exactly its closes, and the year documents' rule (two
  downloads never meet) holds unchanged. The scan uses a bundle only when
  it covers every year asked for and comes from the current provider, and
  reads the year documents for everything else.

Staging, momentum 2016–2026, 499 of 503 stocks run, the same counts before
and after:

| | Before | After |
|---|---|---|
| First S&P 500 scan, server time | 30.9 s | 4.2 s (0.6 s prices, 2.7 s engine) |
| Repeat on the same instance | 13.1 s | 2.8 s |
| Firestore reads, first scan | ~5,500 | ~500 |

Bundles appear as the nightly job rewrites each ticker, so production gets
them on the first nightly run after the deploy; until then the scan reads
the year documents as before, with only the engine saving. The nightly job
writes one more document per ticker (~620 a day, inside the free 20,000).
No Firestore rule change: `price_bundles` matches no rule, so clients are
denied by default, and the API reads it through the Admin SDK.

Not done, and now not needed for this size: a background worker with
progress for scans. At ~4 s for the largest index the request finishes
well inside any timeout; revisit only if scans grow (more indexes, or
validation per stock).
