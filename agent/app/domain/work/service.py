"""Writing a work in progress, then telling Mercure (MAG-1081). The repository only does the SQL."""

import logging

from app.db.models import DECISION_ROLE
from app.db.work_model import ACTIVE, Work, WorkStatus
from app.db.work_repository import work_repo
from app.domain.conversation.service import message_service
from app.domain.work.errors import WorkFinished, WorkNotFound
from app.llm.replace import abandon_approval_ids
from app.mercure import topics
from app.mercure.publisher import MercurePublisher
from app.policy.decision import WORK_STOPPED

logger = logging.getLogger(__name__)

WORK_STOPPED_LINE = "Travail arrêté : ce qui était fait reste fait"


class WorkService:
    """Every change is published whole on the user's `work` topic, privately — the activity line of the chat and
    the list of works read it. Mercure never fails the write."""

    def __init__(self):
        self.publisher = MercurePublisher()

    async def create(self, user_id: str, **fields) -> Work:
        work = await work_repo.create(user_id, **fields)
        await self._publish(work)
        return work

    async def update(self, work_id: str, **fields) -> Work | None:
        work = await work_repo.update(work_id, **fields)
        if work is not None:
            await self._publish(work)
        return work

    async def finish(
        self, work_id: str, status: WorkStatus, *, report: str | None = None, question: str | None = None
    ) -> Work | None:
        work = await work_repo.finish(work_id, status, report=report, question=question)
        if work is not None:
            await self._publish(work)
        return work

    async def stoppable(self, work_id: str, user_id: str) -> Work:
        """The user's work, still active: what a stop may act on."""
        work = await work_repo.get_for_user(user_id, work_id)
        if work is None:
            raise WorkNotFound()
        if work.status not in ACTIVE:
            raise WorkFinished()
        return work

    async def stop(self, work_id: str, user_id: str) -> Work:
        """Mark the work `stopped`, withdraw the cards it left waiting, and say so in its thread (MAG-1095).

        Nothing of the work runs any more: a withdrawn card is `denied`. What was done stays done. A step that
        fails is logged and does not keep the next one from running.
        """
        await self.stoppable(work_id, user_id)
        work = await self.finish(work_id, WorkStatus.STOPPED)
        if work is None:
            raise WorkFinished()
        try:
            await abandon_approval_ids(list(work.approval_ids or []))
        except Exception as e:
            logger.error(f"Could not withdraw the cards of the stopped work {work.id}: {e}")
        try:
            await message_service.create(
                user_id=str(work.user_id),
                role=DECISION_ROLE,
                content=WORK_STOPPED_LINE,
                context_id=work.context_id,
                decision={"answer": WORK_STOPPED, "summary": work.title, "workId": work.id},
            )
        except Exception as e:
            logger.error(f"Could not write the stop line of the work {work.id}: {e}")
        return work

    async def _publish(self, work: Work) -> None:
        try:
            await self.publisher.publish(topics.for_user(topics.WORK, str(work.user_id)), work.to_dict())
        except Exception as e:
            logger.warning(f"Failed to publish work to Mercure: {e}")


work_service = WorkService()
