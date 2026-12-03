"""Which model each kind of run speaks to (MAG-731).

Judgement (conversation, morning planning, digest) goes to Sonnet, mechanical work (night upkeep, trips,
ordinary proactions, utilities) to Haiku. Every call asks `model_for`; reading `settings.anthropic_model`
directly is refused by `tests/test_model_by_run.py`.
"""

from app.config import settings
from app.domain.bilan.review import BILAN_SUMMARY, RETIRED_RELANCE_SUMMARY
from app.domain.trips import is_silent_trip_run

CHAT = "chat"
PLANNING = "planning"
DIGEST = "digest"
TRIP = "trip"
NIGHT = "night"
PROACTION = "proaction"
UTILITY = "utility"
APPROVAL_REPLY = "approval_reply"
CHECKER = "checker"
RECALL_PLAN = "recall_plan"
SKILL_CLEANUP = "skill_cleanup"
REVIEW = "review"
REVIEW_REPORT = "review_report"

MODEL_BY_RUN: dict[str, str] = {
    CHAT: "sonnet",  # conversation, interruption, overlay, validated action
    PLANNING: "sonnet",
    DIGEST: "sonnet",  # morning digest, evening review
    TRIP: "haiku",
    NIGHT: "haiku",
    PROACTION: "haiku",
    UTILITY: "haiku",  # context summary, transcription, style, encoder
    APPROVAL_REPLY: "sonnet",  # owner's answer to a held action (blocking, irreversible)
    CHECKER: "sonnet",  # blocking check of an autonomous write
    RECALL_PLAN: "haiku",  # plan of the recall of a written chat turn
    SKILL_CLEANUP: "haiku",  # second pass on a skill Maggie writes
    REVIEW: "sonnet",  # evening review, a run of its own, never Maggie's prompt nor the thread
    REVIEW_REPORT: "sonnet",  # the evening message telling the owner what the review changed
}


# How hard each kind of run thinks (`output_config.effort`). Judgement gets more, mechanical work less.
EFFORT_BY_RUN: dict[str, str] = {
    CHAT: "medium",
    PLANNING: "high",
    DIGEST: "medium",
    TRIP: "low",
    NIGHT: "low",
    PROACTION: "low",
    UTILITY: "low",
    APPROVAL_REPLY: "low",
    CHECKER: "low",
    RECALL_PLAN: "low",
    SKILL_CLEANUP: "low",
    REVIEW: "high",
    REVIEW_REPORT: "low",
}

# Prefixes of the models that refuse `effort`.
NO_EFFORT_MODELS = ("claude-haiku-4-5", "claude-sonnet-4-5", "claude-3")


def model_for(run: str) -> str:
    return settings.model_aliases[MODEL_BY_RUN[run]]


def effort_for(run: str) -> str | None:
    """The effort of this run, or `None` when its model refuses `effort` (Haiku 4.5)."""
    return None if model_for(run).startswith(NO_EFFORT_MODELS) else EFFORT_BY_RUN[run]


def effort_kwargs(run: str) -> dict:
    effort = effort_for(run)
    return {"output_config": {"effort": effort}} if effort else {}


# The daily planning's prompt opens with it (`daily_planning_prompt`): fired by hand through
# `POST /agent/proaction` it is still the planning, whose writes are not an ordinary proaction's.
PLANNING_PROMPT_START = "C'est le début de la journée du "


def proaction_run(*, silent: bool, summary: str | None, prompt: str) -> str:
    """The kind of run a proaction is: the morning planning, a trip run, a digest or review, or any other."""
    if silent or prompt.startswith(PLANNING_PROMPT_START):
        return PLANNING
    if is_silent_trip_run(summary):
        return TRIP
    if summary in (BILAN_SUMMARY, RETIRED_RELANCE_SUMMARY) or "digest" in f"{summary or ''} {prompt}".lower():
        return DIGEST
    return PROACTION
