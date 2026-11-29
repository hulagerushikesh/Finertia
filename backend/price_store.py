"""Where a year of prices lives between requests.

Cloud Run runs at min-instances 0, so the in-memory dict in data.py is empty
on every scale-from-zero and each first request pays a yfinance round trip —
and yfinance is the flakiest dependency the product has. This is the second
tier: one Firestore document per (ticker, year), read through the Admin SDK,
so a cold instance can serve a five-year backtest without touching Yahoo.

Two stores share one interface. `MemoryPriceStore` is what tests and a
credential-less dev machine get; `FirestorePriceStore` is production. data.py
never imports firebase itself, which keeps it importable and testable with no
credentials in the environment.

The document shape is columnar — parallel arrays, one per OHLCV column — so a
year of daily bars is ~15 kB, well under Firestore's 1 MB ceiling and cheap
to read as a single fetch.
"""

from __future__ import annotations

from typing import Protocol

import numpy as np
import pandas as pd

COLLECTION = "prices"
COLUMNS = ["Open", "High", "Low", "Close", "Volume"]

# One document per ticker holding every close of its last write, packed as
# bytes (planning/DATA.md, "Close bundles"). The index scan reads these: an
# S&P 500 scan was ~5,500 year documents and ~2.7 million list values to
# decode, which is what most of a first scan's 15 s on Cloud Run was spent
# on. As bundles it is ~500 documents and two byte strings each.
BUNDLES = "price_bundles"


def _bundle_id(ticker: str) -> str:
    return ticker.upper().replace("/", "_")


def doc_id(ticker: str, year: int) -> str:
    # Firestore forbids "/" in an id; every other character a Yahoo symbol
    # uses (^, -, =, .) is allowed as-is.
    return f"{ticker.upper().replace('/', '_')}_{year}"


def frame_to_doc(ticker: str, year: int, frame: pd.DataFrame, *, batch: str,
                 complete: bool, fetched_at: str, provider: str = "yfinance") -> dict:
    """Serialise one year's bars. Dates as ISO strings, columns as plain lists.

    `provider` names the vendor the bars came from (price_providers.py). Docs
    written before it existed have no field and are yfinance's.
    """
    return {
        "ticker": ticker.upper(),
        "year": year,
        "batch": batch,
        "provider": provider,
        "complete": complete,
        "fetched_at": fetched_at,
        "dates": [d.strftime("%Y-%m-%d") for d in frame.index],
        **{c.lower(): [float(v) for v in frame[c].tolist()] for c in COLUMNS},
    }


def doc_to_frame(doc: dict) -> pd.DataFrame:
    # A doc read with a field mask (the scan reads closes only) has just the
    # columns it asked for.
    frame = pd.DataFrame(
        {c: doc[c.lower()] for c in COLUMNS if c.lower() in doc},
        index=pd.to_datetime(doc["dates"]),
    )
    frame.index.name = "Date"
    return frame


def bundle_from_docs(docs: list[dict]) -> dict | None:
    """The close bundle for one ticker's write, or None when the write is not
    one batch from one provider (then there is no single download to bundle).

    A bundle is written in the same commit as the year documents it was made
    from and replaces the previous one, so it only ever claims the years of
    the latest write — the years whose documents hold exactly these closes.
    """
    if not docs or len({d["batch"] for d in docs}) != 1:
        return None
    if len({d.get("provider", "yfinance") for d in docs}) != 1:
        return None
    ordered = sorted(docs, key=lambda d: d["year"])
    days = [
        pd.to_datetime(d["dates"]).values.astype("datetime64[D]").astype(np.int64)
        for d in ordered
    ]
    closes = [np.asarray(d["close"], dtype=np.float64) for d in ordered]
    first = ordered[0]
    return {
        "ticker": first["ticker"].upper(),
        "batch": first["batch"],
        "provider": first.get("provider", "yfinance"),
        "fetched_at": first["fetched_at"],
        "years": [int(d["year"]) for d in ordered],
        "dates": np.concatenate(days).astype("<i4").tobytes(),
        "close": np.concatenate(closes).astype("<f8").tobytes(),
    }


def bundle_to_frame(bundle: dict) -> pd.DataFrame:
    """A bundle as doc_to_frame gives the same years read closes-only."""
    days = np.frombuffer(bundle["dates"], dtype="<i4").astype("datetime64[D]")
    frame = pd.DataFrame(
        {"Close": np.frombuffer(bundle["close"], dtype="<f8").astype(np.float64)},
        index=pd.DatetimeIndex(days.astype("datetime64[ns]")),
    )
    frame.index.name = "Date"
    return frame


def _bundles_for(docs: list[dict]) -> dict[str, dict | None]:
    """{ticker: bundle or None} for every ticker in one put_many."""
    by_ticker: dict[str, list[dict]] = {}
    for d in docs:
        by_ticker.setdefault(d["ticker"].upper(), []).append(d)
    return {t: bundle_from_docs(ds) for t, ds in by_ticker.items()}


class PriceStore(Protocol):
    def get_many(self, ticker: str, years: list[int]) -> dict[int, dict]:
        """Return {year: doc} for every year that exists; missing years absent."""

    def put_many(self, docs: list[dict]) -> None: ...

    def get_for_tickers(
        self, tickers: list[str], years: list[int], closes_only: bool = False
    ) -> dict[str, dict[int, dict]]:
        """{ticker: {year: doc}} for many tickers at once (the index scan).
        `closes_only` may drop the other price columns from each doc."""

    def years_for(self, ticker: str) -> list[int]:
        """Every year cached for this ticker, in any batch."""

    def get_bundles(self, tickers: list[str]) -> dict[str, dict]:
        """{ticker: close bundle} for the tickers that have one."""


