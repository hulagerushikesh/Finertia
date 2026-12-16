"""The daily report: one email to the author after each nightly run.

    python -m digest --dry-run       # gather and print it; send nothing

It says whether the site did its job in the last day, so nobody has to read
logs to find out: the price load, the evening alerts, who signed up and ran
something, the queued jobs, and the errors the service logged. The subject
says "OK" or "needs a look", so a glance at the inbox is enough.

It is sent by the nightly job (nightly_prices.main) after the load and the
alerts, through the same sender as the alerts (alerts.smtp_sender), to
DIGEST_TO (support@hulage.in, which forwards to the author). DIGEST=off
turns it off. If the job never runs, there is no email: the missing email is
itself the signal, and the email says so.

Counts only. The email names no member and no email address.
"""

from __future__ import annotations

import argparse
import json
import logging
import os
import sys
from datetime import datetime, timedelta, timezone

log = logging.getLogger("finertia.digest")

TO = os.environ.get("DIGEST_TO", "support@hulage.in")
SITE = os.environ.get("PUBLIC_SITE_URL", "https://finertia.hulage.in").rstrip("/")
# Read at most this many error lines; more is reported as "100 or more".
MAX_ERRORS = 100
LOGS_URL = "https://console.cloud.google.com/logs/query?project={project}"


def enabled() -> bool:
    return os.environ.get("DIGEST", "on").lower() != "off"


# ---------------------------------------------------------------- gathering


def days_covered(now: datetime) -> int:
    """Days since the previous report. The nightly job runs Monday to Friday
    (UTC), so Monday's report also covers the weekend."""
    return 3 if now.weekday() == 0 else 1


def activity(db, now: datetime) -> dict:
    """Sign-ups, active members, saved runs and queued jobs since the last
    report. Admin accounts are left out of the member counts.

    `activeDays` holds whole UTC days, so a member active earlier on the day
    of the last report is counted again rather than one active late that day
    being missed. Queued jobs expire after a day (jobs.KEEP_FOR), so Monday's
    job count can leave out the weekend's."""
    from google.cloud.firestore_v1.base_query import FieldFilter  # noqa: PLC0415

    back = days_covered(now)
    since = now - timedelta(days=back)
    days = [(now - timedelta(days=n)).date().isoformat() for n in range(back + 1)]
    users = db.collection("users")
    signups = [s.to_dict() or {} for s in
               users.where(filter=FieldFilter("createdAt", ">=", since)).select(["role"]).stream()]
    active = [s.to_dict() or {} for s in
              users.where(filter=FieldFilter("activeDays", "array_contains_any", days)).select(["role"]).stream()]
    runs = sum(1 for _ in db.collection("runs").where(filter=FieldFilter("createdAt", ">=", since))
               .select(["uid"]).stream())
    jobs: dict[str, int] = {}
    for s in db.collection("jobs").where(filter=FieldFilter("createdAt", ">=", since)).select(["status"]).stream():
        status = (s.to_dict() or {}).get("status") or "unknown"
        jobs[status] = jobs.get(status, 0) + 1
    return {
        "signups": sum(u.get("role") != "admin" for u in signups),
        "active": sum(u.get("role") != "admin" for u in active),
        "runs": runs,
        "jobs": jobs,
    }


def errors(now: datetime, *, session=None, project: str | None = None) -> dict | None:
    """ERROR lines the API service and the nightly job logged since the last report:
    {"count", "capped", "samples", "project"}, or None when they could not be
    read (the email then says so rather than claiming there were none)."""
    try:
        if session is None:
            import google.auth  # noqa: PLC0415
            from google.auth.transport.requests import AuthorizedSession  # noqa: PLC0415

            creds, project = google.auth.default(scopes=["https://www.googleapis.com/auth/logging.read"])
            session = AuthorizedSession(creds)
        since = (now - timedelta(days=days_covered(now))).strftime("%Y-%m-%dT%H:%M:%SZ")
        flt = (f'severity>=ERROR AND timestamp>="{since}" AND ('
               '(resource.type="cloud_run_revision" AND resource.labels.service_name="finertia-api") OR '
               '(resource.type="cloud_run_job" AND resource.labels.job_name="finertia-prices"))')
        r = session.post("https://logging.googleapis.com/v2/entries:list", json={
            "resourceNames": [f"projects/{project}"], "filter": flt,
            "orderBy": "timestamp desc", "pageSize": MAX_ERRORS,
        }, timeout=20)
        r.raise_for_status()
        entries = r.json().get("entries", [])
    except Exception:  # noqa: BLE001 — the report must go out even if this part cannot
        log.exception("could not read the error logs")
        return None
    samples: list[str] = []
    for e in entries:
        text = e.get("textPayload") or (e.get("jsonPayload") or {}).get("message") or ""
        line = str(text).strip().splitlines()[0][:140] if str(text).strip() else "(no message)"
        if line not in samples:
            samples.append(line)
        if len(samples) == 3:
            break
    return {"count": len(entries), "capped": len(entries) >= MAX_ERRORS, "samples": samples, "project": project}


# ---------------------------------------------------------------- the email


