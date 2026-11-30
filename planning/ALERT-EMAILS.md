# Alert emails: switching them on

_30 Nov 2026. Code: `backend/alerts.py` (sending), `backend/api/routes/alerts.py`
(`ALERT_EMAILS`, which tells the Scan page that emails go out). Phase 1 of
[PRODUCT-PLAN.md](PRODUCT-PLAN.md)._

Alerts already run every evening after the nightly price load, and their
results show on the Scan page. Until this is done, nothing is emailed.

## The choice

- **Provider: Resend, free plan.** It allows 3,000 emails a month and 100 a
  day, and costs ₹0. It sends over plain SMTP, so the code needs no change
  and any other provider can replace it later. Resend sets up its DNS records
  on Cloudflare itself, which is where `hulage.in` is.
- **Sending address: `Finertia <alerts@hulage.in>`.** Replies go to
  `support@hulage.in` (`ALERT_REPLY_TO`), which already forwards to the
  author. `alerts@` itself receives nothing.
- **Daily cap: 90 emails a run** (`ALERT_MAX_EMAILS`), under the free 100 a
  day. A member over the cap still sees the result on the site, marked as not
  emailed.
- **Keeping the key secret:** the SMTP address carries the API key, so it is
  kept in Secret Manager (`finertia-alert-smtp`), not in a plain setting, and
  only the service account the job runs as can read it.

## Steps

**The author** (needs their own sign-in):

1. Make a free account at resend.com. Add the domain `hulage.in` and let it
   set up the records on Cloudflare. These go on `send.hulage.in` and
   `resend._domainkey.hulage.in`, so they leave the support inbox's mail
   records alone. Wait for the domain to show "Verified".
2. Create an API key with "Sending access" only, for `hulage.in`.
3. Store it. The key is typed at a hidden prompt, so it never appears on
   screen or in shell history:

```bash
read -rs "K?Resend API key: "; echo
printf 'smtps://resend:%s@smtp.resend.com:465' "$K" | gcloud secrets create finertia-alert-smtp \
  --data-file=- --replication-policy automatic --project momentbacktracking; unset K
```

**Then Claude:**

```bash
P=momentbacktracking; R=us-central1
SA=finertia-api-runtime@$P.iam.gserviceaccount.com
gcloud secrets add-iam-policy-binding finertia-alert-smtp --project $P \
  --member serviceAccount:$SA --role roles/secretmanager.secretAccessor
gcloud run jobs update finertia-prices --region $R --project $P \
  --update-secrets ALERT_SMTP_URL=finertia-alert-smtp:latest \
  --update-env-vars "^@^ALERT_FROM=Finertia <alerts@hulage.in>"
# One sample email, marked [Test], to the support inbox; reads and writes no alerts.
gcloud run jobs execute finertia-prices --region $R --project $P --wait \
  --args=-m,alerts,--test-to,support@hulage.in
# Once it arrives: the Scan page says emails go out.
gcloud run services update finertia-api --region $R --project $P --update-env-vars ALERT_EMAILS=on
```

The deploy workflow changes only the job's image and `GIT_SHA`, and only the
variables it names on the service, so these settings survive later deploys.

**Rollback:** `--remove-secrets ALERT_SMTP_URL` on the job (it then saves
results and sends nothing), and `ALERT_EMAILS=off` on `finertia-api`.

## Status

- **30 Nov:** code ready (cap, reply address, test email). Waiting on steps 1–3.
