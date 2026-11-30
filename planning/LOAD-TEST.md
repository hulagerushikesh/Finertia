# Load test: one API process (Phase 0)

_27 Nov 2026. Script: `backend/scripts/load_test.py`. Re-run it after any change
to the engine, the statistics on the results card, or the response shape._

## How it was measured

- The real app (every route, middleware and the engine) runs in one uvicorn
  process, as one Cloud Run instance does.
- Auth and Firestore are the offline fakes. Prices are synthetic, 10 years per
  ticker, already in memory, so this is the **warm-cache ceiling**. Yahoo is
  never called: load-testing it would break its terms and measure Yahoo, not us.
- Requests are 10-year backtests across 8 tickers and 3 strategies, then
  validations.
- Machine: the author's Mac (Apple silicon, Python 3.12). One Cloud Run vCPU is
  slower, so treat these as an upper bound.

## Results (after the gzip change below)

| Scenario | In flight | Throughput | p50 | p95 |
|---|---|---|---|---|
| Backtest | 1 | 3.3 /s | 0.30 s | 0.32 s |
| Backtest | 5 | 4.3 /s | 1.18 s | 1.29 s |
| Backtest | 20 | 4.1 /s | 4.77 s | 5.44 s |
| Backtest | 40 | 4.0 /s | 9.76 s | 10.39 s |
| Validation | 1 | 2.5 /s | 0.43 s | 0.47 s |
| Validation | 4 | 2.6 /s | 1.42 s | 1.77 s |

No errors in any scenario.

## What it says

1. **One process tops out at about 4 backtests a second.** Past that, more
   concurrent requests only queue: latency grows in a straight line with the
   number in flight. The work is CPU-bound Python, so threads do not add
   throughput.
2. **Production queues up to 40 requests per instance** (`--concurrency 40`).
   At 40 in flight a user waits about 10 s here, and longer on one vCPU. With
   `--max-instances 2` the service tops out near 8 backtests a second.
3. **Where a backtest's CPU goes** (profiled, about 0.3 s each):
   - the bootstrap confidence intervals, about 0.13 s;
   - the Sharpe-difference test, about 0.11 s;
   - turning the result into JSON, about 0.03 s;
   - compressing it, which took 0.025 s and now takes 0.006 s after the change
     below.

   The engine itself is a small share.
4. **Validations are as cheap as a backtest on this data.** The 5–30 s seen in
   production in October was mostly price fetches and the database's distance
   from the server, which B1 removed. A queue for them is not urgent.

## Changes made from it

- **gzip level 9 → 6** (`main.py`). On a 10-year response this cuts the time
  from 25 ms to 6 ms, for 74 KB on the wire instead of 68 KB. Single-request
  p50 went from 0.34 s to 0.30 s.
- **Tried and dropped (27 Nov), then done differently (29 Nov):** a
  vectorised bootstrap index generator. The first attempt was no faster; the
  one now shipped (last block start by a running maximum, one gather) saves
  ~40 ms of a backtest on the laptop, from the same draws, tested equal to
  the recursion. Generating the random numbers themselves (~5 ms per 250
  resamples) is the floor.

## Result cache (added 27 Nov, `backend/result_cache.py`)

A backtest is deterministic, so a finished result is kept in the process and
served again for the same request on the same prices.

- **The key covers every request field and a hash of every close and date.**
  A revised price or a new day is therefore a new key, and nothing has to be
  invalidated by hand. A deploy starts the cache empty.
- **It holds the rendered JSON under a 64 MB budget** (`RESULT_CACHE_MB`,
  0 = off), dropping the least recently used results first.
- **Every run is still saved to History and counted** against the month, from
  the cache or not.

| Scenario | In flight | Throughput | p50 | p95 |
|---|---|---|---|---|
| New set-up every time (no hits) | 1 | 3.3 /s | 0.30 s | 0.34 s |
| New set-up every time (no hits) | 20 | 4.1 /s | 4.70 s | 5.36 s |
| 24 set-ups repeated | 5 | 29 /s | 0.02 s | 1.17 s |
| 24 set-ups repeated | 20 | 328 /s | 0.04 s | 0.19 s |
| 24 set-ups repeated | 40 | 247 /s | 0.10 s | 0.35 s |

**Hits serve about 60–80 times the throughput of misses.** New set-ups cost
the same as before: the cache helps only when a request repeats. The p95 at 5
in flight is the first run of each set-up, which still has to be computed.

## What would move the ceiling (in order)

1. ~~**A result cache**~~: done, see above. Next, **pre-compute** the example
   runs and the stock pages' set-ups after each deploy, so even their first
   request is a hit.
2. **Lower `--concurrency`** (about 8) so Cloud Run starts a second instance
   before queues grow. This is free while `--max-instances` stays at 2. Raising
   the maximum is a spending decision for later.
3. **Fewer bootstrap replicates, or computing them lazily** (for example when
   the confidence intervals are opened). That would be a product decision: the
   intervals are deliberately on every result.

## On staging, through the real network (28 Nov)

