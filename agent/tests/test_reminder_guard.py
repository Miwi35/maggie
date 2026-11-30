"""MAG-339: Maggie announced « je vous rappellerai » without scheduling the reminder.

Three layers, from the inside out: the guard alone (the pattern, the bookkeeping), the
non-streamed `run_tool_loop`, and the streamed `chat_stream` — the last two driven by the
shipped fake-llm scenarios, so the fixtures a journey can use are the ones proved here.
"""

import json
from datetime import UTC, datetime
from unittest.mock import AsyncMock, MagicMock, patch
from zoneinfo import ZoneInfo

import pytest
import yaml

from app.container import Container
from app.error_tracking import CLAIM_UNBACKED
from app.providers.fake_llm import DEFAULT_FIXTURES_DIR, FakeAnthropicClient
from app.llm.claim_guard import (
    REMINDER_SIGNAL,
    SCHEDULE_TOOL,
    ClaimGuard,
    Verdict,
    claims_reminder,
)
from app.llm.runner import run_tool_loop
from app.llm.streaming import StreamingGateway
from app.llm.tools import ToolRouter
from app.native_tools import build_native_registry
from app.memory.agent_memory import MemoryBlocks
from tests.prompt_helpers import system_prompt_with

WATER = "Rappelle-moi de boire de l'eau dans 1 minute"
PLANTS = "Rappelle-moi d'arroser les plantes dans 1 minute"
MOTHER = "Rappelle-moi d'appeler ma mère dans 5 minutes"
LAUNDRY = "Rappelle-moi de sortir le linge dans 4 minutes"
SCHEDULED_ANSWER = "C'est programmé, monsieur : je vous rappellerai de boire de l'eau à 16h05."
FALSE_CLAIM = "C'est noté, monsieur. Je vous rappellerai de boire de l'eau à 16h05."

OFFERED = [{"name": "date_time", "input_schema": {}}, {"name": SCHEDULE_TOOL, "input_schema": {}}]
SECOND_ANNOUNCEMENT = "Bien sûr, je vous rappellerai d'arroser les plantes à 16h05."
REMINDER_NUDGE = {"role": "user", "content": [{"type": "text", "text": REMINDER_SIGNAL}]}
SCHEDULED = json.dumps({"id": "pro-1", "status": "pending", "scheduledAt": "2099-10-07T14:05:00+00:00"})


class TestTheClaim:
    @pytest.mark.parametrize(
        "text",
        [
            "C'est noté, monsieur. Je vous rappellerai de boire de l'eau à 16h05.",
            "JE TE RAPPELLERAI dans une minute.",
            "Je te le rappellerai demain.",
            "je vous rappelle dans 5 minutes",
            "Rappel programmé pour 16h05.",
            "Votre rappel est bien programmé.",
            "J'ai programmé un rappel à 18h.",
            "Je t'enverrai un rappel ce soir.",
            "Je vous préviendrai à 9h.",
            "Je te préviendrai demain matin.",
            "Je vous rappelle à 16h05.",
            "Je vous préviens dans 5 minutes.",
            "Rappel enregistré pour 16h05.",
            "Je te préviendrai une heure avant.",
            "Je vous préviendrai lundi.",
            "Je t'enverrai une notification à 20h44 pour appeler ta mère.",
            "Je vous enverrai une notification à 20h43.",
            "Je t\u2019enverrai une alerte dans 4 minutes.",
            "Je vous enverrai un message à 9h pour sortir le linge.",
            "Je te notifierai à 20h44.",
            "Je vous notifierai dans 5 minutes.",
            "Je te ferai signe à 16h05.",
            "Tu recevras une notification à 20h44.",
            "Vous recevrez un rappel à 16h05.",
            "Je te notifie à 23h47 pour sortir le linge.",
            "Je vous notifie dans 5 minutes.",
            "Je t'envoie une notification à 23h50.",
            "Je vous envoie un rappel à 9h.",
            "Je t'alerte à 23h50 pour vérifier le four.",
            "Je t'alerterai dans 6 minutes.",
            "Je t'avertis à 23h50.",
            "Tu seras notifié à 23h47.",
            "Vous serez prévenu à 9h.",
            "Notification programmée à 23h47.",
        ],
    )
    def test_an_announced_reminder_is_a_claim(self, text):
        assert claims_reminder(text)

    @pytest.mark.parametrize(
        "text",
        [
            "",
            "Pardon, je ne l'ai pas encore posé. Je le fais tout de suite.",
            "Je ne vous rappellerai pas, il manque l'heure.",
            "Le rappel n'a pas été programmé.",
            "Le rappel est déjà programmé pour 16h05.",
            "À quelle heure voulez-vous ce rappel ?",
            "Vous avez un déjeuner avec Alex à midi.",
            "Je te préviendrai si la météo change.",
            "Je vous rappelle que la réunion est demain à 9h.",
            "Je te préviens, la réunion est à 9h.",
            "Je ne t'enverrai pas de notification, il manque l'heure.",
            "Je t'enverrai le résumé de la réunion.",
            "Vous recevrez le devis par courriel.",
            "Je te ferai signe si j'ai du nouveau.",
            "Je ne te notifie pas, il manque l'heure.",
            "Je t'avertis que la réunion est à 9h.",
            "Je t'alerte : la réunion est à 9h.",
            "Je te notifie que ta réunion est à 9h.",
            "Je t'alerte si la réunion est à 9h.",
            "Je t'avertis : l'événement du 12 est annulé.",
            "Je te notifie dès que le colis arrive.",
            "Je t'envoie le résumé de la réunion.",
            "Tu seras notifié si le prix baisse.",
            "Vous serez prévenu de tout changement.",
        ],
    )
    def test_anything_else_is_not(self, text):
        assert not claims_reminder(text)


