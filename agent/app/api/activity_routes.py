from datetime import UTC, datetime, timedelta

from fastapi import APIRouter, Depends, Query

from app.auth import get_current_user_id
from app.db.journal_model import CHAT, PROACTION
from app.db.journal_repository import journal_repo
from app.db.message_repository import message_repo
from app.domain.activity import day_totals, entry, scheduled_in_chat, with_origin

router = APIRouter()


@router.get("/activity")
async def get_activity(
    days: int = Query(default=7, ge=1, le=366),
    user_id: str = Depends(get_current_user_id),
):
    """The caller's turns of the last `days` days, newest first, with what authorized each and its cost (MAG-1084).

    `days` holds the totals of each day that has a line; `entries` one line per turn — message, proaction,
    planning, night.
    """
    since = datetime.now(UTC) - timedelta(days=days)
    runs = with_origin([run.to_dict() for run in await journal_repo.find_by_user(user_id, since)])
    from_chat = scheduled_in_chat(runs)
    asked_in = {
        run["id"]: run["messageId"] if run["kind"] == CHAT else from_chat.get(run.get("proactionId") or "")
        for run in runs
        if run["kind"] in (CHAT, PROACTION)
    }
    messages = await message_repo.find_by_ids(user_id, sorted({mid for mid in asked_in.values() if mid}))

    def owner_message(run: dict) -> str | None:
        message = messages.get(asked_in.get(run["id"]) or "")
        return message.content if message is not None else None

    entries = [entry(run, owner_message=owner_message(run), origin=run.get("origin")) for run in runs]
    return {"days": day_totals(entries), "entries": entries}
