"""Writing an instruction, then telling Mercure (MAG-1065). The repository only does the SQL."""

import logging

from app.db.instruction_model import Instruction, InstructionKind
from app.db.instruction_repository import instruction_repo, instruction_snapshot
from app.db.rule_version_model import AUTHOR_OWNER, RULE_INSTRUCTION
from app.db.rule_version_repository import rule_version_repo
from app.mercure import topics
from app.mercure.publisher import MercurePublisher

logger = logging.getLogger(__name__)


class UnknownVersion(Exception):
    """The rule, or the version asked of it, does not exist (or is another user's)."""


class AlreadyActive(Exception):
    """The version asked is the one the rule already says."""


class InstructionService:
    """Every written instruction is published on the user's instructions topic; Mercure never fails the write."""

    def __init__(self):
        self.publisher = MercurePublisher()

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
        instruction = await instruction_repo.store(
            user_id, content, kind=kind, skill=skill, author=author, motivated_by=motivated_by, note=note
        )
        await self._publish(user_id, instruction.to_dict(), "instruction")
        return instruction

    async def update(
        self,
        user_id: str,
        instruction_id: str,
        content: str,
        *,
        author: str = AUTHOR_OWNER,
        motivated_by: list[dict] | None = None,
        note: str | None = None,
    ) -> Instruction | None:
        instruction = await instruction_repo.update(
            user_id, instruction_id, content, author=author, motivated_by=motivated_by, note=note
        )
        if instruction:
            await self._publish(instruction.user_id, instruction.to_dict(), "instruction update")
        return instruction

    async def revert(self, user_id: str, instruction_id: str, version: int) -> int:
        """Bring back what version `version` said, as a new version by the owner; the number of that version.

        Raises `UnknownVersion` (no such instruction for this user, or no such version) or `AlreadyActive`."""
        instruction = await instruction_repo.get(user_id, instruction_id)
        target = await rule_version_repo.get_version(RULE_INSTRUCTION, instruction_id, version)
        if instruction is None or target is None:
            raise UnknownVersion(instruction_id)
        snapshot = dict(target.snapshot or {})
        if version == instruction.version or snapshot == instruction_snapshot(
            instruction.content, instruction.kind, instruction.skill
        ):
            raise AlreadyActive(instruction_id)
        reverted = await instruction_repo.update(
            user_id,
            instruction_id,
            snapshot.get("content", ""),
            kind=InstructionKind(snapshot.get("kind") or instruction.kind),
            author=AUTHOR_OWNER,
            motivated_by=[],
            revert_of=version,
        )
        if reverted is None:
            raise UnknownVersion(instruction_id)
        await self._publish(user_id, reverted.to_dict(), "instruction revert")
        return int(reverted.version)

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
