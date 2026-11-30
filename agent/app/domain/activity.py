"""The activity journal (MAG-1084): one line per turn of Maggie — a message, a proaction, a planning, a night — with
what authorized it and what it cost.

Pure functions over the journal's rows (`JournalRun.to_dict()`): the route reads the rows and the owner's messages,
these say what each line shows. The costs are kept in dollars and turned into euros here, at the rate of
`settings.llm_eur_per_usd`.
"""

import re

from app.config import settings
from app.db.journal_model import CHAT, NIGHT, PLANNING, PROACTION, REVIEW
from app.db.journal_repository import proactions_scheduled
from app.metrics import cost_usd

ANSWER_MAX_CHARS = 120  # a chat line shows this much of the answer: its first sentence
OWNER_MESSAGE_MAX_CHARS = 60  # and this much of the owner's message that opened it
EMPTY_NIGHT = "Nuit sans changement"

TRIGGERS = {CHAT: "message", PROACTION: "proaction", PLANNING: "planning", NIGHT: "night", REVIEW: "night"}
_FAMILIES = ("opus", "sonnet", "haiku")
_SENTENCE_END = re.compile(r"(?<=[.!?…])\s")


def shortened(text: str, limit: int) -> str:
    """The text on one line, cut to `limit` characters with an ellipsis when it is longer."""
    text = " ".join(text.split())
    return text if len(text) <= limit else text[: limit - 1].rstrip() + "…"


def first_sentence(text: str | None, limit: int = ANSWER_MAX_CHARS) -> str:
    """The first sentence of an answer, `limit` characters at most."""
    text = " ".join((text or "").split())
    return shortened(_SENTENCE_END.split(text, maxsplit=1)[0], limit)


def model_label(model: str) -> str:
    """`Sonnet`, `Haiku`, `Opus` for the models Maggie names so; otherwise the model's own name."""
    for alias, name in settings.model_aliases.items():
        if name == model:
            return alias.capitalize()
    return next((family.capitalize() for family in _FAMILIES if family in model), model)


def _eur(usd: float) -> float:
    return round(usd * settings.llm_eur_per_usd, 6)


def usage_of(run: dict) -> dict[str, dict]:
    """What each model cost the run; a run kept before `usage_by_model` has its one model and its two counts."""
    if run.get("usageByModel") is not None:
        return run["usageByModel"]
    input_tokens, output_tokens = run.get("inputTokens", 0), run.get("outputTokens", 0)
    if not input_tokens and not output_tokens:
        return {}
    model = run.get("model") or "?"
    return {
        model: {
            "input": input_tokens,
            "output": output_tokens,
            "cacheRead": 0,
            "cacheWrite": 0,
            "costUsd": cost_usd(model, input_tokens, output_tokens),
        }
    }


def models(run: dict) -> list[dict]:
    """The models the run spoke to, the costliest first: their tokens (cache included) and their cost in euros."""
    out = [
        {
            "model": model,
            "label": model_label(model),
            "tokens": sum(int(kept.get(key, 0)) for key in ("input", "output", "cacheRead", "cacheWrite")),
            "costEur": _eur(float(kept.get("costUsd", 0.0))),
            "_usd": float(kept.get("costUsd", 0.0)),
        }
        for model, kept in usage_of(run).items()
    ]
    out.sort(key=lambda m: -m["_usd"])
    return out


def calls(run: dict) -> list[dict]:
    """The run's calls grouped by name, in the order of the first of each: how many, and the first error they met."""
    grouped: dict[str, dict] = {}
    for call in run.get("toolCalls") or []:
        name = call.get("name") or "?"
        group = grouped.setdefault(name, {"name": name, "count": 0, "error": None})
        group["count"] += 1
        group["error"] = group["error"] or call.get("error")
    return list(grouped.values())


def _what(run: dict) -> str:
    kind = run["kind"]
    if kind == PLANNING:
        count = len(run.get("scheduled") or [])
        return f"{count} proaction{'s' if count > 1 else ''} programmée{'s' if count > 1 else ''}"
    if kind == CHAT:
        return first_sentence(run.get("response"))
    if kind == NIGHT:
        return run.get("summary") or EMPTY_NIGHT
    return run.get("summary") or first_sentence(run.get("prompt"))


