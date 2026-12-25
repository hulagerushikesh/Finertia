# Alert emails: switching them on

_30 Nov 2026. Code: `backend/alerts.py` (sending), `backend/api/routes/alerts.py`
(`ALERT_EMAILS`, which tells the Scan page that emails go out). Phase 1 of
[PRODUCT-PLAN.md](PRODUCT-PLAN.md)._

Alerts already run every evening after the nightly price load, and their
results show on the Scan page. Until this is done, nothing is emailed.

## The choice

- **Provider: Zoho ZeptoMail, India data centre** (chosen by the author on
  30 Nov, over Resend, Brevo, Amazon SES and Gmail). It is an Indian company,
  and an account made at `zeptomail.zoho.in` keeps its data in India. It
  charges per email, with no monthly fee: one credit is 10,000 emails, the
  first credit is free but lasts only one month (a bought credit lasts six
  months; corrected 25 Dec, see Status). It
  sends over plain SMTP, so the code needs no change and another provider
  can replace it later.
- **Sending address: `Finertia <alerts@hulage.in>`.** Replies go to
  `support@hulage.in` (`ALERT_REPLY_TO`), which already forwards to the
  author. `alerts@` itself receives nothing.
- **Cap: 90 emails a run** (`ALERT_MAX_EMAILS`). This bounds the spend to at
  most about two credits every six months. A member over the cap still sees
  the result on the site, marked as not emailed.
- **Keeping the password secret:** the SMTP address carries ZeptoMail's
  sending password, so it is kept in Secret Manager (`finertia-alert-smtp`),
  not in a plain setting, and only the service account the job runs as can
  read it. That password can only send mail through its Mail Agent; it cannot
  sign in to the account.
- **Privacy page** names ZeptoMail as the service that sends alert emails.

## Steps

**The author** (needs their own sign-in):

1. Make an account at **zeptomail.zoho.in**, the India data centre, not
   zoho.com. Add the domain `hulage.in`. ZeptoMail shows two DNS records: a
   TXT record for DKIM and a CNAME record for bounces. Add both in Cloudflare
   (hulage.in → DNS), with the CNAME set to "DNS only". They leave the
   support inbox's mail records alone. Then click Verify for each record.
2. Answer ZeptoMail's account review: what is sent (end-of-day alerts a
   member turned on for their own saved rules, with a stop link) and to whom
   (signed-up members with verified addresses, low volume). Sending to
   outside addresses opens once Zoho approves.
3. In the Mail Agent, open **SMTP** and copy the password. The username is
   always `emailapikey`. Store the password with this command. It is typed
   at a hidden prompt, so it never appears on screen or in shell history,
   and the command escapes any `/` or `+` in it:

```bash
read -rs "K?ZeptoMail SMTP password: "; echo
K="$K" python3 -c 'import os,sys,urllib.parse as u; sys.stdout.write("smtps://emailapikey:"+u.quote(os.environ["K"],safe="")+"@smtp.zeptomail.in:465")' \
  | gcloud secrets create finertia-alert-smtp --data-file=- --replication-policy automatic --project momentbacktracking; unset K
```

**Then Claude:**

