"""The author's daily report (digest.py): what it says, when it says
"needs a look", and that it never fails the nightly load. On fakes; the
Firestore reads are checked against the emulator in test_digest_firestore."""

from datetime import datetime, timedelta, timezone

import digest

NOW = datetime(2026, 12, 2, 22, 50, tzinfo=timezone.utc)
LOAD = {"tickers": 700, "written": 699, "failed": 1, "duration_s": 1260.0,
        "failures": [{"ticker": "ZZZ", "reason": "download: no data"}]}
ALERTS = {"alerts": 3, "events": 2, "emails": 1, "send_failed": 0, "over_cap": 0, "sending": True}
ACT = {"signups": 2, "active": 4, "runs": 9, "jobs": {"done": 5}}
ERRS = {"count": 0, "capped": False, "samples": [], "project": "p"}


def report(**over):
    kw = {"day": "2026-12-02", "load": LOAD, "alerts": ALERTS, "alerts_error": None, "act": ACT, "errs": ERRS}
    return digest.compose(**{**kw, **over})


def test_a_good_day_says_ok_with_the_numbers():
    subject, body = report()
    assert subject == "Finertia daily, 2026-12-02: OK"
    assert "699 of 700 stocks updated, 1 failed, in 21 min" in body
    assert "ZZZ: download: no data" in body
    assert "3 active, 2 changes found, 1 email(s) sent." in body
    assert "2 new sign-up(s), 4 member(s) ran something, 9 saved run(s)." in body
    assert "Queued jobs: 5 done." in body
    assert "0 error line(s)." in body
    assert "If one morning it does not arrive, the nightly job did not run." in body


def test_each_kind_of_trouble_makes_it_need_a_look():
    cases = [
        ({"load": None}, "The price load did not report."),
        ({"load": {**LOAD, "failed": 100}}, "failed for 100 of 700 stocks"),
        ({"alerts_error": "RuntimeError: smtp down"}, "The evening alerts crashed."),
        ({"alerts": {**ALERTS, "send_failed": 2}}, "2 alert email(s) could not be sent."),
        ({"alerts": {**ALERTS, "over_cap": 1}}, "over the daily email cap"),
        ({"act": {**ACT, "jobs": {"done": 1, "failed": 3}}}, "3 queued job(s) failed."),
        ({"errs": None}, "The error logs could not be read."),
        ({"errs": {**ERRS, "count": 100, "capped": True, "samples": ["boom"]}}, "logged 100 or more error(s)."),
    ]
    for over, said in cases:
        subject, body = report(**over)
        assert subject.endswith("needs a look"), over
        assert said in body, (over, body)


def test_a_few_failed_stocks_are_routine():
    assert report(load={**LOAD, "failed": 30})[0].endswith("OK")  # 30 of 700 is under 5%


def test_errors_are_read_from_the_logs_api_and_summarised():
    class Session:
        def post(self, url, json, timeout):
            self.sent = json

            class R:
                @staticmethod
                def raise_for_status():
                    pass

                @staticmethod
                def json():
                    return {"entries": [{"textPayload": "Traceback (most recent call last):\n  x"},
                                        {"jsonPayload": {"message": "job failed"}},
                                        {"textPayload": "Traceback (most recent call last):\n  y"}]}
            return R()

    s = Session()
    out = digest.errors(NOW, session=s, project="proj")
    assert out == {"count": 3, "capped": False, "project": "proj",
                   "samples": ["Traceback (most recent call last):", "job failed"]}
    assert s.sent["resourceNames"] == ["projects/proj"] and 'severity>=ERROR' in s.sent["filter"]
    assert 'timestamp>="2026-12-01T22:50:00Z"' in s.sent["filter"]


def test_logs_that_cannot_be_read_say_so_instead_of_none():
    class Broken:
        def post(self, *a, **k):
            raise PermissionError("403")

    assert digest.errors(NOW, session=Broken(), project="p") is None


def test_send_daily_sends_to_support_and_never_raises(monkeypatch):
    sent = []
    monkeypatch.setattr(digest, "activity", lambda db, now: ACT)
    out = digest.send_daily(LOAD, ALERTS, db=object(), now=NOW, send=lambda *a: sent.append(a),
                            read_errors=lambda now: ERRS)
    assert out == {"sent": True, "subject": "Finertia daily, 2026-12-02: OK"}
    to, subject, body = sent[0]
    assert to == "support@hulage.in" and "Prices" in body

    # Activity unreadable: still sent, and it needs no look for that alone.
    monkeypatch.setattr(digest, "activity", lambda db, now: (_ for _ in ()).throw(RuntimeError("x")))
    assert digest.send_daily(LOAD, ALERTS, db=object(), now=NOW, send=lambda *a: sent.append(a),
                             read_errors=lambda now: ERRS)["sent"] is True
    assert "Could not be read." in sent[-1][2]

    # The sender itself failing: reported, not raised.
    def down(*a):
        raise OSError("smtp down")

    assert digest.send_daily(LOAD, ALERTS, db=object(), now=NOW, send=down,
                             read_errors=lambda now: ERRS) == {"sent": False, "subject": None}


def test_off_or_dry_run_prints_instead_of_sending(monkeypatch, capsys):
    monkeypatch.setattr(digest, "activity", lambda db, now: ACT)
    sent = []
    monkeypatch.setenv("DIGEST", "off")
    out = digest.send_daily(LOAD, ALERTS, db=object(), now=NOW, send=lambda *a: sent.append(a),
                            read_errors=lambda now: ERRS)
    assert out["sent"] is False and sent == [] and "Finertia daily" in capsys.readouterr().out


def test_the_report_names_no_member():
    _, body = report()
    assert "@" not in body.replace("support@", "")


def test_mondays_report_covers_the_weekend(monkeypatch):
    monday = datetime(2026, 12, 14, 22, 50, tzinfo=timezone.utc)
    assert [digest.days_covered(monday + timedelta(days=n)) for n in range(5)] == [3, 1, 1, 1, 1]
    monkeypatch.setattr(digest, "activity", lambda db, now: ACT)
    sent = []
    digest.send_daily(LOAD, ALERTS, db=object(), now=monday, send=lambda *a: sent.append(a),
                      read_errors=lambda now: ERRS)
    assert "People (last 3 days" in sent[0][2] and "Errors (last 3 days)" in sent[0][2]
    assert "last 24 hours" in report()[1]
