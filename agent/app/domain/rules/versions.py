"""The rule versions a turn runs with (MAG-1080), kept on its journal row."""

import logging

from app.db.instruction_repository import instruction_repo
from app.skills.index import skill_index

logger = logging.getLogger(__name__)


async def active_versions(user_id: str) -> dict | None:
    """{"skills": {name: version}, "instructions": {id: version}}: the skills as the index last loaded them (a shipped
    one's version is the fingerprint of its deployed text, MAG-1082), the
    user's instructions as stored. None when they cannot be read: the turn runs on, its row says nothing of them."""
    try:
        instructions = await instruction_repo.find_by_user(user_id)
    except Exception as e:
        logger.warning(f"Could not read the instruction versions of the turn: {e}")
        return None
    return {
        "skills": {entry.name: entry.version for entry in skill_index.entries},
        "instructions": {i.id: int(i.version or 1) for i in instructions},
    }
