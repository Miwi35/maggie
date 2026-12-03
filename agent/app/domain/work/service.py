"""Writing a work in progress, then telling Mercure (MAG-1081). The repository only does the SQL."""

import logging
from datetime import datetime

from app.db.models import DECISION_ROLE
from app.db.work_model import ACTIVE, Work, WorkStatus
from app.db.work_repository import work_repo
from app.domain.conversation.service import message_service
from app.domain.proactions import api as proactions_api
from app.domain.work.errors import WorkFinished, WorkNotFound
from app.domain.work.resume import resume_prompt, resume_summary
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

    async def wait(self, work: Work, at: datetime, **fields) -> Work | None:
        """Leave the work `waiting` and lay down the proaction that brings it back at `at` (MAG-1083).

        A scheduling that fails is logged: the work stays `waiting` with no proaction, and the next start takes it up.
        """
        proaction_id = work.proaction_id
        try:
            scheduled = await proactions_api.schedule(
                str(work.user_id), resume_prompt(work), at, summary=resume_summary(work)
            )
            proaction_id = scheduled.id
        except Exception as e:
            logger.error(f"Could not schedule the resume of work {work.id}: {e}")
        return await self.update(work.id, status=WorkStatus.WAITING, next_check=at, proaction_id=proaction_id, **fields)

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
        current = await self.stoppable(work_id, user_id)
        if current.proaction_id and current.status is WorkStatus.WAITING:
            try:
                await proactions_api.cancel(user_id, current.proaction_id)
            except Exception as e:
                # The resume will find a stopped work and do nothing.
                logger.warning(f"Could not cancel the resume of work {work_id}: {e}")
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
