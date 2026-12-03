"""Holds a write for the owner's « Autoriser / Refuser » card, the same answer as the policy's `ask` (MAG-943)."""

import json
import logging
from collections.abc import Awaitable, Callable

from app.domain.approvals.pending import pending_action_service
from app.llm.tool_failures import PENDING_APPROVAL_STATUS, tool_result_status
from app.llm.tools import PENDING_APPROVAL_MESSAGE
from app.policy.summary import GENERIC_LABEL, REASON_SEPARATOR, build_summary, title_of, write_sentence

logger = logging.getLogger(__name__)


async def hold_for_approval(
    name: str,
    arguments: dict,
    user_id: str | None,
    source: str,
    context_id: str | None,
    *,
    reason: str | None = None,
) -> str:
    if user_id is None:
        logger.error(f"Tool call needing approval has no user to ask: {name}")
        return json.dumps({"error": "user_id required to request approval"})

    try:
        summary = await build_summary(name, arguments or {}, user_id)
        if summary == GENERIC_LABEL:
            title = title_of(arguments or {})
            summary = write_sentence(name, arguments) or (f"{GENERIC_LABEL} — « {title} »" if title else summary)
        if reason:
            summary += REASON_SEPARATOR + reason
    except Exception as e:
        logger.warning(f"Could not build the summary of {name}: {e}")
        summary = None

    try:
        action = await pending_action_service.create(
            user_id, name, arguments or {}, source=source, context_id=context_id, summary=summary
        )
    except Exception as e:
        logger.error(f"Could not hold {name} for approval: {e}")
        return json.dumps({"error": "L'action n'a pas pu être soumise à validation"})

    return json.dumps(
        {"status": "pending_approval", "approval_id": str(action.id), "message": PENDING_APPROVAL_MESSAGE}
    )


class HeldApprovalsRouter:
    """A ToolRouter that hands `on_held` the id of every card its calls left waiting (MAG-1095).

    A work keeps them, so that stopping it withdraws the cards it posed: its runs leave no blocks to read them from.
    """

    def __init__(self, router, on_held: Callable[[str], Awaitable[None]]):
        self._router = router
        self._on_held = on_held

    async def get_tool_definitions(self, *args, **kwargs) -> list[dict]:
        return await self._router.get_tool_definitions(*args, **kwargs)

    async def call_tool(self, name: str, arguments: dict, **kwargs) -> str:
        result = await self._router.call_tool(name, arguments, **kwargs)
        if tool_result_status(result) == PENDING_APPROVAL_STATUS:
            approval_id = _approval_id(result)
            if approval_id:
                try:
                    await self._on_held(approval_id)
                except Exception as e:
                    logger.error(f"Could not keep the approval {approval_id} held by {name}: {e}")
        return result


def _approval_id(result: str) -> str | None:
    try:
        approval_id = json.loads(result).get("approval_id")
    except (json.JSONDecodeError, AttributeError):
        return None
    return approval_id if isinstance(approval_id, str) and approval_id else None
