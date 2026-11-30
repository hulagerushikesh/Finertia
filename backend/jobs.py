"""Heavy work as jobs: a validation waits in line instead of being refused.

A validation is hundreds of backtests (5–30 s of one CPU). Run inside the
request, a burst of them fills the two instances and the rest are turned
away (planning/LOAD-TEST.md, 28 Nov). As a job it is written down, put on a
queue, and run when there is room; the page asks how it is going.

    jobs/{id}: {uid, kind, request, status, slot, createdAt, startedAt,
                finishedAt, result_json, error, error_status, expiresAt}

`status` goes queued → running → done | failed. The result is stored as a
JSON string (well under Firestore's 1 MiB; a 10-year validation is ~15 kB)
and the document expires a day later (a Firestore TTL policy on
`expiresAt`).

Where a job runs is a deployment setting, JOB_QUEUE:

- `sync` (the default): in the request that made it, exactly as before. A
  deploy that has not set up the queue changes nothing.
- `thread`: on a small thread pool in the same process. For local runs and
  the end-to-end suite, so the page's waiting-and-asking path is exercised
  without any cloud service.
- `cloudtasks`: Cloud Tasks calls back `POST /api/v1/internal/jobs/{id}` on
  the service, with an OIDC token for JOB_INVOKER_SA that the endpoint
  checks. The queue's own limit on concurrent calls is what makes a burst
  wait instead of failing. Needs JOB_QUEUE_PATH
  (projects/…/locations/…/queues/…), JOB_WORKER_URL (the service's run.app
  address, also the token's audience) and JOB_INVOKER_SA.

A task may be delivered twice. A job that is done or failed is never run
again; one marked running less than STALE_AFTER ago is left alone, so a
second delivery does not double the work.

Nothing here imports the web routes; the routes register what each kind of
job runs (HANDLERS) and how to refuse a job the way the old endpoint did.
"""

from __future__ import annotations

import json
import logging
import os
import uuid
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from typing import Callable

from fastapi import HTTPException

log = logging.getLogger("finertia.jobs")

COLLECTION = "jobs"
KEEP_FOR = timedelta(days=1)
STALE_AFTER = timedelta(minutes=15)
MAX_RESULT_BYTES = 900_000

# kind -> run(request: dict, uid: str) -> dict. Filled in by the routes.
HANDLERS: dict[str, Callable[[dict, str], dict]] = {}
# Called with (uid, slot) when a job that took a free validation fails.
ON_FAIL: dict[str, Callable[[str, dict | None], None]] = {}
# Called with (uid, result, slot) on success, returning the stored result.
ON_DONE: dict[str, Callable[[str, dict, dict | None], dict]] = {}

_pool: ThreadPoolExecutor | None = None


def mode() -> str:
    m = os.environ.get("JOB_QUEUE", "sync").lower()
    return m if m in ("sync", "thread", "cloudtasks") else "sync"


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _iso(dt) -> str | None:
    return dt.isoformat(timespec="seconds") if isinstance(dt, datetime) else dt


def create(db, uid: str, kind: str, request: dict, slot: dict | None = None) -> str:
    job_id = uuid.uuid4().hex
    now = _now()
    db.collection(COLLECTION).document(job_id).set({
        "uid": uid, "kind": kind, "request": request, "status": "queued", "slot": slot,
        "createdAt": now, "expiresAt": now + KEEP_FOR,
    })
    return job_id


def view(job_id: str, doc: dict) -> dict:
    """What the job's owner sees: never the request or the slot."""
    out = {
        "id": job_id, "kind": doc.get("kind"), "status": doc.get("status"),
        "createdAt": _iso(doc.get("createdAt")), "startedAt": _iso(doc.get("startedAt")),
        "finishedAt": _iso(doc.get("finishedAt")),
    }
    if doc.get("status") == "done":
        out["result"] = json.loads(doc.get("result_json") or "null")
    if doc.get("status") == "failed":
        out["error"] = doc.get("error") or "The job failed."
        out["error_status"] = doc.get("error_status") or 500
    return out


def get_owned(db, uid: str, job_id: str) -> dict:
    snap = db.collection(COLLECTION).document(job_id).get()
    # Someone else's job reads as missing: an id says nothing.
    if not snap.exists or (snap.to_dict() or {}).get("uid") != uid:
        raise HTTPException(status_code=404, detail="Job not found")
    return snap.to_dict()


def _finish(db, job_id: str, doc: dict, **fields) -> None:
    db.collection(COLLECTION).document(job_id).set({**fields, "finishedAt": _now()}, merge=True)


def _fail(db, job_id: str, doc: dict, message: str, status: int) -> None:
    _finish(db, job_id, doc, status="failed", error=message, error_status=status)
    give_back = ON_FAIL.get(doc.get("kind"))
    if give_back:
        give_back(doc.get("uid"), doc.get("slot"))