class MemoryPriceStore:
    """Dict-backed store. Process-local, so it behaves exactly like having no
    second tier — which is the right behaviour for tests and local dev."""

    def __init__(self) -> None:
        self._docs: dict[str, dict] = {}
        self._bundles: dict[str, dict] = {}

    def get_bundles(self, tickers: list[str]) -> dict[str, dict]:
        return {t.upper(): self._bundles[t.upper()] for t in tickers if t.upper() in self._bundles}

    def get_many(self, ticker: str, years: list[int]) -> dict[int, dict]:
        out = {}
        for y in years:
            d = self._docs.get(doc_id(ticker, y))
            if d is not None:
                out[y] = d
        return out

    def put_many(self, docs: list[dict]) -> None:
        for d in docs:
            self._docs[doc_id(d["ticker"], d["year"])] = d
        for t, bundle in _bundles_for(docs).items():
            if bundle is None:
                self._bundles.pop(t, None)
            else:
                self._bundles[t] = bundle

    def get_for_tickers(
        self, tickers: list[str], years: list[int], closes_only: bool = False
    ) -> dict[str, dict[int, dict]]:
        return {t: self.get_many(t, years) for t in tickers}

    def years_for(self, ticker: str) -> list[int]:
        t = ticker.upper()
        return sorted(d["year"] for d in self._docs.values() if d["ticker"] == t)

    def clear(self) -> None:
        self._docs.clear()
        self._bundles.clear()


class FirestorePriceStore:
    """Production store. Imports firebase lazily so the module — and data.py —
    stay importable without credentials."""

    def __init__(self) -> None:
        from firebase_admin_init import get_db  # noqa: PLC0415 — deliberate

        self._db = get_db()
        self._col = self._db.collection(COLLECTION)

    def get_many(self, ticker: str, years: list[int]) -> dict[int, dict]:
        refs = [self._col.document(doc_id(ticker, y)) for y in years]
        out = {}
        # get_all is one round trip for the whole span, not one per year.
        for snap in self._db.get_all(refs):
            if snap.exists:
                d = snap.to_dict()
                out[int(d["year"])] = d
        return out

    def get_for_tickers(
        self, tickers: list[str], years: list[int], closes_only: bool = False
    ) -> dict[str, dict[int, dict]]:
        # An S&P 500 scan is ~5,000 documents. Read them in chunks of a few
        # hundred, eight chunks at a time, and with `closes_only` ask Firestore
        # for the close column alone — the other four are most of each doc's
        # bytes, and a scan never looks at them.
        from concurrent.futures import ThreadPoolExecutor  # noqa: PLC0415

        fields = (
            ["ticker", "year", "batch", "provider", "complete", "fetched_at", "dates", "close"]
            if closes_only
            else None
        )
        refs = [self._col.document(doc_id(t, y)) for t in tickers for y in years]
        chunks = [refs[i : i + 250] for i in range(0, len(refs), 250)]

        def read(chunk):
            return [s.to_dict() for s in self._db.get_all(chunk, field_paths=fields) if s.exists]

        out: dict[str, dict[int, dict]] = {t.upper(): {} for t in tickers}
        with ThreadPoolExecutor(max_workers=8) as pool:
            for docs in pool.map(read, chunks):
                for d in docs:
                    out.setdefault(d["ticker"], {})[int(d["year"])] = d
        return out

    def put_many(self, docs: list[dict]) -> None:
        # The bundle goes in the same commit as its year documents, so the two
        # can never disagree; a write that is not one batch removes it.
        batch = self._db.batch()
        for d in docs:
            batch.set(self._col.document(doc_id(d["ticker"], d["year"])), d)
        for t, bundle in _bundles_for(docs).items():
            ref = self._db.collection(BUNDLES).document(_bundle_id(t))
            if bundle is None:
                batch.delete(ref)
            else:
                batch.set(ref, bundle)
        batch.commit()

    def get_bundles(self, tickers: list[str]) -> dict[str, dict]:
        from concurrent.futures import ThreadPoolExecutor  # noqa: PLC0415

        col = self._db.collection(BUNDLES)
        refs = [col.document(_bundle_id(t)) for t in tickers]
        chunks = [refs[i : i + 100] for i in range(0, len(refs), 100)]

        def read(chunk):
            return [s.to_dict() for s in self._db.get_all(chunk) if s.exists]

        out: dict[str, dict] = {}
        with ThreadPoolExecutor(max_workers=8) as pool:
            for docs in pool.map(read, chunks):
                for d in docs:
                    out[d["ticker"].upper()] = d
        return out

    def years_for(self, ticker: str) -> list[int]:
        # Single-field equality needs no composite index. Only the year field
        # is read back, so listing a ticker with thirty cached years is cheap.
        from google.cloud.firestore_v1.base_query import FieldFilter  # noqa: PLC0415

        q = self._col.where(filter=FieldFilter("ticker", "==", ticker.upper())).select(["year"])
        return sorted(int(s.get("year")) for s in q.stream())
