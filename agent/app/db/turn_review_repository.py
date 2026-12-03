"""The evening review's store (MAG-1090): the types of turn and the tagged runs it filed."""

from datetime import datetime

from sqlalchemy import select

from app.db.agent_engine import agent_session
from app.db.journal_model import REVIEW, JournalRun
from app.db.turn_review_model import TurnReview, TurnType

GENERIC = "generic"


class TurnReviewRepository:
    async def types(self) -> list[TurnType]:
        async with agent_session() as session:
            result = await session.execute(select(TurnType).order_by(TurnType.created_at.asc(), TurnType.name.asc()))
            return list(result.scalars().all())

    async def add_type(self, name: str, description: str) -> TurnType:
        async with agent_session() as session:
            kept = TurnType(name=name, description=description)
            session.add(kept)
            await session.commit()
            return kept

    async def reviewed_turn_ids(self, user_id: str, turn_ids: list[str]) -> set[str]:
        """Those of `turn_ids` the review already filed."""
        if not turn_ids:
            return set()
        async with agent_session() as session:
            result = await session.execute(
                select(TurnReview.turn_id).where(TurnReview.user_id == user_id, TurnReview.turn_id.in_(turn_ids))
            )
            return set(result.scalars().all())

    async def take_for_version(self, session, kind: str, key: str, version: int) -> list[TurnReview]:
        """Read then delete, in the caller's session, the runs judged under one version of a personal rule."""
        if kind == GENERIC:
            return []
        result = await session.execute(
            select(TurnReview)
            .where(TurnReview.rule_kind == kind, TurnReview.rule_key == key, TurnReview.rule_version == str(version))
            .order_by(TurnReview.created_at.asc())
        )
        taken = list(result.scalars().all())
        for review in taken:
            await session.delete(review)
        return taken

    async def store(self, review: TurnReview) -> TurnReview:
        async with agent_session() as session:
            session.add(review)
            await session.commit()
            await session.refresh(review)
            return review

    async def set_proposal(self, review_id: str, proposal: dict) -> None:
        """Replace the proposal of a tagged run: what became of it is kept under `applied`."""
        async with agent_session() as session:
            kept = (await session.execute(select(TurnReview).where(TurnReview.id == review_id))).scalar_one_or_none()
            if kept is not None:
                kept.proposal = proposal
                await session.commit()

    async def is_duplicate(self, user_id: str, type_: str, rule_key: str | None, since: datetime) -> bool:
        """Whether a suggestion of this type and rule was already kept since `since`."""
        async with agent_session() as session:
            result = await session.execute(
                select(TurnReview.proposal).where(
                    TurnReview.user_id == user_id,
                    TurnReview.type == type_,
                    TurnReview.rule_key.is_(None) if rule_key is None else TurnReview.rule_key == rule_key,
                    TurnReview.created_at >= since,
                )
            )
            return any((proposal or {}).get("applied") == "suggestion" for proposal in result.scalars().all())

    async def list_for_user(self, user_id: str, limit: int = 100) -> list[TurnReview]:
        """The user's tagged runs, newest first."""
        async with agent_session() as session:
            result = await session.execute(
                select(TurnReview)
                .where(TurnReview.user_id == user_id)
                .order_by(TurnReview.created_at.desc())
                .limit(limit)
            )
            return list(result.scalars().all())

    async def last_review(self, user_id: str) -> JournalRun | None:
        """The user's last evening review, as the journal keeps it."""
        async with agent_session() as session:
            result = await session.execute(
                select(JournalRun)
                .where(JournalRun.user_id == user_id, JournalRun.kind == REVIEW)
                .order_by(JournalRun.started_at.desc())
                .limit(1)
            )
            return result.scalars().first()

    async def has_review_on(self, user_id: str, day: str) -> bool:
        """Whether the user's review of that local day ran: a `review` line of the journal on that day."""
        async with agent_session() as session:
            result = await session.execute(
                select(JournalRun.id)
                .where(JournalRun.user_id == user_id, JournalRun.kind == REVIEW, JournalRun.day == day)
                .limit(1)
            )
            return result.first() is not None

    async def users_with_turns_since(self, since: datetime, kinds: tuple[str, ...]) -> list[str]:
        """Every user with a run of `kinds` started since `since`: the owners the review has something to read for."""
        async with agent_session() as session:
            result = await session.execute(
                select(JournalRun.user_id).where(JournalRun.started_at >= since, JournalRun.kind.in_(kinds)).distinct()
            )
            return sorted(result.scalars().all())


turn_review_repo = TurnReviewRepository()