```bash
P=momentbacktracking; R=us-central1
SA=finertia-api-runtime@$P.iam.gserviceaccount.com
gcloud secrets add-iam-policy-binding finertia-alert-smtp --project $P \
  --member serviceAccount:$SA --role roles/secretmanager.secretAccessor
gcloud run jobs update finertia-prices --region $R --project $P \
  --update-secrets ALERT_SMTP_URL=finertia-alert-smtp:latest \
  --update-env-vars "^|^ALERT_FROM=Finertia <alerts@hulage.in>"  # not ^@^: the address has an @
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

- **30 Nov:** code ready (cap, reply address, test email). Provider chosen:
  ZeptoMail.
- **30 Nov, evening: on.** Domain records live (DKIM and bounce CNAME, added
  through Cloudflare's one-time authorisation). Password in Secret Manager
  and on `finertia-prices` with `ALERT_FROM`; the [Test] email reached the
  support inbox, in the inbox rather than spam. `ALERT_EMAILS=on` on
  `finertia-api` (revision `finertia-api-00030-pg8`). Zoho's account review
  was submitted the same day; until it is approved, ZeptoMail allows 100
  emails a day, above the 90 cap.
- **25 Dec: off, by the author's choice.** The free credit ends on 30 Dec
  (Zoho's help page: a free credit lasts one month, a bought one six months).
  In its month it sent about 5 emails a week, all the author's own daily
  report; no member had turned on an alert, so no alert email ever went out.
  Buying a credit (about ₹200–250 per six months, price not shown by Zoho,
  and possibly blocked until Zoho's account review is finished) was not worth
  it for that. The rollback above was applied: the job no longer has
  `ALERT_SMTP_URL` and `finertia-api` has `ALERT_EMAILS=off` (revision
  `finertia-api-00037-msp`). Alerts still run nightly and show on the Scan
  page, marked as not emailed; the daily report is no longer emailed.
  In its place, a Cloud Monitoring policy, "Finertia nightly job
  failed", emails the author's existing alert channel when a
  `finertia-prices` execution fails. It does not catch a run that never
  starts, or a partial load (the job fails only when more than half the
  tickers fail). The `finertia-alert-smtp` secret, the DNS records and the
  Zoho account are kept, so switching back on is the "Then Claude" steps
  above after buying a credit.
- **25 Dec, later: the two gaps closed.** Three more Cloud Monitoring
  policies email the same channel:
  - "Finertia nightly job missing": no successful `finertia-prices` run in
    76 hours (covers the weekend). Tested on live data: the real job gives no
    alert; a made-up job name does.
  - "Finertia nightly load incomplete": the nightly summary line reports 10 or
    more failed tickers. Over the last 60 days the worst night had 1, so it has
    never fired on real data. Tested end to end with a marked test log line
    (`date: "TEST"`, `failed: 99`). The first, written one minute after the
    policy was made, did not fire (a new policy takes a few minutes to start);
    the second opened the alert at 13:42 UTC on 25 Dec, which emails the
    channel. It closes itself after 24 hours.
  - "Finertia nightly trigger failed": Cloud Scheduler logs an error for
    `finertia-prices-nightly` (none in the last 30 days).
  Remaining gap then: one missed weekday with no scheduler error was caught
  only after 76 hours, not the next morning.
- **25 Dec, evening: the weekday gap closed.** A fourth policy, "Finertia
  nightly run skipped (weekday)", emails the same channel when the previous
  weekday's run did not succeed. It is checked hourly, Tuesday to Saturday
  from 02:00 UTC (07:30 IST); the run is due 22:30 UTC Monday to Friday and
  takes about 21 minutes. The condition:

  ```
  absent_over_time(run_googleapis_com:job_completed_execution_count{monitored_resource="cloud_run_job",job_name="finertia-prices",result="succeeded"}[26h])
    and on() (day_of_week() >= 2 and day_of_week() <= 6 and hour() >= 2)
  ```

  Tested three ways. At past times through the query API: the real job gives
  no alert on any weekday morning from 22 to 25 Dec; a made-up job name
  alerts on Tuesday, Friday and Saturday after 02:00 and stays quiet on
  Sunday, Monday and Tuesday at 01:30. Replayed hourly from 10 Nov to 25 Dec
  on the real job: it would have alerted every weekday until the job's first
  successful run on 27 Nov, and never after it. End to end: a copy pointed at
  a made-up job name opened an alert at 15:02 UTC on 25 Dec, four and a half
  minutes after it was made, and was then deleted.
  Known side effects: a failed run also triggers this the next morning, after
  the "job failed" alert; while the job stays broken it re-alerts once a day.
  The 76-hour policy stays as a backstop.
- **Cost of these alerts (corrected 25 Dec).** They were called free above;
  they are not quite. Google lists $0.10 a month for each alerting-policy
  condition, charged from no sooner than 1 May 2026, plus $0.35 per million
  time series returned for metric and PromQL conditions (log-match policies
  have no time-series charge)
  ([cost control](https://cloud.google.com/monitoring/alerts/cost-control),
  [pricing](https://cloud.google.com/products/observability/pricing)).
  The project has 7 conditions, so at most about $0.70 (about ₹60) a month;
  the time-series charge for hourly checks of one job is well under a cent.
  Whether this billing has started for the project was not checked.
