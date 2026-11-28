"""Writing an instruction, then telling Mercure (MAG-1065). The repository only does the SQL."""

import logging

from app.db.instruction_model import Instruction, InstructionKind
from app.db.instruction_repository import instruction_repo
from app.mercure import topics
from app.mercure.publisher import MercurePublisher

logger = logging.getLogger(__name__)


class InstructionService:
    """Every written instruction is published on the user's instructions topic; Mercure never fails the write."""

    def __init__(self):
        self.publisher = MercurePublisher()

    async def store(self, user_id: str, content: str, kind: InstructionKind = InstructionKind.PLANNING) -> Instruction:
        instruction = await instruction_repo.store(user_id, content, kind=kind)
        await self._publish(user_id, instruction.to_dict(), "instruction")
        return instruction

    async def update(self, user_id: str, instruction_id: str, content: str) -> Instruction | None:
        instruction = await instruction_repo.update(user_id, instruction_id, content)
        if instruction:
            await self._publish(instruction.user_id, instruction.to_dict(), "instruction update")
        return instruction

    async def delete(self, user_id: str, instruction_id: str) -> bool:
        if not await instruction_repo.delete(user_id, instruction_id):
            return False
        await self._publish(user_id, {"id": instruction_id, "deleted": True}, "instruction deletion")
        return True

    async def _publish(self, user_id: str, payload: dict, what: str) -> None:
        try:
            await self.publisher.publish(topics.for_user(topics.INSTRUCTIONS, user_id), payload)
        except Exception as e:
            logger.warning(f"Failed to publish {what} to Mercure: {e}")


instruction_service = InstructionService()