def _instructions(instructions: list[dict]) -> dict:
    if len(instructions) == 1:
        return {"kind": "instruction", "text": instructions[0].get("content")}
    if instructions:
        return {"kind": "instructions", "count": len(instructions)}
    return {"kind": "none"}


def authorized_by(run: dict, *, owner_message: str | None, origin: dict | None) -> dict:
    """What allowed the run: the owner's message, the instructions it came from, the night — or nothing known.

    `owner_message` is the text of the message that opened a chat turn, or that the proaction was scheduled in;
    `origin` the planning that scheduled a proaction (`{"instructions": [...]}`).
    """
    kind = run["kind"]
    if kind in (NIGHT, REVIEW):
        return {"kind": "night"}
    if kind == PLANNING:
        return {"kind": "instructions", "count": len(run.get("instructions") or [])}
    if owner_message is not None:
        return {"kind": "owner_message", "text": shortened(owner_message, OWNER_MESSAGE_MAX_CHARS)}
    if kind == PROACTION and origin is not None:
        return _instructions(origin.get("instructions") or [])
    return {"kind": "none"}


def entry(run: dict, *, owner_message: str | None = None, origin: dict | None = None) -> dict:
    """One line of the activity journal, from one journal row (`JournalRun.to_dict()`)."""
    used = models(run)
    line = {
        "id": run["id"],
        "kind": run["kind"],
        "trigger": TRIGGERS.get(run["kind"], run["kind"]),
        "status": run["status"],
        "day": run["day"],
        "startedAt": run["startedAt"],
        "durationMs": run["durationMs"],
        "error": run.get("error"),
        "what": _what(run),
        "authorizedBy": authorized_by(run, owner_message=owner_message, origin=origin),
        "tokens": sum(m["tokens"] for m in used),
        "costEur": _eur(sum(m.pop("_usd") for m in used)),
        "models": used,
        "calls": calls(run),
    }
    if run["kind"] == PLANNING:
        line["instructions"] = len(run.get("instructions") or [])
        line["scheduled"] = [
            {"summary": item.get("summary"), "scheduledAt": item.get("scheduledAt")}
            for item in run.get("scheduled") or []
        ]
    return line


def day_totals(entries: list[dict]) -> list[dict]:
    """Per day of the lines, newest first: how many turns, their tokens and their cost in euros."""
    totals: dict[str, dict] = {}
    for line in entries:
        day = totals.setdefault(line["day"], {"day": line["day"], "turns": 0, "tokens": 0, "costEur": 0.0})
        day["turns"] += 1
        day["tokens"] += line["tokens"]
        day["costEur"] += line["costEur"]
    for day in totals.values():
        day["costEur"] = round(day["costEur"], 6)
    return sorted(totals.values(), key=lambda day: day["day"], reverse=True)


def with_origin(runs: list[dict]) -> list[dict]:
    """Each proaction run gets the planning that scheduled it, when the journal still has it: its origin.

    The instructions that planning read are the closest the journal comes to « the instruction it came
    from »: the model chose among them, and nothing records which one.
    """
    planned_by = {
        scheduled["id"]: run
        for run in reversed(runs)
        if run["kind"] == PLANNING
        for scheduled in run["scheduled"]
        if scheduled.get("id")
    }
    for run in runs:
        if run["kind"] == PROACTION:
            planning = planned_by.get(run["proactionId"])
            run["origin"] = (
                {"planningId": planning["id"], "day": planning["day"], "instructions": planning["instructions"]}
                if planning
                else None
            )
    return runs


def scheduled_in_chat(runs: list[dict]) -> dict[str, str]:
    """The proactions a chat turn scheduled, each with the owner's message that opened that turn (MAG-977)."""
    return {
        scheduled["id"]: run["messageId"]
        for run in reversed(runs)
        if run["kind"] == CHAT and run.get("messageId")
        for scheduled in proactions_scheduled(run.get("toolCalls") or [])
        if scheduled.get("id")
    }
