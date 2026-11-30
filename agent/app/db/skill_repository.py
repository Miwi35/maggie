import logging
from datetime import UTC, datetime

from sqlalchemy import select

from app.db.agent_engine import agent_session
from app.db.rule_version_model import AUTHOR_OWNER, RULE_SKILL
from app.db.rule_version_repository import rule_version_repo
from app.db.skill_model import Skill

logger = logging.getLogger(__name__)


def skill_snapshot(description: str, tags: list[str], content: str) -> dict:
    """What a version of a skill keeps (MAG-1080)."""
    return {"description": description or "", "tags": list(tags or []), "content": content or ""}


class SkillRepository:
    """Async skill persistence in the agent-owned DB (`maggie_agent`)."""

    async def list_all(self) -> list[Skill]:
        async with agent_session() as session:
            result = await session.execute(select(Skill).order_by(Skill.name))
            return list(result.scalars().all())

    async def get(self, name: str) -> Skill | None:
        async with agent_session() as session:
            result = await session.execute(select(Skill).where(Skill.name == name))
            return result.scalar_one_or_none()

    async def upsert(
        self,
        name: str,
        description: str,
        tags: list[str],
        content: str,
        *,
        author: str = AUTHOR_OWNER,
        motivated_by: list[dict] | None = None,
        note: str | None = None,
        revert_of: int | None = None,
    ) -> Skill:
        """Write the skill and its version in one transaction (MAG-1080): a row recreated (rebuild, sync) takes
        the last number of the history back, one more if its text differs."""
        async with agent_session() as session:
            result = await session.execute(select(Skill).where(Skill.name == name))
            skill = result.scalar_one_or_none()
            if skill is None:
                skill = Skill(name=name, description=description, tags=tags, content=content)
                session.add(skill)
            else:
                skill.description = description
                skill.tags = tags
                skill.content = content
                skill.updated_at = datetime.now(UTC)
            skill.version = await self._record(session, skill, author, motivated_by, note, revert_of)
            await session.commit()
            await session.refresh(skill)
            return skill

    async def update(
        self,
        name: str,
        description: str | None = None,
        tags: list[str] | None = None,
        content: str | None = None,
        *,
        author: str = AUTHOR_OWNER,
        motivated_by: list[dict] | None = None,
        note: str | None = None,
    ) -> Skill | None:
        """Apply only the given fields; None if the skill does not exist."""
        async with agent_session() as session:
            result = await session.execute(select(Skill).where(Skill.name == name))
            skill = result.scalar_one_or_none()
            if skill is None:
                return None
            if description is not None:
                skill.description = description
            if tags is not None:
                skill.tags = tags
            if content is not None:
                skill.content = content
            skill.updated_at = datetime.now(UTC)
            skill.version = await self._record(session, skill, author, motivated_by, note, None)
            await session.commit()
            await session.refresh(skill)
            return skill

    @staticmethod
    async def _record(
        session, skill: Skill, author: str, motivated_by: list[dict] | None, note: str | None, revert_of: int | None
    ) -> int:
        return await rule_version_repo.record(
            session,
            kind=RULE_SKILL,
            key=skill.name,
            user_id=None,
            snapshot=skill_snapshot(skill.description, list(skill.tags or []), skill.content),
            author=author,
            motivated_by=motivated_by,
            note=note,
            revert_of=revert_of,
        )

    async def delete(self, name: str) -> bool:
        async with agent_session() as session:
            result = await session.execute(select(Skill).where(Skill.name == name))
            skill = result.scalar_one_or_none()
            if skill is None:
                return False
            await session.delete(skill)
            await session.commit()
            return True


skill_repo = SkillRepository()
