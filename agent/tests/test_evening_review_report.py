"""The evening message (MAG-1092): one message of Maggie, written by the model, when the review changed something."""

import json
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

from app.db.turn_review_model import TurnReview
from app.llm import models
from app.review import report as report_module
from app.review.report import SYSTEM_PROMPT, report

USER = "01JDEVENNGREVEW00000000000"


class FakeWriter:
    def __init__(self, text: str = "Bonsoir monsieur. Le digest sera plus court demain."):
        self.text, self.calls = text, []
        self.messages = SimpleNamespace(create=self.create)

    async def create(self, **kwargs):
        self.calls.append(kwargs)
        return SimpleNamespace(
            content=[SimpleNamespace(text=self.text)], usage=SimpleNamespace(input_tokens=50, output_tokens=20)
        )


def run(applied: str | None, **proposal) -> TurnReview:
    return TurnReview(
        id="r", user_id=USER, turn_id="t", day="2026-11-30", type="digest", verdict="miss", rule_kind="skill",
        rule_key="digest", rule_version="1", motif="Digest trop long.", scope="personal", actions=[],
        proposal={**proposal, "applied": applied} if applied else None,
    )  # fmt: skip


def posting():
    created = SimpleNamespace(id="m1", content="Bonsoir")
    return (
        patch.object(report_module.message_service, "create", AsyncMock(return_value=created)),
        patch.object(report_module, "notify_message", AsyncMock()),
    )


async def test_one_evening_message_when_something_changed():
    writer = FakeWriter()
    create, notify = posting()
    reviews = [
        run("version", new_text="Digest court."),
        run("proposition"),
        run("suggestion", suggestion="Citer le lieu."),
    ]

    with create as created, notify:
        assert await report(writer, USER, reviews) is True

    assert len(writer.calls) == 1
    created.assert_awaited_once_with(USER, "assistant", writer.text)
    facts = json.loads(writer.calls[0]["messages"][0]["content"])
    assert [len(facts[key]) for key in ("corrections", "propositions", "suggestions")] == [1, 1, 1]
    assert facts["suggestions"][0]["texte"] == "Citer le lieu."


async def test_no_message_when_nothing_changed():
    writer = FakeWriter()
    create, notify = posting()

    with create as created, notify as notified:
        assert await report(writer, USER, [run(None), run("duplicate", suggestion="x"), run("skipped")]) is False

    assert writer.calls == []
    created.assert_not_awaited()
    notified.assert_not_awaited()


async def test_the_message_is_a_message_notification_never_an_interruption():
    create, notify = posting()

    with create, notify as notified, patch("app.mcp.client.mcp_client.call_tool", AsyncMock()) as call:
        await report(FakeWriter(), USER, [run("version", new_text="Digest court.")])

    notified.assert_awaited_once_with(USER, "m1", "Bonsoir")
    call.assert_not_awaited()
    from app.background.message_notification import notify_message

    with patch("app.background.message_notification.mcp_client.call_tool", AsyncMock()) as tool:
        await notify_message(USER, "m1", "Bonsoir")
    assert tool.await_args.args[1]["type"] == "message"


async def test_the_report_speaks_to_its_run_type_model():
    writer = FakeWriter()
    create, notify = posting()

    with create, notify:
        await report(writer, USER, [run("version", new_text="Digest court.")])

    call = writer.calls[0]
    assert call["model"] == models.model_for(models.REVIEW_REPORT)
    assert call == call | models.effort_kwargs(models.REVIEW_REPORT)
    assert call["system"] == SYSTEM_PROMPT
    assert SYSTEM_PROMPT.startswith("Tu écris le message du soir de Maggie")
