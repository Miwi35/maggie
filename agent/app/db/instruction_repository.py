import uuid
from datetime import UTC, datetime

from sqlalchemy import select

from app.db.agent_engine import agent_session
from app.db.instruction_model import Instruction, InstructionKind
from app.db.rule_version_model import AUTHOR_OWNER, RULE_INSTRUCTION
from app.db.rule_version_repository import rule_version_repo


def instruction_snapshot(content: str, kind: InstructionKind | str, skill: str | None = None) -> dict:
    """What a version of an instruction keeps (MAG-1080); the skill a `skill` directive is about (MAG-1082)."""
    snapshot = {"content": content, "kind": InstructionKind(kind).value}
    if skill:
        snapshot["skill"] = skill
    return snapshot


async def _record(
    session,
    instruction: Instruction,
    author: str,
    motivated_by: list[dict] | None,
    note: str | None,
    revert_of: int | None,
) -> int:
    return await rule_version_repo.record(
        session,
        kind=RULE_INSTRUCTION,
        key=instruction.id,
        user_id=instruction.user_id,
        snapshot=instruction_snapshot(instruction.content, instruction.kind, instruction.skill),
        author=author,
        motivated_by=motivated_by,
        note=note,
        revert_of=revert_of,
    )


class InstructionRepository:
    """Async instruction persistence in agent-owned DB. SQL only: publishing lives in InstructionService (MAG-1065)."""

    async def store(
        self,
        user_id: str,
        content: str,
        kind: InstructionKind = InstructionKind.PLANNING,
        *,
        skill: str | None = None,
        author: str = AUTHOR_OWNER,
        motivated_by: list[dict] | None = None,
        note: str | None = None,
    ) -> Instruction:
        """Write the instruction and its first version in one transaction (MAG-1080)."""
        async with agent_session() as session:
            instruction = Instruction(id=uuid.uuid4().hex, user_id=user_id, content=content, kind=kind, skill=skill)
            session.add(instruction)
            instruction.version = await _record(session, instruction, author, motivated_by, note, None)
            await session.commit()
            await session.refresh(instruction)

        return instruction

    async def find_by_user(self, user_id: str, kind: InstructionKind | None = None) -> list[Instruction]:
        """Get a user's instructions, most recent first — of one kind, or all of them."""
        async with agent_session() as session:
            query = select(Instruction).where(Instruction.user_id == user_id)
            if kind is not None:
                query = query.where(Instruction.kind == kind)
            result = await session.execute(query.order_by(Instruction.created_at.desc()))
            return list(result.scalars().all())

    async def find_for_skill(self, user_id: str, skill: str | None = None) -> list[Instruction]:
        """A user's preferences for a shipped skill (MAG-1082) — of one skill, or of all of them —, oldest first."""
        async with agent_session() as session:
            query = select(Instruction).where(
                Instruction.user_id == user_id, Instruction.kind == InstructionKind.SKILL
            )
            if skill is not None:
                query = query.where(Instruction.skill == skill)
            result = await session.execute(query.order_by(Instruction.created_at.asc()))
            return list(result.scalars().all())

    async def find_user_ids(self, kind: InstructionKind | None = None) -> list[str]:
        """Ids of every user who has at least one instruction of that kind (or of any kind)."""
        async with agent_session() as session:
            query = select(Instruction.user_id).distinct()
            if kind is not None:
                query = query.where(Instruction.kind == kind)
            result = await session.execute(query.order_by(Instruction.user_id))
            return list(result.scalars().all())

    async def get(self, user_id: str, instruction_id: str) -> Instruction | None:
        """An instruction owned by user_id; None if it does not exist or belongs to someone else."""
        async with agent_session() as session:
            result = await session.execute(
                select(Instruction).where(Instruction.id == instruction_id, Instruction.user_id == user_id)
            )
            return result.scalar_one_or_none()

    async def update(
        self,
        user_id: str,
        instruction_id: str,
        content: str,
        *,
        kind: InstructionKind | None = None,
        author: str = AUTHOR_OWNER,
        motivated_by: list[dict] | None = None,
        note: str | None = None,
        revert_of: int | None = None,
    ) -> Instruction | None:
        """Update an instruction owned by user_id, and add its version; None if it does not exist or belongs to
        someone else."""
        async with agent_session() as session:
            result = await session.execute(
                select(Instruction).where(Instruction.id == instruction_id, Instruction.user_id == user_id)
            )
            instruction = result.scalar_one_or_none()
            if instruction:
                instruction.content = content
                if kind is not None:
                    instruction.kind = kind
                instruction.updated_at = datetime.now(UTC)
                instruction.version = await _record(session, instruction, author, motivated_by, note, revert_of)
                await session.commit()
                await session.refresh(instruction)

        return instruction

    async def delete(self, user_id: str, instruction_id: str) -> bool:
        """Delete an instruction owned by user_id; False if it does not exist or belongs to someone else."""
        async with agent_session() as session:
            result = await session.execute(
                select(Instruction).where(Instruction.id == instruction_id, Instruction.user_id == user_id)
            )
            instruction = result.scalar_one_or_none()
            if not instruction:
                return False
            await session.delete(instruction)
            await session.commit()
        return True


instruction_repo = InstructionRepository()
