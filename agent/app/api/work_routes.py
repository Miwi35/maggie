from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query

from app.auth import get_current_user_id
from app.background.work_runner import work_runner
from app.db.work_repository import work_repo
from app.domain.work.errors import WorkError, WorkFinished, WorkNotFound

router = APIRouter()

_WORK_STATUS = {WorkNotFound: 404, WorkFinished: 409}


@router.get("/work")
async def get_work(
    status: Literal["active", "finished"] = Query(default="active"),
    user_id: str = Depends(get_current_user_id),
):
    """The user's works in progress (running and waiting, oldest first), or the last 20 finished (most recent first)."""
    works = await (work_repo.find_active(user_id) if status == "active" else work_repo.find_finished(user_id))
    return [w.to_dict() for w in works]


@router.post("/work/{work_id}/stop")
async def stop_work(work_id: str, user_id: str = Depends(get_current_user_id)):
    """Stop the work: its run and all it launched are cancelled (MAG-1081), its waiting cards withdrawn and a
    line left in its thread (MAG-1095)."""
    try:
        work = await work_runner.stop(work_id, user_id)
    except WorkError as e:
        raise HTTPException(status_code=_WORK_STATUS[type(e)], detail=str(e)) from e
    return work.to_dict()
