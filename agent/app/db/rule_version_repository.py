"""The history of the personal rules (MAG-1080): one row per version of a skill or of an instruction."""

from datetime import UTC, datetime

from sqlalchemy import func, select

from app.db.agent_engine import agent_session
from app.db.rule_version_model import RuleVersion
from app.db.turn_review_repository import turn_review_repo
from app.review.compaction import compaction_note, merge_note
from app.runtime.trace import current_turn_id


def turn_motivation() -> list[dict]:
    """The turn running now as the motive of a write, or none outside a turn."""
    turn_id = current_turn_id()
    return [{"turnId": turn_id, "at": datetime.now(UTC).isoformat()}] if turn_id else []


async def _latest(session, kind: str, key: str) -> RuleVersion | None:
    result = await session.execute(
        select(RuleVersion)
        .where(RuleVersion.rule_kind == kind, RuleVersion.rule_key == key)
        .order_by(RuleVersion.version.desc())
        .limit(1)
    )
    return result.scalars().first()


class RuleVersionRepository:
    async def record(
        self,
        session,
        *,
        kind: str,
        key: str,
        user_id: str | None,
        snapshot: dict,
        author: str,
        motivated_by: list[dict] | None = None,
        note: str | None = None,
        revert_of: int | None = None,
    ) -> int:
        """Add a version in the caller's session and return its number; a snapshot equal to the last one adds
        nothing and returns the last number. Without `motivated_by`, the turn running now is the motive."""
        latest = await _latest(session, kind, key)
        if latest is not None and dict(latest.snapshot or {}) == snapshot:
            return int(latest.version)
        version = (int(latest.version) if latest is not None else 0) + 1
        if latest is not None:
            taken = await turn_review_repo.take_for_version(session, kind, key, int(latest.version))
            added = compaction_note(taken)
            if added is not None:
                latest.note = merge_note(latest.note, added)
        session.add(
            RuleVersion(
                user_id=user_id,
                rule_kind=kind,
                rule_key=key,
                version=version,
                snapshot=snapshot,
                author=author,
                motivated_by=turn_motivation() if motivated_by is None else motivated_by,
                note=note,
                revert_of=revert_of,
            )
        )
        return version

    async def last_version(self, session, kind: str, key: str) -> int | None:
        result = await session.execute(
            select(func.max(RuleVersion.version)).where(RuleVersion.rule_kind == kind, RuleVersion.rule_key == key)
        )
        return result.scalar_one_or_none()

    async def list_versions(self, kind: str, key: str) -> list[RuleVersion]:
        """Every version of the rule, the most recent first."""
        async with agent_session() as session:
            result = await session.execute(
                select(RuleVersion)
                .where(RuleVersion.rule_kind == kind, RuleVersion.rule_key == key)
                .order_by(RuleVersion.version.desc())
            )
            return list(result.scalars().all())

    async def get_version(self, kind: str, key: str, version: int) -> RuleVersion | None:
        async with agent_session() as session:
            result = await session.execute(
                select(RuleVersion).where(
                    RuleVersion.rule_kind == kind, RuleVersion.rule_key == key, RuleVersion.version == version
                )
            )
            return result.scalar_one_or_none()


rule_version_repo = RuleVersionRepository()