The numbers above are one process on a laptop with Firestore and Yahoo faked.
These are the same API on Cloud Run (`finertia-api-staging`: 1 vCPU, 512 MiB,
**one instance**), signed in as a no-email test account (`loadtest-staging`,
unlimited on staging only), with Firestore real and AAPL's prices already
cached. Ten requests at a time from one laptop in India; the per-user and
per-address limits were lifted for the test and put back after.

| Test | Requests | Per second | Median | 95th pct | Refused |
|---|---|---|---|---|---|
| Same 10-year AAPL set-up, repeated | 200 | **13.2** | 752 ms | 938 ms | 0 |
| 120 different set-ups (lookback × MA window) | 120 | **0.9** | 11.3 s | 12.7 s | 15 |

- **Repeats** come from the result cache; what is left is saving each run and
  counting it (Firestore: run write ~36 ms, limit check ~34 ms, profile ~18 ms
  at the median) plus the round trip from India to Iowa.
- **New set-ups** run the engine, its bootstrap and the regime tables, about
  one a second on one vCPU — a quarter of the laptop figure. Ten at once
  queue behind each other, hence 11 s; the 15 refusals are Cloud Run's own
  ("waited too long for an available instance"), because staging is capped
  at one instance. Production allows two.
- **Against the plan's Phase 1 gate** ("a burst of 20 backtests a second
  holds on staging"): repeats reach 13/s on one instance; new set-ups reach
  about 1/s. The gate is **not met**. The levers, in order: a second staging
  instance to measure scaling, the jobs queue (Cloud Tasks) so a burst waits
  in line instead of being refused, and moving the bootstrap off the request.

Found on the way: staging read user profiles from production's database
(fixed in the same PR, reads only).

## Same numbers, less CPU per new backtest (29 Nov)

Two changes that leave every number and every byte of the response as it was
(both tested for exact equality):

- **Bootstrap indices built for every bar at once** from the same random
  draws, in place of a loop over 2,500 bars. Used by the confidence
  intervals, the Sharpe-difference test and the whole-grid test in validation.
- **JSON render**: `json.dumps` takes the plain body directly and calls
  `jsonable_encoder` only for what it cannot encode, in place of walking all
  ~250,000 values through it first.

| Ten-year AAPL momentum backtest, new set-up each time | Before | After |
|---|---|---|
| Laptop, compute and render (median of 7) | 284 ms | 215 ms |
| Staging, 1 vCPU, server time (median of 16, one at a time) | 893 ms | 744 ms |

About 17% on Cloud Run. What is left is the two resampling blocks (1,000
resamples each for the intervals and the Sharpe test: ~90 and ~80 ms of the
laptop's 215) and the random numbers they need; neither can get much cheaper
without changing the numbers.

**Against the 20 a second gate:** one vCPU now does about 1.3 new backtests a
second; two instances about 2.7. Twenty a second of new set-ups needs either
far more CPU (a spending decision) or less work per request, which changes
what the page shows (fewer resamples, or intervals computed only when opened;
both the author's decision). Repeats are already served from the result
cache at 13 a second on one instance.

## Validations through the job queue, on staging (30 Nov)

Staging switched to `JOB_QUEUE=cloudtasks` (queue `finertia-jobs-staging`,
two at a time; [JOB-QUEUE.md](JOB-QUEUE.md)). Same one-instance service,
`loadtest-staging`, ten-year AAPL validations with different look-backs, all
fired at once from one laptop. The per-user and per-address limits were lifted
for the test and put back after.

| Burst | Queue | Accepted | Finished | Refused | Median until result | Whole burst |
|---|---|---|---|---|---|---|
| 12 | on | 12 | 12 | 0 | 23.9 s | 36.8 s |
| 20 | on | 20 | 20 | 0 | 29.1 s | 43.4 s |
| 20 | off (`sync`, as production is today) | 0 | 0 | **20** | — | 23.8 s |

- **With the queue every validation was accepted at once and finished**,
  about two at a time; the page showed "Waiting in line" for most of them.
- **Without it, twenty at once ran the instance out of memory** (Cloud Run:
  "Memory limit of 512 MiB exceeded with 552 MiB used") and every request
  failed with a 503. Production has the same memory and allows 40 requests
  per instance, so a burst like this would do the same there today.

## Scans through the job queue, on staging (30 Nov)

Same set-up as the validation burst above: one-instance staging, queue
`finertia-jobs-staging` (two at a time), ten-year momentum scans with
different look-backs fired at once; the scan and per-address limits lifted
for the test and put back after.

| Burst | Queue | Accepted | Finished | Refused | Median until result | Whole burst |
|---|---|---|---|---|---|---|
| 20 × Nifty 50 | on | 20 | 20 | 0 | 10.3 s | 16.7 s |
| 10 × S&P 500 | on | 10 | 10 | 0 | 33.6 s | 55.3 s |
| 20 × Nifty 50 | off (`sync`) | 20 | 20 | 0 | 26.5 s | 26.6 s |
| 10 × S&P 500 | off (`sync`) | 7 | 7 | **3** (429) | 28.2 s | 49.3 s |

- **With the queue nothing was refused**, and every request was answered
  within 1.6 s with its job; the page then waits in line.
- **Without it, small scans still finished** (each request simply held open
  for ~26 s), **but three of ten S&P 500 scans were turned away.**
- Scans are lighter on memory than validations: no instance ran out of
  memory in either mode.