class TestTheGuard:
    def test_a_claim_without_the_tool_is_sent_back_once_then_accepted_and_signalled(self):
        guard = ClaimGuard(OFFERED)

        assert guard.review(FALSE_CLAIM) is Verdict.RETRY
        with patch("app.llm.claim_guard.capture_signal") as signal:
            assert guard.review(FALSE_CLAIM) is Verdict.ACCEPT
        signal.assert_called_once_with(CLAIM_UNBACKED, claim="reminder")

    def test_a_scheduled_reminder_is_never_sent_back(self):
        guard = ClaimGuard(OFFERED)
        guard.record(SCHEDULE_TOOL, SCHEDULED)

        assert guard.review(FALSE_CLAIM) is Verdict.ACCEPT

    def test_a_real_proaction_with_an_empty_error_field_backs_the_claim(self):
        # Production, 7 Oct.: the stored proaction carries `"error": null`, and the guard took
        # the key for a failure, so a reminder that was scheduled was told it was not.
        guard = ClaimGuard(OFFERED)
        guard.record(
            SCHEDULE_TOOL,
            json.dumps({"id": "p-1", "status": "pending", "response": None, "error": None, "scheduledAtLocal": "18h00"}),
        )

        assert guard.review(FALSE_CLAIM) is Verdict.ACCEPT

    def test_a_reminder_held_for_approval_is_not_scheduled_twice(self):
        guard = ClaimGuard(OFFERED)
        guard.record(SCHEDULE_TOOL, json.dumps({"status": "pending_approval", "approval_id": "a-1"}))

        assert guard.review(FALSE_CLAIM) is Verdict.ACCEPT

    @pytest.mark.parametrize("result", ['{"error": "Invalid datetime format: demain"}', "not json"])
    def test_a_failed_schedule_does_not_count(self, result):
        guard = ClaimGuard(OFFERED)
        guard.record(SCHEDULE_TOOL, result)

        assert guard.review(FALSE_CLAIM) is Verdict.RETRY

    def test_another_tool_does_not_count(self):
        guard = ClaimGuard(OFFERED)
        guard.record("date_time", '{"result": {"iso": "2026-10-07T16:05+02:00"}}')

        assert guard.review(FALSE_CLAIM) is Verdict.RETRY

    def test_an_event_with_reminders_backs_the_claim(self):
        # « préviens-moi une heure avant » is create_event's job (its `reminders`), not a proaction.
        guard = ClaimGuard(OFFERED)
        guard.record("create_event", '{"event": {"id": "e-1"}}', {"title": "Dentiste", "reminders": [60]})

        assert guard.review("C'est noté, je vous préviendrai à 9h, une heure avant.") is Verdict.ACCEPT

    def test_a_task_with_a_due_date_backs_the_claim(self):
        # MAG-703: « rappelle-moi d'aller faire X » is a task; the morning alert carries it.
        guard = ClaimGuard(OFFERED)
        guard.record("create_task", '{"id": "t-1", "title": "Faire les courses"}', {"title": "Faire les courses", "dueDate": "2026-10-29"})

        assert guard.review("Je l'ai mise dans vos tâches de jeudi, je vous la rappellerai le matin.") is Verdict.ACCEPT

    def test_a_task_without_a_due_date_does_not(self):
        guard = ClaimGuard(OFFERED)
        guard.record("create_task", '{"id": "t-1", "title": "Faire les courses"}', {"title": "Faire les courses"})

        assert guard.review(FALSE_CLAIM) is Verdict.RETRY

    def test_the_signal_states_the_fact_and_names_no_tool(self):
        for tool in ("schedule_proaction", "create_task", "create_skill", "add_instruction", "memory_write_fiche", "get_events"):
            assert tool not in REMINDER_SIGNAL

    def test_an_event_without_reminders_does_not(self):
        guard = ClaimGuard(OFFERED)
        guard.record("create_event", '{"event": {"id": "e-1"}}', {"title": "Dentiste"})

        assert guard.review(FALSE_CLAIM) is Verdict.RETRY

    def test_a_pending_reminder_from_an_earlier_turn_backs_the_claim(self):
        guard = ClaimGuard(OFFERED)
        # The API's answer since MAG-327: the proactions under a key, with their count.
        guard.record("list_proactions", json.dumps({"proactions": [{"id": "pro-1", "status": "pending"}], "count": 1}))

        assert guard.review("Oui, je vous rappellerai à 16h05.") is Verdict.ACCEPT

    def test_a_pending_series_listed_backs_the_claim(self):
        guard = ClaimGuard(OFFERED)
        listed = {"proactions": [], "series": [{"id": "ser-1", "status": "pending"}], "count": 0}
        guard.record("list_proactions", json.dumps(listed))

        assert guard.review("Oui, je vous rappellerai chaque vendredi à 18h.") is Verdict.ACCEPT

    @pytest.mark.parametrize(
        "listed, series",
        [([], []), ([{"id": "pro-1", "status": "completed"}], []), ([], [{"id": "ser-1", "status": "cancelled"}])],
    )
    def test_no_pending_reminder_listed_does_not(self, listed, series):
        guard = ClaimGuard(OFFERED)
        guard.record("list_proactions", json.dumps({"proactions": listed, "series": series, "count": len(listed)}))

        assert guard.review(FALSE_CLAIM) is Verdict.RETRY

    def test_an_answer_without_a_claim_passes(self):
        assert ClaimGuard(OFFERED).review("Vous avez trois rendez-vous demain.") is Verdict.ACCEPT

    def test_a_turn_not_offered_the_tool_is_left_alone(self):
        # The announcement of an approved schedule_proaction runs with no tools at all.
        assert ClaimGuard(None).review(FALSE_CLAIM) is Verdict.ACCEPT
        assert ClaimGuard([{"name": "date_time"}]).review(FALSE_CLAIM) is Verdict.ACCEPT

    def test_silence_after_the_relaunch_is_signalled(self):
        guard = ClaimGuard(OFFERED)
        guard.review(FALSE_CLAIM)

        with patch("app.llm.claim_guard.capture_signal") as signal:
            assert guard.review("  ") is Verdict.ACCEPT
        signal.assert_called_once_with(CLAIM_UNBACKED, claim="reminder")

    def test_silence_without_a_relaunch_is_left_alone(self):
        assert ClaimGuard(OFFERED).review("") is Verdict.ACCEPT

    def test_no_relaunch_without_room_for_it(self):
        with patch("app.llm.claim_guard.capture_signal") as signal:
            assert ClaimGuard(OFFERED).review(FALSE_CLAIM, can_retry=False) is Verdict.ACCEPT
        signal.assert_called_once_with(CLAIM_UNBACKED, claim="reminder")

    def test_the_refused_answer_is_sent_back_with_the_nudge(self):
        messages: list = []
        claim = [{"type": "text", "text": FALSE_CLAIM}]

        guard = ClaimGuard(OFFERED)
        guard.review(FALSE_CLAIM)
        guard.send_back(messages, claim)

        assert messages == [{"role": "assistant", "content": claim}, REMINDER_NUDGE]

    def test_a_blank_answer_is_not_sent_back(self):
        # The API refuses an assistant message of blank text; the claim is in an earlier step.
        messages: list = []

        ClaimGuard(OFFERED).send_back(messages, [{"type": "text", "text": "  "}])

        assert messages == [REMINDER_NUDGE]

    def test_the_nudge_is_a_round_of_the_loop_not_a_user_message(self):
        guard = ClaimGuard(OFFERED)
        guard.review(FALSE_CLAIM)
        nudge = guard.nudge()

        assert nudge["role"] == "user"
        assert nudge["content"] == [{"type": "text", "text": REMINDER_SIGNAL}]


