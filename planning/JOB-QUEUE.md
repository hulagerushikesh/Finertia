# Job queue: switching it on

_30 Nov 2026. Code: `backend/jobs.py`, `backend/api/routes/jobs.py`. Phase 1
of [PRODUCT-PLAN.md](PRODUCT-PLAN.md)._

Validations and index scans now go through `POST /jobs/validate`,
`POST /jobs/portfolio-validate` and `POST /jobs/scan`; the page asks `GET /jobs/{id}` until the job
is done. Since 30 Dec, `POST /jobs/scorecard` (your rule's scorecard,
`backend/api/routes/scorecard.py`) is one job that runs a backtest, a validation and both
Nifty 50 scans; it holds one of the two places while it runs, costs one validation and one
run (recorded only when the card is done), and takes one `validate_limiter` token. Where the work runs is `JOB_QUEUE` on the service:

| `JOB_QUEUE` | Where a validation runs | Used by |
|---|---|---|
| `sync` (default) | In the request that started it, as before | Production until switched on |
| `thread` | A two-thread pool in the same process | Local runs, the end-to-end suite |
| `cloudtasks` | Cloud Tasks calls `POST /api/v1/internal/jobs/{id}` with an OIDC token the endpoint checks | Staging, then production |

Deploying this code changes nothing in production: `sync` gives the same
result in the same request.

## Switching it on (staging first, then production)

All free at this size (Cloud Tasks: first million operations a month free).
For production, replace `finertia-api-staging` with `finertia-api`.

```bash
P=momentbacktracking; R=us-central1
SA=finertia-api-runtime@$P.iam.gserviceaccount.com
gcloud services enable cloudtasks.googleapis.com --project $P
# Two validations at a time: the rest wait in the queue, not in a refused request.
gcloud tasks queues create finertia-jobs --location $R --project $P \
  --max-concurrent-dispatches 2 --max-dispatches-per-second 2 --max-attempts 3 --min-backoff 5s
gcloud tasks queues add-iam-policy-binding finertia-jobs --location $R --project $P \
  --member serviceAccount:$SA --role roles/cloudtasks.enqueuer
# The service signs the queue's callback token as itself.
gcloud iam service-accounts add-iam-policy-binding $SA --project $P \
  --member serviceAccount:$SA --role roles/iam.serviceAccountUser
# Finished jobs expire a day later.
gcloud firestore fields ttls update expiresAt --collection-group jobs --enable-ttl --project $P
URL=$(gcloud run services describe finertia-api-staging --region $R --project $P --format 'value(status.url)')
gcloud run services update finertia-api-staging --region $R --project $P --update-env-vars \
  "JOB_QUEUE=cloudtasks,JOB_QUEUE_PATH=projects/$P/locations/$R/queues/finertia-jobs,JOB_WORKER_URL=$URL,JOB_INVOKER_SA=$SA"
```

Staging and production should use separate queues if both are on at once
(`finertia-jobs-staging`), so one cannot run the other's jobs.

**Rollback:** `--update-env-vars JOB_QUEUE=sync` on the service. Jobs already
queued then fail their callback with a 403 and the queue gives up after three
tries; their owners see "taking far longer than it should" and try again.

## Status

- **Staging: on since 30 Nov** (`finertia-jobs-staging`, TTL on
  `jobs.expiresAt` in the `staging` database). Results in
  [LOAD-TEST.md](LOAD-TEST.md#validations-through-the-job-queue-on-staging-30-nov).
- **Production: on since 30 Nov** (`finertia-jobs`, revision
  `finertia-api-00027-jvs`, TTL on `jobs.expiresAt` in the default
  database). Checked with a test task through the production queue: Cloud
  Tasks' call was accepted (200) by the token check. Rollback:
  `JOB_QUEUE=sync` on `finertia-api`.

## What to measure after

Repeat the 28 Nov staging burst ([LOAD-TEST.md](LOAD-TEST.md)) with
validations: every request should get a job (202), none refused, and the
queue should drain two at a time.