def problems(load: dict | None, alerts: dict | None, alerts_error: str | None,
             act: dict | None, errs: dict | None) -> list[str]:
    """What needs a look, in plain words. Empty means the day was fine."""
    out = []
    if load is None:
        out.append("The price load did not report.")
    elif load.get("failed"):
        share = load["failed"] / max(load.get("tickers") or 1, 1)
        if share > 0.05:
            out.append(f"The price load failed for {load['failed']} of {load['tickers']} stocks.")
    if alerts_error:
        out.append("The evening alerts crashed.")
    elif alerts and alerts.get("send_failed"):
        out.append(f"{alerts['send_failed']} alert email(s) could not be sent.")
    if alerts and alerts.get("over_cap"):
        out.append(f"{alerts['over_cap']} member(s) were over the daily email cap.")
    if act and act["jobs"].get("failed"):
        out.append(f"{act['jobs']['failed']} queued job(s) failed.")
    if errs is None:
        out.append("The error logs could not be read.")
    elif errs["count"]:
        out.append(f"The service logged {'100 or more' if errs['capped'] else errs['count']} error(s).")
    return out


def compose(*, day: str, load: dict | None, alerts: dict | None, alerts_error: str | None,
            act: dict | None, errs: dict | None, days: int = 1) -> tuple[str, str]:
    """(subject, plain-text body). Pure, for tests."""
    period = "last 24 hours" if days == 1 else f"last {days} days"
    issues = problems(load, alerts, alerts_error, act, errs)
    subject = f"Finertia daily, {day}: " + ("needs a look" if issues else "OK")
    lines = []
    if issues:
        lines += ["Needs a look:"] + [f"  - {p}" for p in issues] + [""]
    else:
        lines += ["Everything ran as it should.", ""]

    lines.append("Prices")
    if load is None:
        lines.append("  No summary from the load.")
    else:
        lines.append(f"  {load.get('written', 0)} of {load.get('tickers', 0)} stocks updated, "
                     f"{load.get('failed', 0)} failed, in {round((load.get('duration_s') or 0) / 60)} min.")
        for f in (load.get("failures") or [])[:5]:
            lines.append(f"    {f['ticker']}: {f['reason'][:100]}")

    lines.append("Alerts")
    if alerts_error:
        lines.append(f"  Crashed: {alerts_error[:160]}")
    elif alerts is None:
        lines.append("  Did not run (not a full load).")
    else:
        lines.append(f"  {alerts.get('alerts', 0)} active, {alerts.get('events', 0)} changes found, "
                     f"{alerts.get('emails', 0)} email(s) sent"
                     + ("" if alerts.get("sending", True) else " (sending is not set up)") + ".")

    lines.append(f"People ({period}, admins left out)")
    if act is None:
        lines.append("  Could not be read.")
    else:
        jobs = act["jobs"]
        job_text = ", ".join(f"{n} {s}" for s, n in sorted(jobs.items())) if jobs else "none"
        lines.append(f"  {act['signups']} new sign-up(s), {act['active']} member(s) ran something, "
                     f"{act['runs']} saved run(s).")
        lines.append(f"  Queued jobs: {job_text}.")

    lines.append(f"Errors ({period})")
    if errs is None:
        lines.append("  Could not read the logs.")
    else:
        lines.append(f"  {'100 or more' if errs['capped'] else errs['count']} error line(s).")
        lines += [f"    {s}" for s in errs["samples"]]
        if errs["count"] and errs.get("project"):
            lines.append(f"  {LOGS_URL.format(project=errs['project'])}")

    lines += ["", f"Admin page: {SITE}/admin",
              "This comes after every nightly run. If one morning it does not arrive, the nightly job did not run."]
    return subject, "\n".join(lines)


# ---------------------------------------------------------------- sending


def send_daily(load: dict | None, alerts: dict | None = None, alerts_error: str | None = None, *,
               db=None, now: datetime | None = None, send=None, read_errors=errors, dry_run: bool = False) -> dict:
    """Gather, compose and send the report. Never raises: a report that fails
    must not fail the price load. Returns {"sent", "subject", ...}."""
    now = now or datetime.now(timezone.utc)
    try:
        if db is None:
            from firebase_admin_init import get_db  # noqa: PLC0415

            db = get_db()
        try:
            act = activity(db, now)
        except Exception:  # noqa: BLE001
            log.exception("could not read the day's activity")
            act = None
        subject, body = compose(day=now.date().isoformat(), load=load, alerts=alerts,
                                alerts_error=alerts_error, act=act, errs=read_errors(now),
                                days=days_covered(now))
        if dry_run or not enabled():
            print(subject + "\n\n" + body)
            return {"sent": False, "subject": subject}
        if send is None:
            import alerts as alerts_mod  # noqa: PLC0415

            send = alerts_mod.smtp_sender()
        if send is None:
            log.warning("daily report not sent: sending is not set up")
            return {"sent": False, "subject": subject}
        send(TO, subject, body)
        return {"sent": True, "subject": subject}
    except Exception:  # noqa: BLE001
        log.exception("daily report failed")
        return {"sent": False, "subject": None}


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--dry-run", action="store_true", help="print it; send nothing")
    args = ap.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    from firebase_admin_init import get_db  # noqa: PLC0415

    snap = get_db().collection("price_loads").document(datetime.now(timezone.utc).date().isoformat()).get()
    out = send_daily(snap.to_dict() if snap.exists else None, dry_run=args.dry_run)
    print(json.dumps({"message": "digest", **out}))
    return 0


if __name__ == "__main__":
    sys.exit(main())
