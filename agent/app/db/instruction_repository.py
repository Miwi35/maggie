from datetime import UTC, datetime

from sqlalchemy import select

from app.db.agent_engine import agent_session
from app.db.instruction_model import Instruction, InstructionKind


class InstructionRepository:
    """Async instruction persistence in agent-owned DB. SQL only: publishing lives in InstructionService (MAG-1065)."""

    async def store(self, user_id: str, content: str, kind: InstructionKind = InstructionKind.PLANNING) -> Instruction:
        async with agent_session() as session:
            instruction = Instruction(user_id=user_id, content=content, kind=kind)
            session.add(instruction)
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

    async def find_user_ids(self, kind: InstructionKind | None = None) -> list[str]:
        """Ids of every user who has at least one instruction of that kind (or of any kind)."""
        async with agent_session() as session:
            query = select(Instruction.user_id).distinct()
            if kind is not None:
                query = query.where(Instruction.kind == kind)
            result = await session.execute(query.order_by(Instruction.user_id))
            return list(result.scalars().all())

    async def update(self, user_id: str, instruction_id: str, content: str) -> Instruction | None:
        """Update an instruction owned by user_id; None if it does not exist or belongs to someone else."""
        async with agent_session() as session:
            result = await session.execute(
                select(Instruction).where(Instruction.id == instruction_id, Instruction.user_id == user_id)
            )
            instruction = result.scalar_one_or_none()
            if instruction:
                instruction.content = content
                instruction.updated_at = datetime.now(UTC)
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
