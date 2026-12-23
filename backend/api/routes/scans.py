"""POST /scan: one strategy across a tracked index or one of the user's
watchlists (scan.py, planning/DATA.md)."""

import time
from typing import Optional

from fastapi import APIRouter, Header, HTTPException

import jobs
from api import core
from api.core import enforce_quota, inject_user, record_run, scan_limiter
from data import PARTIAL_YEAR_TTL, NotCachedError, _MemoryCache, cached_ohlcv_many
from scan import scan_one, summarise
from api.routes import watchlists
from schemas import WATCHLIST, ScanRequest
from timing import step
import universes

router = APIRouter()

# The indexes a scan may cover — every tracked list.
SCANNABLE = ("nifty50", "niftynext50", "nasdaq100", "sp500", "nifty50_history", "niftynext50_history")

UNPRICED = "no longer priced by Yahoo (merged or delisted), so it is missing from this scan"

# Closes only, keyed (ticker, start, end): ten years of one stock is ~20 kB,
# so three S&P 500 scans' worth fits in ~30 MB. Separate from data.py's L1 so
# a scan never evicts the frames backtests are using. Six hours, like L1: the
# nightly load is the only thing that changes these prices.
_closes = _MemoryCache(max_entries=1600, ttl_seconds=PARTIAL_YEAR_TTL.total_seconds())


@router.post("/scan")
def run_scan(req: ScanRequest, authorization: Optional[str] = Header(None)):
    """The strategy on every stock in the index, with luck-corrected counts.

    Counts as one run against the monthly allowance, like one backtest. Not
    saved to history. Prices come from the nightly store only — a scan never
    calls Yahoo; a stock missing from the store is listed as skipped.
    """
    user = _admit(authorization, req)
    return _scan(req, user["uid"], user["profile"])


def _admit(authorization, req):
    """Every check a scan passes before it runs. A watchlist is checked here
    too, so someone else's list is refused before any job is made."""
    user = inject_user(authorization, limit=(scan_limiter, "scans", 1))
    enforce_quota(user)
    if req.universe == WATCHLIST:
        watchlists.owned(core.get_db(), user["uid"], req.watchlist_id)
    return user


def _scan(req: ScanRequest, uid: str, profile: dict) -> dict:
    started = time.time()

    if req.universe == WATCHLIST:
        # The caller's own list; someone else's id is a 404 (watchlists.owned).
        _, wl = watchlists.owned(core.get_db(), uid, req.watchlist_id)
        universe = {"title": wl["name"], "as_of": str(wl.get("updatedAt") or "")[:10], "tickers": wl["tickers"]}
    else:
        universe = universes.load(req.universe)
    tickers = universe["tickers"]
    # One task per row: (ticker, member_from, member_to). A today's-list scan
    # tests each stock over the whole range; a point-in-time scan tests each
    # company only while it was a member, one row per membership spell.
    tasks, unpriced = [(t, None, None) for t in tickers], []
    if "companies" in universe:
        tasks = []
        for c in universe["companies"]:
            for a, b in c["spells"]:
                lo, hi = max(a, req.start), min(b or req.end, req.end)
                if lo >= hi:
                    continue
                if not c["priced"]:
                    unpriced.append({"ticker": c["ticker"], "name": c["name"], "member_from": lo, "member_to": hi})
                    continue
                tasks.append((c["ticker"], lo, hi))
        tickers = sorted({t for t, _, _ in tasks})

    # Closes already in this instance's scan cache; the rest in one batched
    # read from the store.
    frames, missing = {}, []
    for t in tickers:
        hit = _closes.get((t, req.start, req.end))
        if hit is not None:
            frames[t] = hit
        else:
            missing.append(t)
    if missing:
        for t, df in cached_ohlcv_many(missing, req.start, req.end).items():
            if isinstance(df, NotCachedError):
                frames[t] = df
                continue
            closes = df[["Close"]].copy()
            closes.attrs = dict(df.attrs)
            _closes.put((t, req.start, req.end), closes)
            frames[t] = closes

    rows = []
    with step("scan_compute"):
        for t, lo, hi in tasks:
            df = frames[t]
            if isinstance(df, NotCachedError):
                rows.append({"ticker": t, "status": "skipped", "reason": str(df)})
            else:
                rows.append(scan_one(req, t, df, lo, hi))
        rows += [{**u, "status": "skipped", "reason": UNPRICED} for u in unpriced]
    summary = summarise(rows)
    if summary["ran"] == 0:
        raise HTTPException(status_code=503, detail="No stored prices for this index and range yet.")

    db = core.get_db()
    batch = db.batch()
    record_run(db, uid, profile, batch=batch)
    batch.commit()

    return {
        "universe": req.universe,
        "universe_title": universe["title"],
        "universe_as_of": universe["as_of"],
        # How the stocks were chosen: today's list (the survivorship shortcut
        # the research paper measures), members at the time, or the user's own.
        "membership": ("watchlist" if req.universe == WATCHLIST
                       else "point_in_time" if "companies" in universe else "todays_list"),
        "unpriced": unpriced,
        "strategy": req.strategy,
        "start": req.start,
        "end": req.end,
        "summary": summary,
        "rows": rows,
        "duration_ms": int((time.time() - started) * 1000),
    }


# ------------------------------------------------------------ as a queued job
#
# The same checks and the same work, run from the job queue (jobs.py); the
# page asks GET /jobs/{id} for the answer. POST /scan stays for open pages.


def _scan_job(request: dict, uid: str) -> dict:
    return _scan(ScanRequest(**request), uid, core.get_user_profile(uid) or {})


jobs.HANDLERS["scan"] = _scan_job


@router.post("/jobs/scan", status_code=202)
def start_scan(req: ScanRequest, authorization: Optional[str] = Header(None)):
    """POST /scan as a job: answered at once; the result arrives on
    GET /jobs/{id}. Under JOB_QUEUE=sync it is already done."""
    user = _admit(authorization, req)
    return jobs.start(core.get_db(), user["uid"], "scan", req.model_dump(mode="json"))