@pytest.fixture()
def fake_client() -> FakeAnthropicClient:
    return FakeAnthropicClient(fixtures_dir=DEFAULT_FIXTURES_DIR)


@pytest.fixture()
def proactions():
    """The API's `schedule_proaction` (MAG-327): only the MCP call is replaced; `create` is that call."""
    scheduled = {"success": True, "proaction": {"id": "pro-1", "status": "pending", "scheduledAt": "2099-10-07T16:05:00+02:00"}}
    with (
        patch("app.llm.tools.mcp_client") as mcp,
        patch("app.llm.time_tool.resolve_user_timezone", AsyncMock(return_value=ZoneInfo("Europe/Paris"))),
    ):
        mcp.call_tool = AsyncMock(return_value=json.dumps(scheduled))
        mcp.create = mcp.call_tool
        yield mcp


class TestTheToolLoop:
    """`run_tool_loop`, the non-streamed path: chat, proactions."""

    async def _run(self, client, question: str) -> tuple[dict, list]:
        messages = [{"role": "user", "content": question}]
        with patch("app.runtime.loop.record_llm_usage"):
            result = await run_tool_loop(
                "Tu es Maggie.",
                messages,
                OFFERED,
                client=client,
                tool_router=ToolRouter(natives=build_native_registry()),
                user_id="user-1",
                model="fake",
            )
        return result, messages

    async def test_a_forgotten_reminder_is_scheduled_after_the_relaunch(self, fake_client, proactions):
        result, messages = await self._run(fake_client, WATER)

        assert [call["name"] for call in result["tool_calls"]] == ["date_time", SCHEDULE_TOOL]
        proactions.create.assert_awaited_once()
        name, arguments = proactions.create.await_args.args
        assert name == SCHEDULE_TOOL
        assert proactions.create.await_args.kwargs["user_id"] == "user-1"
        assert datetime.fromisoformat(arguments["scheduled_at"]) == datetime(2099, 10, 7, 14, 5, tzinfo=UTC)
        assert result["response"] == SCHEDULED_ANSWER
        # The relaunch went out as a round of the loop, after the claim it corrects.
        assert messages[4] == REMINDER_NUDGE
        assert messages[3]["role"] == "assistant"

    async def test_a_notification_promise_without_the_tool_is_relaunched(self, fake_client, proactions):
        result, _ = await self._run(fake_client, MOTHER)

        assert [call["name"] for call in result["tool_calls"]] == ["date_time", SCHEDULE_TOOL]
        proactions.create.assert_awaited_once()
        assert result["response"] == "C'est programmé : je vous enverrai une notification à 16h05 pour appeler votre mère."

    async def test_a_notification_promised_in_the_present_is_relaunched(self, fake_client, proactions):
        result, _ = await self._run(fake_client, LAUNDRY)

        assert [call["name"] for call in result["tool_calls"]] == ["date_time", SCHEDULE_TOOL]
        proactions.create.assert_awaited_once()
        assert result["response"] == "C'est programmé : je vous notifie à 16h04 pour sortir le linge."

    async def test_two_forgotten_reminders_go_out_as_written(self, fake_client, proactions):
        result, _ = await self._run(fake_client, PLANTS)

        assert result["response"] == SECOND_ANNOUNCEMENT
        proactions.create.assert_not_awaited()

    async def test_a_reminder_scheduled_first_time_is_not_relaunched(self, proactions):
        client = MagicMock()
        tool_turn = MagicMock(stop_reason="tool_use", usage=None)
        call = MagicMock(type="tool_use", id="t1", input={"prompt": "Eau", "scheduled_at": "2099-10-07T16:05:00+02:00"})
        call.name = SCHEDULE_TOOL
        tool_turn.content = [call]
        answer = MagicMock(stop_reason="end_turn", usage=None)
        answer.content = [MagicMock(text="Je vous rappellerai de boire de l'eau à 16h05.")]
        client.messages.create = AsyncMock(side_effect=[tool_turn, answer])

        with patch("app.runtime.loop.usage_kwargs", return_value={}):
            result, _ = await self._run(client, WATER)

        assert client.messages.create.await_count == 2
        assert result["response"] == "Je vous rappellerai de boire de l'eau à 16h05."


