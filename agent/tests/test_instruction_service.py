"""What writing an instruction sets off — Mercure — lives in the service (MAG-1065)."""

from unittest.mock import AsyncMock, patch

from app.db.instruction_model import Instruction
from app.domain.instructions.service import instruction_service


class TestStore:
    async def test_store_publishes_the_instruction(self, agent_db):
        with patch.object(instruction_service.publisher, "publish", new=AsyncMock()) as publish:
            instruction = await instruction_service.store("user-1", "Digest du matin")

        publish.assert_awaited_once_with("/instructions/user-1", instruction.to_dict())

    async def test_a_mercure_failure_never_fails_the_write(self, agent_db):
        with patch.object(instruction_service.publisher, "publish", new=AsyncMock(side_effect=RuntimeError("down"))):
            instruction = await instruction_service.store("user-1", "Digest du matin")

        with agent_db() as session:
            assert session.get(Instruction, instruction.id).content == "Digest du matin"


class TestUpdate:
    async def test_update_publishes_the_updated_instruction(self, agent_db):
        instruction = await instruction_service.store("user-1", "Digest du matin")
        with patch.object(instruction_service.publisher, "publish", new=AsyncMock()) as publish:
            updated = await instruction_service.update("user-1", instruction.id, "Digest du soir")

        publish.assert_awaited_once_with("/instructions/user-1", updated.to_dict())
        assert updated.content == "Digest du soir"

    async def test_update_of_a_missing_instruction_publishes_nothing(self, agent_db):
        with patch.object(instruction_service.publisher, "publish", new=AsyncMock()) as publish:
            assert await instruction_service.update("user-1", "unknown", "x") is None

        publish.assert_not_awaited()


class TestDelete:
    async def test_delete_publishes_the_deletion(self, agent_db):
        instruction = await instruction_service.store("user-1", "Digest du matin")
        with patch.object(instruction_service.publisher, "publish", new=AsyncMock()) as publish:
            assert await instruction_service.delete("user-1", instruction.id) is True

        publish.assert_awaited_once_with("/instructions/user-1", {"id": instruction.id, "deleted": True})

    async def test_a_deletion_without_effect_publishes_nothing(self, agent_db):
        with patch.object(instruction_service.publisher, "publish", new=AsyncMock()) as publish:
            assert await instruction_service.delete("user-1", "unknown") is False

        publish.assert_not_awaited()
