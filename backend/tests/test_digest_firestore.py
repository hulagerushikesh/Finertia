"""digest.activity against the Firestore emulator: the range and
array-contains queries and projections work on the real thing.

Skipped unless FIRESTORE_EMULATOR_HOST is set; CI runs it inside
`firebase emulators:exec` in the E2E job.
"""

import os
import uuid
from datetime import datetime, timedelta, timezone

import pytest

pytestmark = pytest.mark.skipif(
    not os.environ.get("FIRESTORE_EMULATOR_HOST"), reason="needs the Firestore emulator"
)

NOW = datetime(2026, 12, 2, 22, 50, tzinfo=timezone.utc)


@pytest.fixture
def db():
    from google.auth.credentials import AnonymousCredentials
    from google.cloud import firestore

    return firestore.Client(project=f"demo-{uuid.uuid4().hex[:10]}", credentials=AnonymousCredentials())


def test_activity_counts_the_last_day_and_leaves_admins_out(db):
    import digest

    hour = timedelta(hours=1)
    users = db.collection("users")
    users.document("new").set({"createdAt": NOW - hour, "role": "user", "activeDays": ["2026-12-02"]})
    users.document("boss").set({"createdAt": NOW - hour, "role": "admin", "activeDays": ["2026-12-02"]})
    users.document("old").set({"createdAt": NOW - 30 * 24 * hour, "role": "user", "activeDays": ["2026-12-02"]})
    users.document("idle").set({"createdAt": NOW - 30 * 24 * hour, "role": "user", "activeDays": ["2026-11-20"]})
    db.collection("runs").document("r1").set({"uid": "new", "createdAt": NOW - 2 * hour})
    db.collection("runs").document("r0").set({"uid": "old", "createdAt": NOW - 48 * hour})
    db.collection("jobs").document("j1").set({"status": "done", "createdAt": NOW - hour})
    db.collection("jobs").document("j2").set({"status": "failed", "createdAt": NOW - hour})
    db.collection("jobs").document("j0").set({"status": "done", "createdAt": NOW - 48 * hour})

    assert digest.activity(db, NOW) == {"signups": 1, "active": 2, "runs": 1, "jobs": {"done": 1, "failed": 1}}


def test_mondays_activity_reaches_back_to_fridays_report(db):
    import digest

    monday = datetime(2026, 12, 14, 22, 50, tzinfo=timezone.utc)
    saturday = datetime(2026, 12, 12, 10, 0, tzinfo=timezone.utc)
    db.collection("users").document("sat").set(
        {"createdAt": saturday, "role": "user", "activeDays": ["2026-12-12", "2026-12-13"]})
    db.collection("users").document("thu").set(
        {"createdAt": saturday - timedelta(days=9), "role": "user", "activeDays": ["2026-12-10"]})
    db.collection("runs").document("r").set({"uid": "sat", "createdAt": saturday})
    assert digest.activity(db, monday) == {"signups": 1, "active": 1, "runs": 1, "jobs": {}}
