"""POST /jobs/scorecard: your rule's scorecard, as one queued job.

One click runs the backtest, the validation and both Nifty 50 scans (today's
list and the members at the time) for the run on screen, and returns the
card's lines (scorecard.py builds every line, as it does for the course).

It costs one validation and one run, whatever happens inside: the two scans
record nothing of their own, and the run is recorded once, only when the
whole card is done. A failed job gives the validation back and records no
run. Rate-limited like a validation (validate_limiter, one token); the scan
limiter is not touched.
"""

import time
from typing import Optional

from fastapi import APIRouter, Header, HTTPException

import jobs
import scorecard
from api import core
from api.core import (
    check_validation_allowed,
    enforce_quota,
    give_back_validation_slot,
    inject_user,
    record_run,
    take_validation_slot,
    validate_limiter,
    with_allowance,
)
from api.routes.backtests import _compute
from api.routes.scans import compute_scan
from api.routes.validations import _validate_single
from api.simulation import load_prices
from fees import INDIAN_SUFFIXES
from schemas import ScanRequest, ValidateRequest

router = APIRouter()

KIND = "scorecard"
# The two lists every card scans, whichever stock it is for.
TODAY, MEMBERS = "nifty50", "nifty50_history"
NOT_INDIAN = "The scorecard is for Indian stocks only (symbols ending .NS or .BO)."
# The validation's own knobs; a scan has no use for them.
_VALIDATION_ONLY = ("ticker", "split_ratio", "permutation_trials", "rolling_folds")


def _admit(authorization, req: ValidateRequest):
    """Every refusal before the job exists, in the contract's order; the
    validation slot is taken last, so a refusal costs nothing."""
    user = inject_user(authorization, limit=(validate_limiter, "validation runs", 1))
    check_validation_allowed(user)
    if not req.ticker.upper().endswith(INDIAN_SUFFIXES):
        raise HTTPException(status_code=400, detail=NOT_INDIAN)
    enforce_quota(user)
    return user, take_validation_slot(user)


def scan_request(req: ValidateRequest, universe: str) -> ScanRequest:
    """The scan of `universe` with the same strategy, rule, dates, costs,
    sides and risk settings as the run on screen."""
    fields = {k: v for k, v in req.model_dump(mode="json").items() if k not in _VALIDATION_ONLY}
    return ScanRequest(**fields, universe=universe)


def build_card(req: ValidateRequest, uid: str) -> dict:
    """The card's work: raises HTTPException (400 / 503) for a failure the
    owner should read, which fails the whole job; there is no partial card."""
    started = time.time()
    prices = load_prices(req)
    metrics, full = _compute(req, prices)
    validation = _validate_single(req)
    today = compute_scan(scan_request(req, TODAY), uid)
    members = compute_scan(scan_request(req, MEMBERS), uid)
    return {
        "ticker": req.ticker, "start": req.start, "end": req.end,
        "strategy": req.strategy, "rule": req.rule,
        "holding": scorecard.holding_line(metrics, full),
        "verdict": {**scorecard.verdict_card(validation), **scorecard.earlier_later(validation)},
        "today": scorecard.scan_line(today),
        "members": scorecard.scan_line(members),
        "cost": scorecard.cost_line(full["cost_sensitivity"]),
        "duration_ms": int((time.time() - started) * 1000),
    }


def _run(request: dict, uid: str) -> dict:
    return build_card(ValidateRequest(**request), uid)


def _done(uid: str, result: dict, slot) -> dict:
    """One run, recorded once, for free and unlimited accounts alike
    (record_run also marks the day active)."""
    record_run(core.get_db(), uid, core.get_user_profile(uid) or {})
    return with_allowance(result, slot)


def _give_back(uid: str, slot) -> None:
    give_back_validation_slot({"uid": uid}, slot)


jobs.HANDLERS[KIND] = _run
jobs.ON_DONE[KIND] = _done
jobs.ON_FAIL[KIND] = _give_back


@router.post("/jobs/scorecard", status_code=202)
def start_scorecard(req: ValidateRequest, authorization: Optional[str] = Header(None)):
    """Your rule's scorecard as a job: answered at once with the job; the
    card arrives on GET /jobs/{id}. Indian stocks only. Costs one validation
    and one run, taken only when the card is done."""
    user, slot = _admit(authorization, req)
    return jobs.start(core.get_db(), user["uid"], KIND, req.model_dump(mode="json"), slot)
