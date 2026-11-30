"""Validations as queued jobs (jobs.py, api/routes/jobs.py), on fakes."""

import time

import pytest

from tests.test_routes import AUTH, BACKTEST, FREE, PORTFOLIO, PRO, api  # noqa: F401, I001 — the fixture

import jobs  # noqa: E402
from api import core  # noqa: E402


def wait(client, job, seconds=30):
    deadline = time.time() + seconds
    while job["status"] in ("queued", "running"):
        assert time.time() < deadline, "the job never finished"
        time.sleep(0.05)
        job = client.get(f"/api/jobs/{job['id']}", headers=AUTH).json()
    return job


def test_sync_mode_answers_with_the_finished_job_and_the_same_result(api, monkeypatch):  # noqa: F811
    client, state = api
    monkeypatch.delenv("JOB_QUEUE", raising=False)
    state["profile"] = dict(PRO)
    r = client.post("/api/jobs/validate", json=BACKTEST, headers=AUTH)
    assert r.status_code == 202, r.text
    job = r.json()
    assert job["status"] == "done" and "request" not in job and "slot" not in job
    direct = client.post("/api/validate", json=BACKTEST, headers=AUTH).json()
    timeless = lambda d: {k: v for k, v in d.items() if k != "duration_ms"}  # noqa: E731
    assert timeless(job["result"]) == timeless(direct)  # the same work, whichever way it is asked
    again = client.get(f"/api/jobs/{job['id']}", headers=AUTH).json()
    assert again["result"] == job["result"]


def test_thread_mode_queues_then_the_page_reads_the_result(api, monkeypatch):  # noqa: F811
    client, state = api
    monkeypatch.setenv("JOB_QUEUE", "thread")
    state["profile"] = dict(PRO)
    job = client.post("/api/jobs/portfolio-validate", json=PORTFOLIO, headers=AUTH).json()
    assert job["status"] in ("queued", "running", "done")
    done = wait(client, job)
    assert done["status"] == "done" and done["result"]["tickers"] == ["AAPL", "MSFT"]
    assert done["startedAt"] and done["finishedAt"]
    doc = state["db"].store[f"jobs/{job['id']}"]
    assert doc["uid"] == "u1" and doc["expiresAt"] > doc["createdAt"]


def test_the_same_refusals_as_before_and_no_job_is_made(api, monkeypatch):  # noqa: F811
    client, state = api
    monkeypatch.delenv("JOB_QUEUE", raising=False)
    r = client.post("/api/jobs/validate", json=BACKTEST, headers=AUTH)  # free plan, allowance off
    assert r.status_code == 402 and "switched off" in r.json()["detail"].lower()
    assert not any(k.startswith("jobs/") for k in state["db"].store)
    assert client.post("/api/jobs/validate", json=BACKTEST).status_code == 401


def test_a_job_that_fails_says_why_and_gives_the_free_validation_back(api, monkeypatch):  # noqa: F811
    client, state = api
    monkeypatch.delenv("JOB_QUEUE", raising=False)
    state["profile"] = dict(FREE)
    monkeypatch.setattr(core, "FREE_VALIDATIONS_PER_MONTH", 3)
    taken, given = [], []
    monkeypatch.setattr(core, "take_validation_slot", lambda user: taken.append(1) or {"period": "p", "used": 1, "limit": 3})
    monkeypatch.setattr(core, "give_back_validation_slot", lambda user, slot: given.append((user["uid"], slot["period"])))
    from api.routes import validations

    monkeypatch.setattr(validations, "take_validation_slot", core.take_validation_slot)
    monkeypatch.setattr(validations, "give_back_validation_slot", core.give_back_validation_slot)

    def boom(d, uid):
        raise RuntimeError("engine fell over")

    monkeypatch.setitem(jobs.HANDLERS, "validate", boom)
    job = client.post("/api/jobs/validate", json=BACKTEST, headers=AUTH).json()
    assert job["status"] == "failed" and job["error_status"] == 500 and "logged" in job["error"]
    assert taken == [1] and given == [("u1", "p")]


def test_a_free_user_sees_what_is_left_and_the_day_counts_as_active(api, monkeypatch):  # noqa: F811
    client, state = api
    monkeypatch.delenv("JOB_QUEUE", raising=False)
    from api.routes import validations

    monkeypatch.setattr(core, "FREE_VALIDATIONS_PER_MONTH", 3)
    monkeypatch.setattr(validations, "take_validation_slot", lambda user: {"period": "p", "used": 1, "limit": 3})
    job = client.post("/api/jobs/validate", json=BACKTEST, headers=AUTH).json()
    assert job["result"]["free_validations_remaining"] == 2
    assert "activeDays" in state["db"].store["users/u1"]


def test_only_the_owner_reads_a_job(api, monkeypatch):  # noqa: F811
    client, state = api
    monkeypatch.delenv("JOB_QUEUE", raising=False)
    state["profile"] = dict(PRO)
    job = client.post("/api/jobs/validate", json=BACKTEST, headers=AUTH).json()
    state["uid"] = "u2"
    assert client.get(f"/api/jobs/{job['id']}", headers=AUTH).status_code == 404