def the_bubble(events: list[dict]) -> str:
    """What a client shows once the stream is over: a TEXT_MESSAGE_START empties the bubble."""
    text = ""
    for event in events:
        if event["type"] == "TEXT_MESSAGE_START":
            text = ""
        elif event["type"] == "TEXT_MESSAGE_CONTENT":
            text += event["delta"]
    return text


async def stream_turn(client, question: str, offered: list[dict] = OFFERED) -> tuple[list[dict], list[dict]]:
    """One `chat_stream` turn on a real ToolRouter: the events, and the messages it stored."""
    saved: list[dict] = []
    router = ToolRouter(natives=build_native_registry())

    with (
        patch("app.llm.streaming.model_for", return_value="fake"),
        patch("app.llm.streaming.message_repo") as message_repo, patch("app.llm.streaming.message_service", message_repo),
        patch("app.llm.history.message_repo") as history_repo,
        patch("app.llm.history.context_repo") as history_contexts,
        patch("app.llm.contexts.message_repo") as routing_repo, patch("app.llm.contexts.message_service", routing_repo),
        patch("app.llm.contexts.context_repo") as context_repo, patch("app.llm.contexts.context_service", context_repo),
        patch("app.llm.streaming.context_repo") as tool_log,
        patch("app.runtime.loop.record_llm_usage"),
        patch("app.prompt_sources.skill_index") as prompt_skills,
    ):
        # The prompt's skill index, not the one `create_skill` writes to (`app.llm.tools`).
        prompt_skills.refresh = AsyncMock()
        prompt_skills.get_skills_index.return_value = ""
        prompt_skills.skills_for_moment.return_value = ""
        tool_log.append_tool_call = AsyncMock()
        persisted = MagicMock()
        persisted.id = "msg-1"
        persisted.role = "user"
        persisted.content = question
        persisted.context_id = "ctx-1"
        persisted.created_at = datetime(2026, 10, 7, 14, 4, tzinfo=UTC)
        history_repo.find_by_context = AsyncMock(return_value=[persisted])
        history_repo.find_recent = AsyncMock(return_value=[persisted])
        history_contexts.find_active = AsyncMock(return_value=[])
        message_repo.create = AsyncMock(side_effect=lambda **kwargs: saved.append(kwargs))
        routing_repo.update_context = AsyncMock()
        context_repo.find_active = AsyncMock(return_value=[])
        context_repo.append_tool_call = AsyncMock()
        created = MagicMock()
        created.id = "ctx-1"
        context_repo.create = AsyncMock(return_value=created)

        gateway = Container().streaming_gateway
        gateway.client = client
        gateway.system_prompt = system_prompt_with(
            personality=MagicMock(get_system_prompt=AsyncMock(return_value="Tu es Maggie.")),
            agent_memory=MagicMock(get_memory_context=AsyncMock(return_value=""), blocks=AsyncMock(return_value=MemoryBlocks())),
        )
        gateway.tool_router = MagicMock()
        gateway.tool_router.get_tool_definitions = AsyncMock(return_value=offered)
        gateway.tool_router.call_tool = AsyncMock(side_effect=router.call_tool)

        events = [event async for event in gateway.chat_stream(question, "user-1", "msg-1")]
    return events, saved


