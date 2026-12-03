"""The proaction that brings a waiting work back (MAG-1083): a one-off of the « Maggie » agenda, with its id."""

import re

WORK_MARKER = "[travail "
_MARKER = re.compile(r"^\[travail ([0-9a-f]{26})\]")


def resume_prompt(work) -> str:
    return f"{WORK_MARKER}{work.id}] Reprendre le travail « {work.title} »."


def resume_summary(work) -> str:
    return f"Travail : {work.title}"


def work_id_of(prompt: str | None) -> str | None:
    """The work a proaction resumes — the only thing the executor reads of it; None for any other proaction."""
    found = _MARKER.match(prompt or "")
    return found.group(1) if found else None
