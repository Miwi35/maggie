from datetime import UTC, datetime

from sqlalchemy import select, update

from app.db.agent_engine import agent_session
from app.db.work_model import ACTIVE, FINISHED, Work, WorkStatus

FINISHED_SHOWN = 20


class WorkRepository:
    """The works in progress (MAG-1081) — SQL only; `WorkService` publishes them.

    The table itself is created by the shared `create_all` (see `main.py`, which imports the model for that).
    """

    async def create(
        self,
        user_id: str,
        *,
        title: str,
        request: str,
        done_when: str | None = None,
        steps: list[dict] | None = None,
        message_id: str | None = None,
        context_id: str | None = None,
    ) -> Work:
        async with agent_session() as session:
            work = Work(
                user_id=user_id,
                title=title,
                request=request,
                done_when=done_when,
                steps=steps or [],
                message_id=message_id,
                context_id=context_id,
            )
            session.add(work)
            await session.commit()
            await session.refresh(work)
        return work

    async def get(self, work_id: str) -> Work | None:
        async with agent_session() as session:
            result = await session.execute(select(Work).where(Work.id == work_id))
            return result.scalar_one_or_none()

    async def get_for_user(self, user_id: str, work_id: str) -> Work | None:
        """One work, read with its owner in the query — another user's id simply finds nothing."""
        async with agent_session() as session:
            result = await session.execute(select(Work).where(Work.id == work_id, Work.user_id == user_id))
            return result.scalar_one_or_none()

    async def find_active(self, user_id: str) -> list[Work]:
        """Running and waiting, oldest first."""
        async with agent_session() as session:
            result = await session.execute(
                select(Work).where(Work.user_id == user_id, Work.status.in_(ACTIVE)).order_by(Work.created_at.asc())
            )
            return list(result.scalars().all())

    async def find_finished(self, user_id: str, limit: int = FINISHED_SHOWN) -> list[Work]:
        """Done, stopped and failed, most recent first."""
        async with agent_session() as session:
            result = await session.execute(
                select(Work)
                .where(Work.user_id == user_id, Work.status.in_(FINISHED))
                .order_by(Work.finished_at.desc(), Work.created_at.desc())
                .limit(limit)
            )
            return list(result.scalars().all())

    async def find_stale_running(self, older_than: datetime) -> list[Work]:
        """Running works untouched since `older_than`: the runs of a process that was killed (MAG-1083)."""
        async with agent_session() as session:
            result = await session.execute(
                select(Work).where(Work.status == WorkStatus.RUNNING, Work.updated_at < older_than)
            )
            return list(result.scalars().all())

    async def update(self, work_id: str, **fields) -> Work | None:
        """Write the fields given on a work still active; None when it is gone or finished."""
        async with agent_session() as session:
            written = await session.execute(
                update(Work)
                .where(Work.id == work_id, Work.status.in_(ACTIVE))
                .values(**fields, updated_at=datetime.now(UTC))
            )
            await session.commit()
            if written.rowcount != 1:
                return None
            found = await session.execute(select(Work).where(Work.id == work_id))
            return found.scalar_one_or_none()

    async def add_approval(self, work_id: str, approval_id: str) -> None:
        """Keep on the work the id of a card one of its runs left waiting (MAG-1095)."""
        async with agent_session() as session:
            found = await session.execute(select(Work.approval_ids).where(Work.id == work_id).with_for_update())
            ids = found.scalar_one_or_none()
            await session.execute(
                update(Work).where(Work.id == work_id).values(approval_ids=[*(ids or []), approval_id])
            )
            await session.commit()

    async def finish(
        self,
        work_id: str,
        status: WorkStatus,
        *,
        report: str | None = None,
        question: str | None = None,
    ) -> Work | None:
        """Close a running or waiting work; None when it was already finished.

        One conditional UPDATE: a stop landing as the run ends must not finish the work twice.
        """
        if status not in FINISHED:
            raise ValueError(f"A work finishes as one of {[s.value for s in FINISHED]}, got {status!r}")
        now = datetime.now(UTC)
        async with agent_session() as session:
            written = await session.execute(
                update(Work)
                .where(Work.id == work_id, Work.status.in_(ACTIVE))
                .values(status=status, report=report, question=question, finished_at=now, updated_at=now)
            )
            await session.commit()
            if written.rowcount != 1:
                return None
            found = await session.execute(select(Work).where(Work.id == work_id))
            return found.scalar_one_or_none()


work_repo = WorkRepository()
