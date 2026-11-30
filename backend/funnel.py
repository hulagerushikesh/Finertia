"""The return funnel: of the people who signed up, how many ran something,
and how many came back — on another day, in their second week, in their
fourth. Phase 2's gate is people who are not friends returning in week 4
(planning/PRODUCT-PLAN.md); this is how that is read.

Built from what is already stored, with no cookies and no tracking:
- `users/{uid}.createdAt`: the sign-up time (written by the sign-up page);
- `users/{uid}.activeDays`: the days the member ran a backtest, portfolio,
  scan or validation (api/core.active_today, from 1 Dec 2026);
- `runs` with `createdAt` before ACTIVE_DAYS_FROM: the saved backtests, which
  give the active days of the weeks before `activeDays` existed.

Grouped by the week (Monday, UTC) people signed up. "Back in week 2" is a
day of activity 7–13 days after the sign-up day; "week 4" is 21–27 days
after. Only people who have had the whole week are counted in it, so a
young cohort reads "not yet", never a falsely low share.

Admins are left out. Visits before sign-up are not here: page views live in
Vercel Web Analytics, which counts them without identifying anyone.

Reads: the users who signed up in the window, plus the runs saved before
ACTIVE_DAYS_FROM within it — a bound that shrinks to nothing as the window
moves past that date.
"""

from __future__ import annotations

from collections import defaultdict
from datetime import date, datetime, timedelta, timezone

from google.cloud.firestore_v1.base_query import FieldFilter

WEEKS = 12
ACTIVE_DAYS_FROM = datetime(2026, 12, 1, tzinfo=timezone.utc)
WINDOWS = {"week2": (7, 13), "week4": (21, 27)}


def _day(value) -> date | None:
    if isinstance(value, datetime):
        return (value if value.tzinfo else value.replace(tzinfo=timezone.utc)).astimezone(timezone.utc).date()
    if isinstance(value, str) and len(value) >= 10:
        try:
            return date.fromisoformat(value[:10])
        except ValueError:
            return None
    return None


def build(people: list[dict], *, today: date) -> dict:
    """The funnel from [{"joined": date, "days": set[date]}]. Pure, for tests."""
    cohorts: dict[date, dict] = defaultdict(lambda: {
        "signed_up": 0, "ran": 0, "came_back": 0,
        "week2": {"eligible": 0, "returned": 0}, "week4": {"eligible": 0, "returned": 0},
    })
    for p in people:
        joined, days = p["joined"], p["days"]
        c = cohorts[joined - timedelta(days=joined.weekday())]
        c["signed_up"] += 1
        c["ran"] += bool(days)
        c["came_back"] += any(d > joined for d in days)
        for key, (lo, hi) in WINDOWS.items():
            if joined + timedelta(days=hi + 1) <= today:
                c[key]["eligible"] += 1
                c[key]["returned"] += any(lo <= (d - joined).days <= hi for d in days)

    rows = [{"week": w.isoformat(), **c} for w, c in sorted(cohorts.items(), reverse=True)]
    total = {"signed_up": 0, "ran": 0, "came_back": 0,
             "week2": {"eligible": 0, "returned": 0}, "week4": {"eligible": 0, "returned": 0}}
    for r in rows:
        for k in ("signed_up", "ran", "came_back"):
            total[k] += r[k]
        for k in WINDOWS:
            for f in ("eligible", "returned"):
                total[k][f] += r[k][f]
    return {"weeks": rows, "total": total, "as_of": today.isoformat()}


def return_funnel(db, now: datetime | None = None, weeks: int = WEEKS) -> dict:
    """Read the window's sign-ups and their active days, then build()."""
    now = now or datetime.now(timezone.utc)
    today = now.date()
    start = today - timedelta(days=today.weekday()) - timedelta(weeks=weeks - 1)
    since = datetime(start.year, start.month, start.day, tzinfo=timezone.utc)

    users = (db.collection("users").where(filter=FieldFilter("createdAt", ">=", since))
             .select(["createdAt", "activeDays", "role"]).stream())
    people: dict[str, dict] = {}
    for snap in users:
        u = snap.to_dict() or {}
        joined = _day(u.get("createdAt"))
        if joined is None or u.get("role") == "admin":
            continue
        days = {d for d in (_day(x) for x in (u.get("activeDays") or [])) if d}
        people[snap.id] = {"joined": joined, "days": days}

    if people and since < ACTIVE_DAYS_FROM:
        runs = (db.collection("runs").where(filter=FieldFilter("createdAt", ">=", since))
                .where(filter=FieldFilter("createdAt", "<", ACTIVE_DAYS_FROM))
                .select(["uid", "createdAt"]).stream())
        for snap in runs:
            r = snap.to_dict() or {}
            p, d = people.get(r.get("uid")), _day(r.get("createdAt"))
            if p and d:
                p["days"].add(d)

    out = build(list(people.values()), today=today)
    out["windows"] = {k: list(v) for k, v in WINDOWS.items()}
    return out