class TestTheStreamedPath:
    """`chat_stream`, what the web and the phone talk to."""

    async def _stream(self, client, question: str) -> tuple[list[dict], list[dict]]:
        return await stream_turn(client, question)

    async def test_a_forgotten_reminder_is_scheduled_after_the_relaunch(self, fake_client, proactions):
        events, saved = await self._stream(fake_client, WATER)

        proactions.create.assert_awaited_once()
        called = [e["toolName"] for e in events if e["type"] == "TOOL_CALL_END"]
        assert called == ["date_time", SCHEDULE_TOOL]
        assert [message["content"] for message in saved] == [SCHEDULED_ANSWER]
        assert the_bubble(events) == SCHEDULED_ANSWER

    async def test_two_forgotten_reminders_go_out_as_written(self, fake_client, proactions):
        events, saved = await self._stream(fake_client, PLANTS)

        proactions.create.assert_not_awaited()
        assert [message["content"] for message in saved] == [SECOND_ANNOUNCEMENT]
        assert the_bubble(events) == SECOND_ANNOUNCEMENT
        types = [event["type"] for event in events]
        assert types.count("TEXT_MESSAGE_END") == 1
        assert types[-1] == "RUN_FINISHED"

    @staticmethod
    def _scripted(tmp_path, turns: list[dict]) -> FakeAnthropicClient:
        directory = tmp_path / "fake-llm"
        directory.mkdir()
        router = {"match": {"system_contains": "routeur de contexte"}, "turns": [{"text": '{"context_id": null}'}]}
        chat = {"match": {"user_contains": "boire de l'eau"}, "turns": turns}
        (directory / "10-router.yaml").write_text(yaml.safe_dump(router, allow_unicode=True))
        (directory / "20-chat.yaml").write_text(yaml.safe_dump(chat, allow_unicode=True))
        return FakeAnthropicClient(fixtures_dir=directory)

    async def test_a_reminder_scheduled_first_time_is_not_relaunched(self, tmp_path, proactions):
        client = self._scripted(
            tmp_path,
            [
                {"tools": [{"name": "date_time", "input": {"action": "add", "minutes": 1}}]},
                {"tools": [{"name": SCHEDULE_TOOL, "input": {"prompt": "Eau", "scheduled_at": "2099-10-07T16:05:00+02:00"}}]},
                {"text": SCHEDULED_ANSWER},
            ],
        )

        events, saved = await self._stream(client, WATER)

        proactions.create.assert_awaited_once()
        assert [message["content"] for message in saved] == [SCHEDULED_ANSWER]
        assert the_bubble(events) == SCHEDULED_ANSWER

    async def test_a_claim_made_before_a_tool_call_is_reviewed(self, tmp_path, proactions):
        # The last step says nothing, so the stored answer is the claim an earlier step made.
        client = self._scripted(
            tmp_path,
            [
                {"text": FALSE_CLAIM, "tools": [{"name": "date_time", "input": {"action": "add", "minutes": 1}}]},
                {"text": "  "},
                {"text": "  "},
            ],
        )

        events, saved = await self._stream(client, WATER)

        proactions.create.assert_not_awaited()
        assert [message["content"] for message in saved] == [FALSE_CLAIM]
        assert the_bubble(events) == FALSE_CLAIM

    async def test_a_claim_left_when_the_iterations_run_out_is_signalled_not_replaced(self, tmp_path, proactions):
        lookup = {"tools": [{"name": "date_time", "input": {"action": "now"}}]}
        client = self._scripted(tmp_path, [{"text": FALSE_CLAIM, **lookup}, lookup, lookup, lookup, lookup])

        events, saved = await self._stream(client, WATER)

        assert [message["content"] for message in saved] == [FALSE_CLAIM]
        assert the_bubble(events) == FALSE_CLAIM
        assert [event["type"] for event in events].count("TEXT_MESSAGE_END") == 1
