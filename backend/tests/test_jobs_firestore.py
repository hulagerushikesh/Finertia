"""jobs.py against the Firestore emulator: timestamps round-trip, a second
delivery is skipped, and the result is read back intact.

Skipped unless FIRESTORE_EMULATOR_HOST is set; CI runs it inside
`firebase emulators:exec` in the E2E job.
"""

import os
import uuid

import pytest

pytestmark = pytest.mark.skipif(
    not os.environ.get("FIRESTORE_EMULATOR_HOST"), reason="needs the Firestore emulator"
)


@pytest.fixture
def db():
    from google.auth.credentials import AnonymousCredentials
    from google.cloud import firestore

    return firestore.Client(project=f"demo-{uuid.uuid4().hex[:10]}", credentials=AnonymousCredentials())


def test_a_job_on_real_firestore(db, monkeypatch):
    import jobs

    runs = []
    monkeypatch.setitem(jobs.HANDLERS, "count", lambda d, uid: runs.append(d) or {"sharpe": 0.5, "nan": float("nan")})
    job_id = jobs.create(db, "u1", "count", {"ticker": "AAPL"})
    assert jobs.execute(db, job_id) == "done"
    doc = db.collection("jobs").document(job_id).get().to_dict()
    view = jobs.view(job_id, doc)
    assert view["status"] == "done" and view["result"]["sharpe"] == 0.5 and runs == [{"ticker": "AAPL"}]
    assert doc["expiresAt"] > doc["createdAt"] and view["finishedAt"]

    other = jobs.create(db, "u1", "count", {})
    db.collection("jobs").document(other).set({"status": "running", "startedAt": jobs._now()}, merge=True)
    assert jobs.execute(db, other) == "running" and len(runs) == 1
