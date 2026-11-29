"""Close bundles: one document per ticker that the index scan reads in place
of every year document (price_store.py, planning/DATA.md "Close bundles").

The rule they must keep is the year documents' own: closes from two
downloads never meet. A bundle is made from one write, in the same commit,
and claims only that write's years, so anything it cannot answer falls
through to the year documents and their checks.
"""

from datetime import datetime, timezone

import pandas as pd
import pytest

import data
from price_store import (
    BUNDLES,
    FirestorePriceStore,
    MemoryPriceStore,
    bundle_from_docs,
    bundle_to_frame,
    doc_to_frame,
)
from tests.test_data import _bars

NOW = datetime(2026, 9, 14, 12, 0, tzinfo=timezone.utc)


@pytest.fixture
def store(monkeypatch):
    s = MemoryPriceStore()
    data.configure_store(s)
    data._cache.clear()
    monkeypatch.setattr(data, "_now", lambda: NOW)

    def no_yahoo(*a):
        raise AssertionError("must not call the provider")

    monkeypatch.setattr(data, "_download", no_yahoo)
    yield s
    data.configure_store(None)
    data._cache.clear()


def _write(store, ticker, seed=0, lo=2005, hi=2026, start="2005-01-01", now=NOW):
    df = _bars(start, "2026-09-14", seed=seed)
    store.put_many(data.docs_for(ticker, df, lo, hi, now=now))


def _year_path(tickers, start, end):
    """cached_ohlcv_many as it was before bundles: the year documents only."""
    store = data._get_store()
    saved = dict(store._bundles)
    store._bundles.clear()
    try:
        return data.cached_ohlcv_many(tickers, start, end)
    finally:
        store._bundles.update(saved)


def test_a_bundle_holds_exactly_the_closes_of_its_year_documents(store):
    _write(store, "AAA", start="2012-06-01")  # 2005-2011 are known-empty years
    docs = list(store.get_many("AAA", list(range(2005, 2027))).values())
    want = pd.concat([doc_to_frame(d) for d in sorted(docs, key=lambda d: d["year"])])["Close"]
    got = bundle_to_frame(store.get_bundles(["AAA"])["AAA"])["Close"]
    assert got.index.equals(want.index)
    assert (got.to_numpy() == want.to_numpy()).all()  # bit for bit, not approximately
    assert store.get_bundles(["AAA"])["AAA"]["years"] == list(range(2005, 2027))


@pytest.mark.parametrize("start,end", [
    ("2020-01-01", "2026-01-01"),
    ("2016-03-15", "2026-09-14"),
    ("2005-01-01", "2006-01-01"),
    ("2026-01-01", "2026-09-01"),
])
def test_the_scan_read_is_the_same_with_or_without_bundles(store, start, end):
    for i, t in enumerate(["AAA", "BBB", "CCC"]):
        _write(store, t, seed=i)
    with_bundles = data.cached_ohlcv_many(["AAA", "BBB", "CCC"], start, end)
    without = _year_path(["AAA", "BBB", "CCC"], start, end)
    for t in ["AAA", "BBB", "CCC"]:
        assert with_bundles[t]["Close"].equals(without[t]["Close"])
        assert with_bundles[t].attrs["data_source"] == "cache"


def test_the_scan_reads_bundles_and_not_year_documents(store, monkeypatch):
    for i, t in enumerate(["AAA", "BBB"]):
        _write(store, t, seed=i)

    def refuse(*a, **k):
        raise AssertionError("year documents read although every bundle covers the range")

    monkeypatch.setattr(store, "get_for_tickers", refuse)
    out = data.cached_ohlcv_many(["AAA", "BBB"], "2020-01-01", "2026-01-01")
    assert all(not isinstance(v, data.NotCachedError) for v in out.values())


def test_a_later_write_of_one_year_replaces_the_bundle_and_two_downloads_never_meet(store):
    """The year documents' rule, kept: after a one-year rewrite from a new
    download, a range across it is not served from either copy."""
    _write(store, "AAA")
    later = datetime(2026, 9, 15, 12, 0, tzinfo=timezone.utc)
    df = _bars("2020-01-01", "2021-01-01", seed=9)
    store.put_many(data.docs_for("AAA", df, 2020, 2020, now=later))
    assert store.get_bundles(["AAA"])["AAA"]["years"] == [2020]
    out = data.cached_ohlcv_many(["AAA"], "2019-01-01", "2022-01-01")
    assert isinstance(out["AAA"], data.NotCachedError)
    assert isinstance(_year_path(["AAA"], "2019-01-01", "2022-01-01")["AAA"], data.NotCachedError)


def test_a_write_of_two_batches_leaves_no_bundle(store):
    _write(store, "AAA")
    docs = list(store.get_many("AAA", [2019, 2020]).values())
    docs[0] = {**docs[0], "batch": "older"}
    store.put_many(docs)
    assert store.get_bundles(["AAA"]) == {}
    assert bundle_from_docs(docs) is None


def test_a_bundle_from_another_provider_is_not_used(store, monkeypatch):
    _write(store, "AAA")
    b = store.get_bundles(["AAA"])["AAA"]
    store._bundles["AAA"] = {**b, "provider": "someone-else"}
    calls = []
    real = store.get_for_tickers
    monkeypatch.setattr(store, "get_for_tickers", lambda *a, **k: calls.append(a) or real(*a, **k))
    data.cached_ohlcv_many(["AAA"], "2020-01-01", "2026-01-01")
    assert calls, "fell through to the year documents"


def test_a_ticker_without_a_bundle_still_reads_from_year_documents(store):
    _write(store, "AAA")
    _write(store, "BBB", seed=1)
    del store._bundles["BBB"]  # written before bundles existed
    out = data.cached_ohlcv_many(["AAA", "BBB", "ZZZ"], "2020-01-01", "2026-01-01")
    assert not isinstance(out["BBB"], data.NotCachedError)
    assert isinstance(out["ZZZ"], data.NotCachedError)


# --- Firestore: the bundle goes in the same commit as its year documents ----

class _Batch:
    def __init__(self, log):
        self.log = log

    def set(self, ref, value):
        self.log.append(("set", ref.path))

    def delete(self, ref):
        self.log.append(("delete", ref.path))

    def commit(self):
        self.log.append(("commit",))


class _Ref:
    def __init__(self, path):
        self.path = path


class _Col:
    def __init__(self, name):
        self.name = name

    def document(self, doc_id):
        return _Ref(f"{self.name}/{doc_id}")


class _Db:
    def __init__(self):
        self.log = []

    def batch(self):
        return _Batch(self.log)

    def collection(self, name):
        return _Col(name)


def _firestore_store():
    s = FirestorePriceStore.__new__(FirestorePriceStore)
    s._db = _Db()
    s._col = s._db.collection("prices")
    return s


def test_firestore_writes_the_bundle_in_the_same_commit():
    s = _firestore_store()
    df = _bars("2024-01-01", "2026-01-01")
    s.put_many(data.docs_for("BRK/B", df, 2024, 2025, now=NOW))
    log = s._db.log
    assert log[-1] == ("commit",) and log.count(("commit",)) == 1
    assert ("set", f"{BUNDLES}/BRK_B") in log


def test_firestore_removes_the_bundle_when_a_write_is_two_batches():
    s = _firestore_store()
    docs = data.docs_for("AAA", _bars("2024-01-01", "2026-01-01"), 2024, 2025, now=NOW)
    docs[0] = {**docs[0], "batch": "older"}
    s.put_many(docs)
    assert ("delete", f"{BUNDLES}/AAA") in s._db.log
