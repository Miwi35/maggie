"""Writing a work in progress, then telling Mercure (MAG-1081). The repository only does the SQL."""

import logging

from app.db.work_model import ACTIVE, Work, WorkStatus
from app.db.work_repository import work_repo
from app.domain.work.errors import WorkFinished, WorkNotFound
from app.mercure import topics
from app.mercure.publisher import MercurePublisher

logger = logging.getLogger(__name__)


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
        await self.stoppable(work_id, user_id)
        work = await self.finish(work_id, WorkStatus.STOPPED)
        if work is None:
            raise WorkFinished()
        return work

    async def _publish(self, work: Work) -> None:
        try:
            await self.publisher.publish(topics.for_user(topics.WORK, str(work.user_id)), work.to_dict())
        except Exception as e:
            logger.warning(f"Failed to publish work to Mercure: {e}")


work_service = WorkService()
