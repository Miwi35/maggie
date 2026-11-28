"""Writing a pending action, then telling Mercure (MAG-1066). The repository only does the SQL."""

import logging

from app.db.pending_action_model import PendingAction, PendingActionStatus
from app.db.pending_action_repository import pending_action_repo
from app.mercure import topics
from app.mercure.publisher import MercurePublisher
from app.policy.decision import record_decision

logger = logging.getLogger(__name__)


class PendingActionService:
    """Every change is published on the user's `approvals` topic, privately — the web and the phone both
    show the card, so whichever surface answers it, the other has to stop offering it. Mercure never fails
    the write."""

    def __init__(self):
        self.publisher = MercurePublisher()

    async def create(
        self,
        user_id: str,
        tool_name: str,
        arguments: dict,
        *,
        source: str,
        context_id: str | None = None,
        summary: str | None = None,
    ) -> PendingAction:
        """Hold a call back; an identical one already waiting is handed back, not published again."""
        existing = await pending_action_repo.find_identical_pending(user_id, tool_name, arguments)
        if existing is not None:
            return existing
        action = await pending_action_repo.create(
            user_id, tool_name, arguments, source=source, context_id=context_id, summary=summary
        )
        await self._publish(action)
        return action

    async def decide(
        self, action_id: str, status: PendingActionStatus, result: str | None = None
    ) -> PendingAction | None:
        action = await pending_action_repo.decide(action_id, status, result)
        if action is not None:
            await self._publish(action)
        return action

    async def settle(self, action_id: str, status: PendingActionStatus, result: str | None) -> PendingAction | None:
        action = await pending_action_repo.settle(action_id, status, result)
        if action is not None:
            await self._publish(action)
        return action

    async def expire_overdue(self) -> int:
        """Retire the unanswered actions, publish each so its card goes, and leave its line in the thread."""
        expired = await pending_action_repo.expire_overdue()
        for action in expired:
            await self._publish(action)
            await record_decision(action, None)
        return len(expired)

    async def _publish(self, action: PendingAction) -> None:
        try:
            await self.publisher.publish(topics.for_user(topics.APPROVALS, str(action.user_id)), action.to_dict())
        except Exception as e:
            logger.warning(f"Failed to publish pending action to Mercure: {e}")


pending_action_service = PendingActionService()