def execute(db, job_id: str) -> str:
    """Run one job to the end. Returns its final status. Never raises for a
    job's own failure: that is written on the job for its owner to read."""
    ref = db.collection(COLLECTION).document(job_id)
    snap = ref.get()
    if not snap.exists:
        return "missing"
    doc = snap.to_dict() or {}
    status = doc.get("status")
    if status in ("done", "failed"):
        return status
    started = doc.get("startedAt")
    if status == "running" and isinstance(started, datetime) and _now() - started < STALE_AFTER:
        return "running"  # a second delivery while the first is still at it
    ref.set({"status": "running", "startedAt": _now()}, merge=True)

    handler = HANDLERS.get(doc.get("kind"))
    if handler is None:
        _fail(db, job_id, doc, f"Unknown kind of job: {doc.get('kind')}", 500)
        return "failed"
    try:
        result = handler(doc.get("request") or {}, doc.get("uid"))
        done = ON_DONE.get(doc.get("kind"))
        if done:
            result = done(doc.get("uid"), result, doc.get("slot"))
        text = json.dumps(result, allow_nan=True)
        if len(text.encode()) > MAX_RESULT_BYTES:
            raise ValueError(f"result too large to keep ({len(text)} bytes)")
    except HTTPException as exc:
        _fail(db, job_id, doc, str(exc.detail), exc.status_code)
        return "failed"
    except Exception:  # noqa: BLE001 — the owner reads "failed"; the log keeps the traceback
        log.exception("job failed", extra={"job_id": job_id, "kind": doc.get("kind")})
        _fail(db, job_id, doc, "Something went wrong while running this. It has been logged.", 500)
        return "failed"
    _finish(db, job_id, doc, status="done", result_json=text)
    return "done"


# ---------------------------------------------------------------- the queue


def start(db, uid: str, kind: str, request: dict, slot: dict | None = None) -> dict:
    """Make the job and queue it; the job as its owner sees it. If the queue
    will not take it, the job fails (giving back what it took) and the
    caller gets a 503."""
    job_id = create(db, uid, kind, request, slot)
    try:
        enqueue(db, job_id)
    except Exception:  # noqa: BLE001
        log.exception("could not queue a job", extra={"job_id": job_id})
        doc = db.collection(COLLECTION).document(job_id).get().to_dict() or {}
        _fail(db, job_id, doc, "Could not queue it.", 503)
        raise HTTPException(status_code=503, detail="The queue is unavailable. Try again in a minute.")
    return view(job_id, db.collection(COLLECTION).document(job_id).get().to_dict())


def enqueue(db, job_id: str) -> None:
    """Hand the job to wherever jobs run (see the module docstring)."""
    m = mode()
    if m == "sync":
        execute(db, job_id)
    elif m == "thread":
        global _pool
        if _pool is None:
            _pool = ThreadPoolExecutor(max_workers=2, thread_name_prefix="job")
        _pool.submit(execute, db, job_id)
    else:
        _cloud_task(job_id)


def _cloud_task(job_id: str) -> None:
    import google.auth  # noqa: PLC0415
    from google.auth.transport.requests import AuthorizedSession  # noqa: PLC0415

    queue = os.environ["JOB_QUEUE_PATH"]
    worker = os.environ["JOB_WORKER_URL"].rstrip("/")
    creds, _ = google.auth.default(scopes=["https://www.googleapis.com/auth/cloud-platform"])
    body = {"task": {
        "dispatchDeadline": "600s",
        "httpRequest": {
            "httpMethod": "POST",
            "url": f"{worker}/api/v1/internal/jobs/{job_id}",
            "oidcToken": {"serviceAccountEmail": os.environ["JOB_INVOKER_SA"], "audience": worker},
        },
    }}
    r = AuthorizedSession(creds).post(f"https://cloudtasks.googleapis.com/v2/{queue}/tasks", json=body, timeout=10)
    if r.status_code >= 300:
        raise RuntimeError(f"Cloud Tasks refused the job: {r.status_code} {r.text[:200]}")


def caller_is_the_queue(authorization: str | None) -> bool:
    """True only for Cloud Tasks' own call: a Google-signed OIDC token for
    JOB_INVOKER_SA, meant for this service. Off in every other mode."""
    if mode() != "cloudtasks" or not authorization or not authorization.startswith("Bearer "):
        return False
    from google.auth.transport import requests as grequests  # noqa: PLC0415
    from google.oauth2 import id_token  # noqa: PLC0415

    try:
        claims = id_token.verify_oauth2_token(
            authorization.split(" ", 1)[1], grequests.Request(), audience=os.environ["JOB_WORKER_URL"].rstrip("/")
        )
    except Exception:  # noqa: BLE001
        return False
    return claims.get("email") == os.environ.get("JOB_INVOKER_SA") and bool(claims.get("email_verified"))
