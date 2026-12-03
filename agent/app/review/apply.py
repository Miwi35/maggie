"""What the evening review does with a judge's proposal (MAG-1092).

A miss in what is personal is mended at once, as a new version of the rule by `review`, motivated by the turn:
a learned skill is patched, a shipped skill gets a preference, a preference gets a version. An instruction of
planning or behaviour, a locked skill, a passage not found: nothing is written, the correction is only proposed to the
owner. What the proposal became is kept under `proposal.applied`.
"""

import logging
from datetime import UTC, datetime, timedelta
from typing import Any

from app.db.instruction_model import InstructionKind
from app.db.instruction_repository import instruction_repo
from app.db.rule_version_model import AUTHOR_REVIEW, RULE_INSTRUCTION, RULE_SKILL
from app.db.turn_review_model import TurnReview
from app.db.turn_review_repository import turn_review_repo
from app.domain.instructions.service import instruction_service
from app.skills.cleanup import clean_skill
from app.skills.index import PassageNotFound, SkillLocked, skill_index

logger = logging.getLogger(__name__)

APPLIED_VERSION = "version"
APPLIED_PROPOSITION = "proposition"
APPLIED_SUGGESTION = "suggestion"
APPLIED_DUPLICATE = "duplicate"
APPLIED_SKIPPED = "skipped"
SUGGESTION_WINDOW = timedelta(days=30)


def _text(proposal: dict, key: str) -> str | None:
    value = proposal.get(key)
    return value.strip() if isinstance(value, str) and value.strip() else None


async def apply_proposal(
    review: TurnReview, *, user_id: str, turn_at: datetime | None = None, client: Any = None
) -> str | None:
    """Apply the proposal of a missed run by the rules above; None when it has nothing to apply.

    Never raises: a write that fails is `skipped` and the review goes on.
    """
    proposal = review.proposal
    if review.verdict != "miss" or not isinstance(proposal, dict):
        return None
    try:
        if review.scope == "generic":
            applied, proposal = await _suggest(review, proposal, user_id, client)
        else:
            applied = await _apply(review, proposal, user_id, turn_at or review.created_at)
    except Exception as e:
        logger.warning("Evening review of %s: the proposal for %s could not be applied: %s", user_id, review.turn_id, e)
        applied = APPLIED_SKIPPED
    review.proposal = {**proposal, "applied": applied}
    await turn_review_repo.set_proposal(review.id, review.proposal)
    return applied


async def _suggest(review: TurnReview, proposal: dict, user_id: str, client: Any) -> tuple[str, dict]:
    """A miss of the generic behaviour: a ticket suggestion in generic words, kept on the run and said to the owner.

    The same type and rule suggested in the last 30 days is not repeated. The text goes through the cleanup of
    personal details first."""
    text = _text(proposal, "suggestion")
    if text is None:
        return APPLIED_SKIPPED, proposal
    since = datetime.now(UTC) - SUGGESTION_WINDOW
    if await turn_review_repo.is_duplicate(user_id, review.type, review.rule_key, since):
        return APPLIED_DUPLICATE, proposal
    cleaned = await clean_skill(client, user_id, description=None, content=text)
    return APPLIED_SUGGESTION, {**proposal, "suggestion": cleaned.content}


async def _apply(review: TurnReview, proposal: dict, user_id: str, turn_at: datetime | None) -> str:
    if review.scope != "personal" or review.rule_kind == "generic":
        return APPLIED_PROPOSITION
    new_text = _text(proposal, "new_text")
    old_text = _text(proposal, "old_text")
    if new_text is None:
        return APPLIED_PROPOSITION
    motivated_by = [{"turnId": review.turn_id, "at": turn_at.isoformat() if turn_at else None}]
    note = f"Raté corrigé : {review.motif or 'raté du tour'}"
    write: dict[str, Any] = {"author": AUTHOR_REVIEW, "motivated_by": motivated_by, "note": note}
    key = review.rule_key or ""
    if review.rule_kind == RULE_SKILL:
        if skill_index.is_shipped(key):
            return await _shipped(user_id, key, old_text, new_text, write)
        if old_text is None:
            return APPLIED_PROPOSITION
        try:
            entry = await skill_index.patch(key, old_text, new_text, user_id=user_id, **write)
        except (SkillLocked, PassageNotFound):
            return APPLIED_PROPOSITION
        return APPLIED_VERSION if entry is not None else APPLIED_PROPOSITION
    if review.rule_kind == RULE_INSTRUCTION:
        instruction = await instruction_repo.get(user_id, key)
        if instruction is None or instruction.kind != InstructionKind.SKILL or old_text is None:
            return APPLIED_PROPOSITION
        return await _update_preference(user_id, instruction, old_text, new_text, write)
    return APPLIED_PROPOSITION


async def _shipped(user_id: str, name: str, old_text: str | None, new_text: str, write: dict) -> str:
    """A shipped skill is never rewritten: the correction is a preference of the owner for it."""
    if old_text is not None:
        for preference in await instruction_repo.find_for_skill(user_id, name):
            if old_text in preference.content:
                return await _update_preference(user_id, preference, old_text, new_text, write)
        return APPLIED_PROPOSITION
    await instruction_service.store(user_id, new_text, InstructionKind.SKILL, skill=name, **write)
    return APPLIED_VERSION


async def _update_preference(user_id: str, preference: Any, old_text: str, new_text: str, write: dict) -> str:
    if preference.content.count(old_text) != 1:
        return APPLIED_PROPOSITION
    updated = await instruction_service.update(
        user_id, preference.id, preference.content.replace(old_text, new_text, 1), **write
    )
    return APPLIED_VERSION if updated is not None else APPLIED_PROPOSITION
