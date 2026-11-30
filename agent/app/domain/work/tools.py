"""`start_work` and `update_work`: Maggie opens a work in a chat turn, then keeps it up to date (MAG-1081)."""

import json
from collections.abc import Awaitable, Callable
from contextvars import ContextVar
from datetime import datetime

from app.db.work_model import Work
from app.domain.user.timezone import resolve_user_timezone
from app.domain.work.service import work_service
from app.llm.tool_failures import invalid_input
from app.runtime.tools.registry import ToolCallContext

START_WORK = "start_work"
UPDATE_WORK = "update_work"

# The work the current run executes: set by the runner on its task, read by the two tools.
current_work: ContextVar[str | None] = ContextVar("current_work", default=None)

START_WORK_TOOL = {
    "name": START_WORK,
    "description": (
        "Open a work in progress and carry it out in the background, so the owner does not wait in the chat. "
        "Open one when the request needs several specialists or several domains, or has to wait for something "
        "(a payment, a reply); a small request you answer in this turn, without a work. "
        "'title' is short; 'request' is the whole request restated, with everything the run needs; 'doneWhen' "
        "says when it is finished; 'steps' are the labels of the steps you plan. "
        "After the call, say in one sentence that you are taking care of it, and end the turn."
    ),
    "input_schema": {
        "type": "object",
        "properties": {
            "title": {"type": "string", "maxLength": 200},
            "request": {"type": "string"},
            "doneWhen": {"type": "string"},
            "steps": {"type": "array", "items": {"type": "string"}},
        },
        "required": ["title", "request", "doneWhen", "steps"],
    },
}

UPDATE_WORK_TOOL = {
    "name": UPDATE_WORK,
    "description": (
        "Keep the work you are running up to date; the owner sees it. 'now' is one sentence on what you are doing; "
        "'steps' replaces the whole list; 'waitingFor' and 'nextCheck' (ISO date and time) say what you wait for "
        "and when you will look again. Only inside a work."
    ),
    "input_schema": {
        "type": "object",
        "properties": {
            "now": {"type": "string"},
            "steps": {
                "type": "array",
                "items": {
                    "type": "object",
                    "properties": {"label": {"type": "string"}, "done": {"type": "boolean"}},
                    "required": ["label", "done"],
                },
            },
            "waitingFor": {"type": "string"},
            "nextCheck": {"type": "string", "format": "date-time"},
        },
    },
}

Launch = Callable[[Work], Awaitable[None] | None]


def _error(message: str) -> str:
    return json.dumps({"error": message}, ensure_ascii=False)


def _text(value: object) -> str:
    return value.strip() if isinstance(value, str) else ""


def _labels(value: object) -> list[dict] | None:
    if not isinstance(value, list) or not all(isinstance(label, str) and label.strip() for label in value):
        return None
    return [{"label": label.strip(), "done": False} for label in value]


def _steps(value: object) -> list[dict] | None:
    if not isinstance(value, list):
        return None
    steps = []
    for step in value:
        if not isinstance(step, dict) or not _text(step.get("label")) or not isinstance(step.get("done"), bool):
            return None
        steps.append({"label": _text(step["label"]), "done": step["done"]})
    return steps


async def handle_start_work(arguments: dict, ctx: ToolCallContext, *, launch: Launch) -> str:
    if current_work.get() is not None:
        return _error("start_work is not available inside a work: carry on with this one")
    title, request = _text(arguments.get("title")), _text(arguments.get("request"))
    steps = _labels(arguments.get("steps") or [])
    problems = [
        {"field": field, "problem": "invalid"}
        for field, ok in (("title", title), ("request", request), ("steps", steps is not None))
        if not ok
    ]
    if problems:
        return invalid_input(START_WORK, problems, START_WORK_TOOL["input_schema"])

    origin = ctx.origin if isinstance(ctx.origin, dict) else {}
    work = await work_service.create(
        ctx.user_id,
        title=title[:200],
        request=request,
        done_when=_text(arguments.get("doneWhen")) or None,
        steps=steps,
        message_id=origin.get("ref"),
        context_id=ctx.context_id,
    )
    launched = launch(work)
    if launched is not None:
        await launched
    return json.dumps({"ok": True, "workId": work.id})


async def _next_check(value: object, user_id: str) -> datetime | None:
    if not isinstance(value, str):
        return None
    try:
        at = datetime.fromisoformat(value.strip().replace("Z", "+00:00"))
    except ValueError:
        return None
    if at.tzinfo is None:
        at = at.replace(tzinfo=await resolve_user_timezone(user_id))
    return at


async def handle_update_work(arguments: dict, ctx: ToolCallContext) -> str:
    work_id = current_work.get()
    if work_id is None:
        return _error("update_work is only available inside a work")

    fields: dict = {}
    problems: list[dict] = []
    if "now" in arguments:
        fields["now"] = _text(arguments["now"]) or None
    if "steps" in arguments:
        steps = _steps(arguments["steps"])
        if steps is None:
            problems.append({"field": "steps", "problem": "invalid"})
        fields["steps"] = steps
    if "waitingFor" in arguments:
        fields["waiting_for"] = _text(arguments["waitingFor"]) or None
    if "nextCheck" in arguments:
        at = await _next_check(arguments["nextCheck"], ctx.user_id)
        if at is None:
            problems.append({"field": "nextCheck", "problem": "not an ISO 8601 date and time"})
        fields["next_check"] = at
    if problems:
        return invalid_input(UPDATE_WORK, problems, UPDATE_WORK_TOOL["input_schema"])
    if not fields:
        return _error("nothing to update: give now, steps, waitingFor or nextCheck")

    work = await work_service.update(work_id, **fields)
    if work is None:
        return _error("this work is finished")
    return json.dumps({"ok": True, "work": work.to_dict()}, ensure_ascii=False)
