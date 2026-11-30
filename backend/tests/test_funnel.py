"""The return funnel (funnel.py) and who may read it, on fakes; the queries
themselves run against the emulator in test_funnel_firestore.py."""

from datetime import date, timedelta

import funnel
from api import core
from tests.test_routes import ADMIN, AUTH, FREE, api  # noqa: F401 — the fixture

TODAY = date(2026, 12, 30)  # a Wednesday


def person(joined, *offsets):
    return {"joined": joined, "days": {joined + timedelta(days=o) for o in offsets}}


def test_weeks_group_by_signup_monday_and_count_each_step():
    mon = date(2026, 11, 2)
    out = funnel.build([
        person(mon, 0, 8, 22),           # ran, came back, week 2 and week 4
        person(mon + timedelta(days=3), 0),  # ran once, never came back
        person(mon + timedelta(days=6)),     # signed up, never ran
        person(date(2026, 11, 9), 1, 25),  # next week: back the next day and in week 4
    ], today=TODAY)
    first, second = out["weeks"][1], out["weeks"][0]
    assert first["week"] == "2026-11-02" and second["week"] == "2026-11-09"
    assert (first["signed_up"], first["ran"], first["came_back"]) == (3, 2, 1)
    assert first["week2"] == {"eligible": 3, "returned": 1}
    assert first["week4"] == {"eligible": 3, "returned": 1}
    assert second["week4"] == {"eligible": 1, "returned": 1} and second["week2"]["returned"] == 0
    assert out["total"]["signed_up"] == 4 and out["total"]["week4"] == {"eligible": 4, "returned": 2}


def test_a_young_cohort_is_not_yet_counted_rather_than_counted_as_gone():
    joined = TODAY - timedelta(days=20)
    out = funnel.build([person(joined, 0, 9)], today=TODAY)
    row = out["weeks"][0]
    assert row["week2"] == {"eligible": 1, "returned": 1}
    assert row["week4"] == {"eligible": 0, "returned": 0}  # day 27 has not come yet


def test_days_read_from_timestamps_or_strings():
    from datetime import datetime, timezone

    assert funnel._day(datetime(2026, 12, 1, 23, 0, tzinfo=timezone.utc)) == date(2026, 12, 1)
    assert funnel._day("2026-12-01") == date(2026, 12, 1)
    assert funnel._day("nope") is None and funnel._day(None) is None


def test_only_an_admin_reads_it(api, monkeypatch):  # noqa: F811
    client, state = api
    monkeypatch.setattr(funnel, "return_funnel", lambda db: {"weeks": [], "total": {}, "as_of": "x"})
    assert client.get("/api/admin/funnel", headers=AUTH).status_code == 403
    state["profile"] = dict(ADMIN)
    assert client.get("/api/admin/funnel", headers=AUTH).json()["as_of"] == "x"


def test_a_run_adds_today_to_active_days_once(api):  # noqa: F811
    assert "activeDays" in core.active_today({})
    today = core.datetime.now(core.timezone.utc).strftime("%Y-%m-%d")
    assert core.active_today({"activeDays": [today]}) == {}
    assert FREE.get("activeDays") is None
