from dataclasses import dataclass, field
from pathlib import Path

import yaml

from app.common.frontmatter import parse_frontmatter


@dataclass
class SkillEntry:
    name: str
    description: str
    tags: list[str]
    content: str = field(default="", repr=False, compare=False)
    locked: bool = field(default=False, compare=False)
    # The active version of the skill (MAG-1080), as the table says; a shipped one's is its fingerprint (MAG-1082).
    version: int | str = field(default=1, compare=False)
    # Deployed with the agent, read from its file, never in the table or the bucket (MAG-1082).
    shipped: bool = field(default=False, compare=False)


def render_markdown(name: str, description: str, tags: list[str], content: str, locked: bool = False) -> str:
    """A skill as a Markdown file with YAML frontmatter — what get_skill returns and the skill folder holds.

    A locked skill (the owner wrote it) carries `verrouillee: true`; an unlocked one has no such key."""
    meta: dict = {"name": name, "description": description, "tags": tags}
    if locked:
        meta["verrouillee"] = True
    frontmatter = yaml.dump(meta, allow_unicode=True, default_flow_style=False)
    return f"---\n{frontmatter}---\n\n{content}\n"


def parse_markdown(source: str | bytes | Path, default_name: str = "") -> tuple[SkillEntry, str] | None:
    """Parse a skill document (YAML frontmatter + body); None if it has no valid frontmatter.

    `source` is the text or the bytes of an object of the bucket, or a file on disk. A frontmatter with no
    `name` takes `default_name` (a file's stem, for a path).
    """
    if isinstance(source, Path):
        default_name = default_name or source.stem
        source = source.read_text(encoding="utf-8")
    elif isinstance(source, bytes):
        source = source.decode("utf-8", errors="replace")
    parsed = parse_frontmatter(source)
    if parsed is None:
        return None
    frontmatter, body = parsed
    name = str(frontmatter.get("name") or default_name).strip()
    if not name:
        return None
    tags = frontmatter.get("tags") or []
    entry = SkillEntry(
        name=name,
        description=str(frontmatter.get("description") or ""),
        tags=[str(tag) for tag in tags] if isinstance(tags, list) else [str(tags)],
        locked=frontmatter.get("verrouillee") is True,
    )
    return entry, body
