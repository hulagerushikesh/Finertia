"""funnel.return_funnel against the Firestore emulator: the range queries,
projections and the backfill from saved runs work on the real thing.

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

NOW = datetime(2026, 12, 30, 12, 0, tzinfo=timezone.utc)


@pytest.fixture
def db():
    from google.auth.credentials import AnonymousCredentials
    from google.cloud import firestore

    return firestore.Client(project=f"demo-{uuid.uuid4().hex[:10]}", credentials=AnonymousCredentials())


def test_the_funnel_reads_signups_active_days_and_older_runs(db):
    import funnel

    joined = datetime(2026, 11, 23, 9, 0, tzinfo=timezone.utc)  # a Monday
    users = db.collection("users")
    users.document("a").set({"createdAt": joined, "role": "user", "activeDays": ["2026-12-15"]})  # day 22
    users.document("b").set({"createdAt": joined + timedelta(days=1), "role": "user"})
    users.document("boss").set({"createdAt": joined, "role": "admin", "activeDays": ["2026-12-15"]})
    users.document("old").set({"createdAt": datetime(2025, 1, 6, tzinfo=timezone.utc), "role": "user"})
    # a's first run, saved before activeDays existed: counts as a day.
    db.collection("runs").document("r1").set({"uid": "a", "createdAt": joined + timedelta(hours=1)})
    # b's run after 1 Dec is ignored here: activeDays covers that period.
    db.collection("runs").document("r2").set({"uid": "b", "createdAt": datetime(2026, 12, 3, tzinfo=timezone.utc)})

    out = funnel.return_funnel(db, now=NOW)
    assert [w["week"] for w in out["weeks"]] == ["2026-11-23"]  # the admin and the 2025 sign-up are out
    row = out["weeks"][0]
    assert (row["signed_up"], row["ran"], row["came_back"]) == (2, 1, 1)
    assert row["week4"] == {"eligible": 2, "returned": 1}
