"""Reading a job, and the queue's call to run one (jobs.py)."""

from typing import Optional

from fastapi import APIRouter, Header, HTTPException

import jobs
from api import core
from api.core import inject_user

router = APIRouter()


@router.get("/jobs/{job_id}")
def get_job(job_id: str, authorization: Optional[str] = Header(None)):
    """The caller's own job: its status, and its result once done."""
    user = inject_user(authorization)
    return jobs.view(job_id, jobs.get_owned(core.get_db(), user["uid"], job_id))


@router.post("/internal/jobs/{job_id}", include_in_schema=False)
def run_job(job_id: str, authorization: Optional[str] = Header(None)):
    """Cloud Tasks runs a job here. Anyone else is refused, and in every
    mode but `cloudtasks` this endpoint does nothing.

    Answers 200 whatever the job's outcome, so the queue does not retry a
    job that failed on its own terms; only a crash of this handler (a 500)
    makes it try again.
    """
    if not jobs.caller_is_the_queue(authorization):
        raise HTTPException(status_code=403, detail="Not the job queue")
    return {"status": jobs.execute(core.get_db(), job_id)}
