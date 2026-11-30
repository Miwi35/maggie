"""The inventory of what Maggie can do, generated at the call from what is registered (MAG-1078)."""

import re

from app.llm.capabilities import category_of
from app.skills.document import SkillEntry

INVENTORY_SKILL = "inventaire"

_FIRST_SENTENCE = re.compile(r"(.+?\.)(?:\s|$)", re.DOTALL)
_MAX_LENGTH = 200


def _first_sentence(description: str) -> str:
    text = " ".join((description or "").split())
    match = _FIRST_SENTENCE.match(text)
    return (match.group(1) if match else text)[:_MAX_LENGTH]


def build_inventory(tools: list[dict], skills: list[SkillEntry]) -> str:
    domains: dict[str, list[str]] = {}
    for tool in tools:
        name = tool.get("name", "")
        line = f"- `{name}`"
        sentence = _first_sentence(tool.get("description", ""))
        if sentence:
            line += f" : {sentence}"
        domains.setdefault(category_of(name), []).append(line)

    lines = ["# Ce que je sais faire", ""]
    for domain, entries in domains.items():
        lines += [f"## {domain}", *entries, ""]
    lines.append("## Compétences")
    lines += [f"- {skill.name} : {skill.description}" for skill in skills]
    return "\n".join(lines)
