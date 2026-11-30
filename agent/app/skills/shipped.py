"""The skills shipped with Maggie (MAG-1082): read as they are from the deployed files, never copied.

Their text comes from the repository and changes with each deploy. What the owner wants of one of them is a
directive of kind `skill` (versioned like any rule, MAG-1080), added below the text when it is loaded.
"""

import hashlib
import logging
from pathlib import Path

from app.skills.document import SkillEntry, parse_markdown

logger = logging.getLogger(__name__)

SHIPPED_SKILLS_DIR = Path(__file__).parent

SHIPPED_SKILL_DETAIL = (
    "Compétence fournie avec Maggie : son texte vient du dépôt et ne se modifie pas. "
    "Une préférence du propriétaire pour elle : add_instruction avec kind 'skill' et skill '<nom>'."
)

PREFERENCES_HEADER = "Préférences du propriétaire pour cette compétence (elles priment sur le texte ci-dessus) :"


class ShippedSkill(Exception):
    """Something tried to write a shipped skill; nothing was written."""

    def __init__(self, name: str):
        super().__init__(name)
        self.name = name


def fingerprint(body: str) -> str:
    """The version of a shipped skill: it changes only when its text does."""
    return hashlib.sha256(body.strip().encode("utf-8")).hexdigest()[:12]


def load_shipped(directory: Path = SHIPPED_SKILLS_DIR) -> dict[str, SkillEntry]:
    """name -> entry (its text in `content`) of every skill file deployed in `directory`."""
    shipped: dict[str, SkillEntry] = {}
    for path in sorted(directory.glob("*.md")):
        try:
            parsed = parse_markdown(path)
        except Exception as e:
            logger.warning(f"Could not read the shipped skill {path.name}: {e}")
            continue
        if parsed is None:
            logger.warning(f"Shipped skill {path.name} has no readable frontmatter: left out")
            continue
        entry, body = parsed
        entry.content = body.strip()
        entry.version = fingerprint(body)
        entry.shipped = True
        shipped[entry.name] = entry
    return shipped


def with_preferences(body: str, preferences: list[str]) -> str:
    """The shipped text, then the owner's preferences for it, oldest first; the text alone without any."""
    if not preferences:
        return body
    lines = [f"- {' '.join(preference.split())}" for preference in preferences]
    return "\n".join([body.rstrip(), "", PREFERENCES_HEADER, *lines])