def test_a_job_runs_once_however_often_the_queue_delivers_it(api, monkeypatch):  # noqa: F811
    _, state = api
    db, runs = state["db"], []
    monkeypatch.setitem(jobs.HANDLERS, "count", lambda d, uid: runs.append(1) or {"ok": True})
    job_id = jobs.create(db, "u1", "count", {})
    assert jobs.execute(db, job_id) == "done"
    assert jobs.execute(db, job_id) == "done" and runs == [1]
    # Marked running a moment ago by another delivery: left alone.
    other = jobs.create(db, "u1", "count", {})
    db.store[f"jobs/{other}"].update(status="running", startedAt=jobs._now())
    assert jobs.execute(db, other) == "running" and runs == [1]
    assert jobs.execute(db, "nope") == "missing"


def test_the_internal_endpoint_refuses_everyone_but_the_queue(api, monkeypatch):  # noqa: F811
    client, state = api
    job_id = jobs.create(state["db"], "u1", "validate", BACKTEST)
    for m in ("sync", "thread", "cloudtasks"):
        monkeypatch.setenv("JOB_QUEUE", m)
        r = client.post(f"/api/v1/internal/jobs/{job_id}", headers={"Authorization": "Bearer forged"})
        assert r.status_code == 403
    assert state["db"].store[f"jobs/{job_id}"]["status"] == "queued"

    monkeypatch.setattr(jobs, "caller_is_the_queue", lambda auth: True)
    monkeypatch.setattr(core, "get_db", lambda: state["db"])
    r = client.post(f"/api/v1/internal/jobs/{job_id}")
    assert r.status_code == 200 and r.json()["status"] == "done"


def test_the_queue_token_must_be_googles_for_the_right_account(monkeypatch):
    monkeypatch.setenv("JOB_QUEUE", "cloudtasks")
    monkeypatch.setenv("JOB_WORKER_URL", "https://api.example.run.app")
    monkeypatch.setenv("JOB_INVOKER_SA", "runner@p.iam.gserviceaccount.com")
    from google.oauth2 import id_token

    def verify(claims):
        monkeypatch.setattr(id_token, "verify_oauth2_token", lambda tok, req, audience: claims)

    verify({"email": "runner@p.iam.gserviceaccount.com", "email_verified": True})
    assert jobs.caller_is_the_queue("Bearer t")
    verify({"email": "someone@else.com", "email_verified": True})
    assert not jobs.caller_is_the_queue("Bearer t")
    assert not jobs.caller_is_the_queue(None)

    def bad(tok, req, audience):
        raise ValueError("wrong audience")

    monkeypatch.setattr(id_token, "verify_oauth2_token", bad)
    assert not jobs.caller_is_the_queue("Bearer t")


def test_cloud_tasks_gets_a_signed_callback_to_this_service(monkeypatch):
    monkeypatch.setenv("JOB_QUEUE", "cloudtasks")
    monkeypatch.setenv("JOB_QUEUE_PATH", "projects/p/locations/us-central1/queues/finertia-jobs")
    monkeypatch.setenv("JOB_WORKER_URL", "https://api.example.run.app/")
    monkeypatch.setenv("JOB_INVOKER_SA", "runner@p.iam.gserviceaccount.com")
    import google.auth
    from google.auth.transport import requests as gtr

    sent = {}

    class Session:
        def __init__(self, creds):
            pass

        def post(self, url, json, timeout):
            sent.update(url=url, body=json)

            class R:
                status_code = 200
                text = ""
            return R()

    monkeypatch.setattr(google.auth, "default", lambda scopes: (object(), "p"))
    monkeypatch.setattr(gtr, "AuthorizedSession", Session)
    jobs.enqueue(None, "abc")
    assert sent["url"] == "https://cloudtasks.googleapis.com/v2/projects/p/locations/us-central1/queues/finertia-jobs/tasks"
    req = sent["body"]["task"]["httpRequest"]
    assert req["url"] == "https://api.example.run.app/api/v1/internal/jobs/abc"
    assert req["oidcToken"] == {"serviceAccountEmail": "runner@p.iam.gserviceaccount.com",
                                "audience": "https://api.example.run.app"}


def test_when_the_queue_is_down_the_validation_is_given_back(api, monkeypatch):  # noqa: F811
    client, state = api
    state["profile"] = dict(PRO)
    monkeypatch.setenv("JOB_QUEUE", "cloudtasks")

    def down(job_id):
        raise RuntimeError("tasks api 503")

    monkeypatch.setattr(jobs, "_cloud_task", down)
    r = client.post("/api/jobs/validate", json=BACKTEST, headers=AUTH)
    assert r.status_code == 503 and "queue" in r.json()["detail"].lower()
    (doc,) = [v for k, v in state["db"].store.items() if k.startswith("jobs/")]
    assert doc["status"] == "failed"


@pytest.fixture(autouse=True)
def _no_leftover_mode(monkeypatch):
    monkeypatch.delenv("JOB_QUEUE", raising=False)
