"""Tests for the scripted LLM stand-in (MAG-95).

Two things are worth guarding here, and they are different: that the scenario
files are matched and read the way their authors expect, and that what the fake
returns really drives the *production* tool loop and streaming gateway. The
second is the whole point of the ticket — a fake the real code cannot consume
would pass every unit test and break every journey.
"""

import json
import re
import uuid
from datetime import UTC, datetime
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock, patch
from zoneinfo import ZoneInfo

import anthropic
import pytest
import yaml
from pydantic import ValidationError

from app.container import Container
from app.memory.recall_plan import SYSTEM_PROMPT
from app.config import Settings
from app.db.context_model import ContextStatus, ConversationContext
from app.providers import fake_llm as fake_module
from app.llm.claim_guard import claims_learning
from app.llm.client import create_llm_client, llm_configured
from app.llm.contexts import active_contexts_section
from app.llm.directives import HEADER
from app.providers.fake_llm import (
    DEFAULT_FIXTURES_DIR,
    FakeAnthropicClient,
    FakeTextBlock,
    FakeToolUseBlock,
    ScenarioLibrary,
    history_text,
    last_user_text,
    no_scenario_message,
    no_turn_message,
    parse_scenario,
    system_text,
    turn_index,
)
from app.llm.runner import run_tool_loop
from app.llm.streaming import StreamingGateway
from app.llm.time_tool import run_date_time
from app.llm.tool_blocks import record
from app.memory.agent_memory import MemoryBlocks
from app.runtime.loop import STEER_PREFIX
from tests.prompt_helpers import system_prompt_with


def write_scenario(directory: Path, filename: str, scenario: dict) -> Path:
    path = directory / filename
    path.write_text(yaml.safe_dump(scenario, allow_unicode=True))
    return path


@pytest.fixture()
def fixtures_dir(tmp_path: Path) -> Path:
    directory = tmp_path / "fake-llm"
    directory.mkdir()
    return directory


def build_client(directory: Path) -> FakeAnthropicClient:
    return FakeAnthropicClient(fixtures_dir=directory)


async def ask(
    client: FakeAnthropicClient,
    message: str,
    *,
    system: str = "Tu es Maggie.",
    tools=None,
    history: list[dict] | None = None,
):
    return await client.messages.create(
        model="fake",
        max_tokens=1024,
        system=system,
        messages=[*(history or []), {"role": "user", "content": message}],
        tools=tools,
    )


def text_of(message) -> str:
    return "".join(block.text for block in message.content if isinstance(block, FakeTextBlock))


class TestReadingTheRequest:
    def test_last_user_text_ignores_tool_result_batches(self):
        messages = [
            {"role": "user", "content": "mon agenda ?"},
            {"role": "assistant", "content": [{"type": "tool_use"}]},
            {"role": "user", "content": [{"type": "tool_result", "content": "{}"}]},
        ]
        assert last_user_text(messages) == "mon agenda ?"

    def test_last_user_text_is_empty_without_one(self):
        assert last_user_text([{"role": "assistant", "content": "bonjour"}]) == ""
        assert last_user_text(None) == ""

    def test_system_text_joins_cache_blocks(self):
        blocks = [
            {"type": "text", "text": "stable", "cache_control": {"type": "ephemeral"}},
            {"type": "text", "text": "volatile"},
        ]
        assert system_text(blocks) == "stable\nvolatile"
        assert system_text("plain") == "plain"
        assert system_text(None) == ""

    def test_history_text_leaves_out_the_message_being_answered(self):
        """Counting it would let a scenario "prove" the history carried what the user just typed."""
        messages = [
            {"role": "user", "content": "Où en est mon budget ?"},
            {"role": "assistant", "content": "Il tient la route."},
            {"role": "user", "content": "Reprends le fil"},
        ]

        assert history_text(messages) == "Où en est mon budget ?\nIl tient la route."

    def test_history_text_of_a_single_message_is_empty(self):
        assert history_text([{"role": "user", "content": "salut"}]) == ""
        assert history_text(None) == ""

    def test_history_text_stringifies_tool_result_batches(self):
        messages = [
            {"role": "assistant", "content": [{"type": "tool_use", "name": "get_budget"}]},
            {"role": "user", "content": "et après ?"},
        ]

        assert "get_budget" in history_text(messages)

    def test_turn_index_counts_tool_rounds(self):
        # History is plain strings, so only the current run's tool result
        # batches count — that is what lets the fake stay stateless.
        history = [{"role": "user", "content": "salut"}, {"role": "assistant", "content": "bonjour"}]
        assert turn_index(history) == 0

        after_one_round = [
            *history,
            {"role": "user", "content": "mon agenda ?"},
            {"role": "assistant", "content": [{"type": "tool_use"}]},
            {"role": "user", "content": [{"type": "tool_result"}]},
        ]
        assert turn_index(after_one_round) == 1

    def test_turn_index_ignores_the_rounds_the_history_replays(self):
        """MAG-211: the history carries past rounds, which are batches too.

        Counting them would have the fake answering with turn 3 of a scenario on the first
        call of a run — `[fake-llm] le scénario … n'a pas de tour 3` on a scenario that is
        perfectly fine.
        """
        replayed = [
            {"role": "user", "content": "ma liste ?"},
            {"role": "assistant", "content": [{"type": "tool_use", "id": "toolu_1"}]},
            {"role": "user", "content": [{"type": "tool_result", "tool_use_id": "toolu_1"}]},
            {"role": "assistant", "content": "des tomates et des piles"},
            {"role": "user", "content": "et le dernier article ?"},
        ]

        assert turn_index(replayed) == 0

        # And the current run's own round still counts, replay or no replay.
        assert turn_index([*replayed, {"role": "assistant", "content": []}, {"role": "user", "content": [{}]}]) == 1


class TestParsing:
    def test_a_turn_needs_text_or_tools(self):
        with pytest.raises(ValueError, match="neither 'text' nor 'tools'"):
            parse_scenario({"name": "x", "turns": [{}]}, source="x.yaml")

    def test_a_scenario_needs_a_turn(self):
        with pytest.raises(ValueError, match="at least one turn"):
            parse_scenario({"name": "x", "turns": []}, source="x.yaml")

    def test_name_defaults_to_the_file_name(self):
        scenario = parse_scenario({"turns": [{"text": "ok"}]}, source="30-upcoming-events.yaml")
        assert scenario.name == "30-upcoming-events"

    def test_an_invalid_regex_is_refused_at_load(self):
        # Not at match time: a `re.error` out of `resolve()` comes back as a 500
        # on /chat and as "Désolé, une erreur est survenue." on the stream, and
        # the `[fake-llm]` sentence never gets printed.
        with pytest.raises(ValueError, match="not a valid regex"):
            parse_scenario({"match": {"user_matches": "ajoute("}, "turns": [{"text": "ok"}]}, source="x.yaml")

    def test_stream_delay_defaults_to_none(self):
        assert parse_scenario({"turns": [{"text": "ok"}]}, source="x.yaml").stream_delay_ms == 0

    def test_stream_delay_is_read_from_the_scenario(self):
        scenario = parse_scenario({"stream_delay_ms": 600, "turns": [{"text": "ok"}]}, source="x.yaml")

        assert scenario.stream_delay_ms == 600

    @pytest.mark.parametrize("value", [-1, "600", 1.5, True, None])
    def test_a_bad_stream_delay_is_refused_at_load(self, value):
        with pytest.raises(ValueError, match="stream_delay_ms"):
            parse_scenario({"stream_delay_ms": value, "turns": [{"text": "ok"}]}, source="x.yaml")

    async def test_a_stream_delay_spaces_the_text_deltas_out(self, fixtures_dir):
        write_scenario(
            fixtures_dir,
            "20-slow.yaml",
            {"match": {"user_contains": "histoire"}, "stream_delay_ms": 250, "turns": [{"text": "x" * 60}]},
        )
        write_scenario(fixtures_dir, "30-fast.yaml", {"match": {"user_contains": "salut"}, "turns": [{"text": "x" * 60}]})
        client = build_client(fixtures_dir)

        async def waits(question: str) -> list[float]:
            sleeps = AsyncMock()
            with patch.object(fake_module.asyncio, "sleep", sleeps):
                async with client.messages.stream(
                    model="fake", max_tokens=1024, system="", messages=[{"role": "user", "content": question}]
                ) as stream:
                    deltas = [e.delta.text async for e in stream if e.type == "content_block_delta"]
            assert "".join(deltas) == "x" * 60
            return [call.args[0] for call in sleeps.await_args_list]

        slow = await waits("une histoire")
        assert len(slow) > 1
        assert set(slow) == {0.25}
        assert await waits("salut") == []

    def test_a_turn_can_override_the_stream_delay(self):
        scenario = parse_scenario(
            {"stream_delay_ms": 600, "turns": [{"text": "slow"}, {"text": "fast", "stream_delay_ms": 0}]},
            source="x.yaml",
        )

        assert [turn.stream_delay_ms for turn in scenario.turns] == [None, 0]

    @pytest.mark.parametrize("value", [-1, "600", 1.5, True])
    def test_a_bad_turn_stream_delay_is_refused_at_load(self, value):
        with pytest.raises(ValueError, match="stream_delay_ms"):
            parse_scenario({"turns": [{"text": "ok", "stream_delay_ms": value}]}, source="x.yaml")

    def test_stall_defaults_to_never(self):
        assert parse_scenario({"turns": [{"text": "ok"}]}, source="x.yaml").stall_after_deltas == 0

    @pytest.mark.parametrize("key", ["overloaded_times", "overloaded_retry_after_s"])
    @pytest.mark.parametrize("value", [-1, "3", 1.5, True, None])
    def test_overloaded_times_must_be_a_non_negative_integer(self, key, value):
        with pytest.raises(ValueError, match=key):
            parse_scenario({key: value, "turns": [{"text": "ok"}]}, source="x.yaml")

    @pytest.mark.parametrize("value", [-1, "3", 1.5, True, None])
    def test_a_bad_stall_is_refused_at_load(self, value):
        with pytest.raises(ValueError, match="stall_after_deltas"):
            parse_scenario({"stall_after_deltas": value, "turns": [{"text": "ok"}]}, source="x.yaml")

    async def test_a_stalled_stream_waits_after_its_deltas_and_before_its_end(self, fixtures_dir):
        write_scenario(
            fixtures_dir,
            "20-stalled.yaml",
            {"match": {"user_contains": "histoire"}, "stall_after_deltas": 2, "turns": [{"text": "x" * 72}]},
        )
        client = build_client(fixtures_dir)
        seen: list[str] = []

        async def record_sleep(seconds):
            seen.append(f"sleep {seconds}")

        with patch.object(fake_module.asyncio, "sleep", record_sleep):
            async with client.messages.stream(
                model="fake", max_tokens=1024, system="", messages=[{"role": "user", "content": "une histoire"}]
            ) as stream:
                async for event in stream:
                    if event.type == "content_block_delta":
                        seen.append("delta")

        assert seen == ["delta", "delta", f"sleep {fake_module.STALL_SECONDS}", "delta"]

    def test_a_broken_file_is_skipped_not_fatal(self, fixtures_dir):
        (fixtures_dir / "10-broken.yaml").write_text("turns: []\n")
        write_scenario(fixtures_dir, "20-fine.yaml", {"match": {"user_contains": "salut"}, "turns": [{"text": "ok"}]})

        library = ScenarioLibrary(directory=fixtures_dir)
        library.load()

        assert [s.name for s in library.scenarios] == ["20-fine"]


class TestMatching:
    async def test_a_count_question_gets_an_aggregate_recall_plan(self):
        client = FakeAnthropicClient(fixtures_dir=DEFAULT_FIXTURES_DIR)

        answer = await ask(
            client,
            "Aujourd'hui : 2026-11-23.\nDemande : « Combien de fois ce mois-ci ai-je commandé des pizzas ? »",
            system=SYSTEM_PROMPT,
        )

        plan = json.loads(text_of(answer))
        assert plan["plan"] == "agreger" and plan["termes"] == ["pizza"]
        assert re.fullmatch(r"\d{4}-\d{2}-01", plan["debut"]) and re.fullmatch(r"\d{4}-\d{2}-\d{2}", plan["fin"])

    async def test_a_due_reminder_notifies_the_owner_then_says_it(self):
        client = FakeAnthropicClient(fixtures_dir=DEFAULT_FIXTURES_DIR)
        message = "[Proaction due maintenant]\nRappel à délivrer : fermer les volets (rappel e2e)."

        first = await ask(client, message, tools=[{"name": "manage_notifications"}])
        second = await client.messages.create(
            model="fake",
            max_tokens=1024,
            system="Tu es Maggie.",
            messages=[
                {"role": "user", "content": message},
                {"role": "assistant", "content": [{"type": "tool_use", "id": "toolu_1"}]},
                {"role": "user", "content": [{"type": "tool_result", "tool_use_id": "toolu_1"}]},
            ],
            tools=[{"name": "manage_notifications"}],
        )

        assert first.content[0].name == "manage_notifications"
        assert first.content[0].input["action"] == "create" and first.content[0].input["type"] == "reminder"
        assert first.content[0].input["title"] == "Fermer les volets"
        assert text_of(second) == "C'est l'heure de fermer les volets, monsieur."

    async def test_the_skill_cleanup_scenario_gives_the_skill_back_unchanged(self):
        from app.skills.cleanup import SYSTEM_PROMPT as CLEANUP_PROMPT

        client = FakeAnthropicClient(fixtures_dir=DEFAULT_FIXTURES_DIR)
        message = json.dumps({"description": "Rappels", "content": "Étape 1\nÉtape 2"}, ensure_ascii=False)

        answer = await ask(client, message, system=CLEANUP_PROMPT)

        assert text_of(answer) == message

    async def test_the_evening_review_scenario_answers_a_tagged_run(self):
        from app.review.evening import SYSTEM_PROMPT as REVIEW_PROMPT
        from app.review.evening import valid_answer

        client = FakeAnthropicClient(fixtures_dir=DEFAULT_FIXTURES_DIR)

        answer = await ask(client, json.dumps({"tour": {"message_du_proprietaire": "ajoute le dentiste jeudi"}}), system=REVIEW_PROMPT)

        assert valid_answer(json.loads(text_of(answer)))
        assert json.loads(text_of(answer))["type"] == "créer un événement"

    async def test_the_digest_miss_scenario_wins_over_the_default_review(self):
        from app.review.evening import SYSTEM_PROMPT as REVIEW_PROMPT
        from app.review.evening import valid_answer
        from app.review.report import SYSTEM_PROMPT as REPORT_PROMPT

        client = FakeAnthropicClient(fixtures_dir=DEFAULT_FIXTURES_DIR)
        context = json.dumps(
            {"tour": {"message_du_proprietaire": "Le digest de ce matin était trop long"}}, ensure_ascii=False
        )

        answer = json.loads(text_of(await ask(client, context, system=REVIEW_PROMPT)))

        assert valid_answer(answer)
        assert (answer["verdict"], answer["scope"], answer["rule"]) == ("miss", "personal", {"kind": "skill", "key": "digest"})
        assert answer["proposal"]["new_text"] == "Digest en trois phrases au plus."
        assert "digest" in text_of(await ask(client, "{}", system=REPORT_PROMPT))

    async def test_any_other_written_message_gets_no_recall_plan(self):
        client = FakeAnthropicClient(fixtures_dir=DEFAULT_FIXTURES_DIR)
        message = (
            "Retiens ce que je t'ai dit sur la salle dans la conversation « Conversations/2026/10/x.md » "
            "à 2026-10-13 19h05"
        )

        answer = await ask(client, f"Aujourd'hui : 2026-11-23.\nDemande : « {message} »", system=SYSTEM_PROMPT)

        assert json.loads(text_of(answer)) == {"plan": "aucun"}

    async def test_user_contains_is_case_insensitive(self, fixtures_dir):
        write_scenario(fixtures_dir, "10-a.yaml", {"match": {"user_contains": "agenda"}, "turns": [{"text": "vu"}]})
        client = build_client(fixtures_dir)

        assert text_of(await ask(client, "Mon AGENDA du jour ?")) == "vu"

    async def test_all_declared_conditions_must_hold(self, fixtures_dir):
        write_scenario(
            fixtures_dir,
            "10-a.yaml",
            {"match": {"user_contains": ["agenda", "demain"]}, "turns": [{"text": "les deux"}]},
        )
        client = build_client(fixtures_dir)

        assert text_of(await ask(client, "mon agenda demain ?")) == "les deux"
        assert "[fake-llm]" in text_of(await ask(client, "mon agenda ?"))

    async def test_system_contains_separates_the_infrastructure_calls(self, fixtures_dir):
        write_scenario(
            fixtures_dir,
            "10-router.yaml",
            {"match": {"system_contains": "routeur de contexte"}, "turns": [{"text": '{"context_id": null}'}]},
        )
        write_scenario(fixtures_dir, "20-chat.yaml", {"match": {"user_contains": "salut"}, "turns": [{"text": "hello"}]})
        client = build_client(fixtures_dir)

        routed = await ask(client, "Message : salut", system="Tu es un routeur de contexte.")
        assert text_of(routed) == '{"context_id": null}'
        assert text_of(await ask(client, "salut")) == "hello"

    async def test_history_contains_matches_on_what_the_conversation_held(self, fixtures_dir):
        """The only handle a journey has on the history it was sent (MAG-13)."""
        write_scenario(
            fixtures_dir,
            "10-recall.yaml",
            {
                "match": {"user_contains": "reprends le fil", "history_contains": "où en est mon budget"},
                "turns": [{"text": "On parlait de ton budget."}],
            },
        )
        client = build_client(fixtures_dir)

        recalled = await ask(
            client,
            "Reprends le fil",
            history=[
                {"role": "user", "content": "Où en est mon budget ?"},
                {"role": "assistant", "content": "Il tient la route."},
            ],
        )
        assert text_of(recalled) == "On parlait de ton budget."

    async def test_history_contains_fails_when_the_thread_was_not_sent(self, fixtures_dir):
        """A history built from the wrong thread leaves the `[fake-llm]` sentence, which names its cause."""
        write_scenario(
            fixtures_dir,
            "10-recall.yaml",
            {
                "match": {"user_contains": "reprends le fil", "history_contains": "où en est mon budget"},
                "turns": [{"text": "On parlait de ton budget."}],
            },
        )
        client = build_client(fixtures_dir)

        answered = await ask(
            client,
            "Reprends le fil",
            history=[{"role": "user", "content": "Il me faut de la farine"}],
        )
        assert "[fake-llm]" in text_of(answered)

    async def test_history_contains_ignores_the_message_being_answered(self, fixtures_dir):
        write_scenario(
            fixtures_dir,
            "10-recall.yaml",
            {"match": {"history_contains": "mon budget"}, "turns": [{"text": "vu"}]},
        )
        client = build_client(fixtures_dir)

        assert "[fake-llm]" in text_of(await ask(client, "Où en est mon budget ?"))

    async def test_file_name_order_decides_the_winner(self, fixtures_dir):
        write_scenario(fixtures_dir, "20-second.yaml", {"match": {"user_contains": "liste"}, "turns": [{"text": "b"}]})
        write_scenario(fixtures_dir, "10-first.yaml", {"match": {"user_contains": "liste"}, "turns": [{"text": "a"}]})
        client = build_client(fixtures_dir)

        assert text_of(await ask(client, "ma liste ?")) == "a"

    async def test_the_default_is_tried_last_whatever_its_name(self, fixtures_dir):
        write_scenario(fixtures_dir, "00-default.yaml", {"default": True, "turns": [{"text": "fallback"}]})
        write_scenario(fixtures_dir, "90-precise.yaml", {"match": {"user_contains": "agenda"}, "turns": [{"text": "vu"}]})
        client = build_client(fixtures_dir)

        assert text_of(await ask(client, "mon agenda ?")) == "vu"
        assert text_of(await ask(client, "autre chose")) == "fallback"

    async def test_a_scenario_without_conditions_matches_nothing(self, fixtures_dir):
        write_scenario(fixtures_dir, "10-unreachable.yaml", {"turns": [{"text": "jamais"}]})
        client = build_client(fixtures_dir)

        assert text_of(await ask(client, "n'importe quoi")) == no_scenario_message("n'importe quoi")

    async def test_no_scenario_answers_with_its_own_cause(self, fixtures_dir):
        client = build_client(fixtures_dir)

        answer = await ask(client, "une question que personne n'a scriptée")

        assert answer.stop_reason == "end_turn"
        assert "[fake-llm] aucun scénario" in text_of(answer)
        assert "personne n'a scriptée" in text_of(answer)

    async def test_capture_groups_go_back_into_the_answer(self, fixtures_dir):
        # The one thing a scripted answer cannot hardcode: an id that changes
        # between runs.
        write_scenario(
            fixtures_dir,
            "10-router.yaml",
            {
                "match": {"system_contains": "routeur", "user_matches": 'id="([0-9A-Z]{26})"'},
                "turns": [{"text": '{"context_id": "\\1"}'}],
            },
        )
        client = build_client(fixtures_dir)

        answer = await ask(
            client,
            'Contextes existants :\n- id="01JBQF3KQXW8Z7P4M5R6T9VNCE" label="Courses"\n\nMessage : et demain ?',
            system="Tu es un routeur de contexte.",
        )

        assert json.loads(text_of(answer)) == {"context_id": "01JBQF3KQXW8Z7P4M5R6T9VNCE"}

    async def test_capture_groups_go_into_a_scripted_tool_call(self, fixtures_dir):
        # Same problem one layer down, and it made a whole tool unreachable:
        # `move_to_fallback` takes the ULID of the shop that closed, and a ULID
        # differs on every seed — so no fixture could name one and no journey
        # could exercise the tool (MAG-101). The journey says the id, the
        # scenario captures it, the real MCP call receives it.
        write_scenario(
            fixtures_dir,
            "10-fallback.yaml",
            {
                "match": {"user_matches": "magasin ([0-9A-HJKMNP-TV-Z]{26}) est fermé"},
                "turns": [
                    {
                        "tools": [
                            {
                                "name": "move_to_fallback",
                                # A nested list and a non-string beside it: both
                                # have to survive, the first expanded and the
                                # second untouched.
                                "input": {"storeId": "\\1", "also": ["\\1"], "retries": 2, "dryRun": False},
                            }
                        ]
                    }
                ],
            },
        )
        client = build_client(fixtures_dir)

        answer = await ask(
            client,
            "Le magasin 01JBQF3KQXW8Z7P4M5R6T9VNCE est fermé, déplace ce qu'il me faut ailleurs",
            tools=[{"name": "move_to_fallback"}],
        )

        tool_block = answer.content[0]
        assert tool_block.input == {
            "storeId": "01JBQF3KQXW8Z7P4M5R6T9VNCE",
            "also": ["01JBQF3KQXW8Z7P4M5R6T9VNCE"],
            "retries": 2,
            "dryRun": False,
        }

    async def test_a_tool_input_without_a_capture_group_is_left_alone(self, fixtures_dir):
        # The common case, and the one that must not become collateral damage:
        # a label is a label, whatever the scenario matched on.
        write_scenario(
            fixtures_dir,
            "10-basil.yaml",
            {
                "match": {"user_matches": "ajoute (.+)"},
                "turns": [{"tools": [{"name": "add_grocery_item", "input": {"label": "Basilic", "quantity": 1}}]}],
            },
        )
        client = build_client(fixtures_dir)

        answer = await ask(client, "ajoute du basilic", tools=[{"name": "add_grocery_item"}])

        assert answer.content[0].input == {"label": "Basilic", "quantity": 1}

    async def test_history_matches_takes_its_groups_from_the_history(self, fixtures_dir):
        # « supprime-le » names nothing: the id it means is in what the history held (MAG-211).
        write_scenario(
            fixtures_dir,
            "10-delete.yaml",
            {
                "match": {"user_contains": "supprime-le", "history_matches": 'id": "(\\w{26})'},
                "turns": [{"tools": [{"name": "delete_event", "input": {"id": "\\1"}}]}],
            },
        )
        client = build_client(fixtures_dir)

        answer = await ask(
            client,
            "Supprime-le",
            tools=[{"name": "delete_event"}],
            history=[
                {"role": "user", "content": "Crée-le"},
                {"role": "assistant", "content": 'Créé : {"id": "01JBQF3KQXW8Z7P4M5R6T9VNCE"}'},
            ],
        )

        assert answer.content[0].input == {"id": "01JBQF3KQXW8Z7P4M5R6T9VNCE"}

    async def test_history_matches_misses_when_the_history_does_not_hold_it(self, fixtures_dir):
        write_scenario(
            fixtures_dir,
            "10-delete.yaml",
            {
                "match": {"user_contains": "supprime-le", "history_matches": 'id": "(\\w{26})'},
                "turns": [{"text": "supprimé"}],
            },
        )
        client = build_client(fixtures_dir)

        answer = await ask(client, "Supprime-le", history=[{"role": "assistant", "content": "C'est noté."}])

        assert "[fake-llm]" in text_of(answer)

    async def test_results_matches_takes_its_groups_from_the_tools_of_the_current_run(self, fixtures_dir):
        # « j'ai bu mon verre d'eau » names no id: the one she needs is in the list she has just
        # called, a batch `history_text` leaves out (MAG-513).
        write_scenario(
            fixtures_dir,
            "10-tick.yaml",
            {
                "match": {"user_contains": "verre d'eau"},
                "results_matches": 'id\\W+(\\w{26})\\W+title\\W+Verre d\\W+eau',
                "turns": [
                    {"tools": [{"name": "list_routines", "input": {}}]},
                    {"tools": [{"name": "check_routine", "input": {"id": "\\1"}}]},
                ],
            },
        )
        client = build_client(fixtures_dir)
        listed = [{"id": "01JBQF3KQXW8Z7P4M5R6T9VNCE", "title": "Verre d'eau"}]

        first = await ask(client, "J'ai bu mon verre d'eau", tools=[{"name": "list_routines"}])
        second = await client.messages.create(
            model="fake",
            max_tokens=1024,
            system="Tu es Maggie.",
            tools=[{"name": "check_routine"}],
            messages=[
                {"role": "user", "content": "J'ai bu mon verre d'eau"},
                {"role": "assistant", "content": [{"type": "tool_use", "id": "t0", "name": "list_routines", "input": {}}]},
                {"role": "user", "content": [{"type": "tool_result", "tool_use_id": "t0", "content": json.dumps(listed)}]},
            ],
        )

        assert first.content[0].name == "list_routines"
        assert second.content[0].input == {"id": "01JBQF3KQXW8Z7P4M5R6T9VNCE"}

    async def test_results_matches_reads_a_text_joined_to_a_round(self):
        """07s-steer-sport-evening.yaml (MAG-1085): a message joined during the turn follows the tool results."""
        client = FakeAnthropicClient(fixtures_dir=DEFAULT_FIXTURES_DIR)
        question = "Trouve-moi une séance de sport cette semaine, en fin de journée"

        answer = await client.messages.create(
            model="fake",
            max_tokens=1024,
            system="Tu es Maggie.",
            tools=[{"name": "date_time"}],
            messages=[
                {"role": "user", "content": question},
                {"role": "assistant", "content": [{"type": "tool_use", "id": "t0", "name": "date_time", "input": {}}]},
                {
                    "role": "user",
                    "content": [
                        {"type": "tool_result", "tool_use_id": "t0", "content": "lundi 30 novembre 2026, 09:00"},
                        {"type": "text", "text": f"{STEER_PREFIX}Plutôt mardi"},
                    ],
                },
            ],
        )

        assert text_of(answer) == "Entendu, je vous la cale mardi en fin de journée."

    async def test_the_meal_scenario_looks_it_up_by_title_then_moves_it_on_the_id_found(self):
        """97-move-meal-by-name.yaml (MAG-639): `manage_meals list` with a query and no dates, then `update` on the id found."""
        client = FakeAnthropicClient(fixtures_dir=DEFAULT_FIXTURES_DIR)
        question = "Déplace le repas boeuf bourguignon à demain midi"
        meal = "01JBQF3KQXW8Z7P4M5R6T9VNCE"
        # As the tool answers it: the ligature escaped, keys in the order of ManageMealsTool::serialize().
        found = json.dumps(
            {"meals": [{"id": meal, "date": "2026-10-24", "slot": "dinner", "summary": "B\u0153uf bourguignon"}], "count": 1}
        )

        async def turn(rounds: list[dict]):
            return await client.messages.create(
                model="fake",
                max_tokens=1024,
                system="Tu es Maggie. Ne me parle que des événements des agendas Défaut et Garde Tom",
                tools=[{"name": "manage_meals"}],
                messages=[{"role": "user", "content": question}, *rounds],
            )

        lookup = [
            {"role": "assistant", "content": [{"type": "tool_use", "id": "t0", "name": "manage_meals", "input": {}}]},
            {"role": "user", "content": [{"type": "tool_result", "tool_use_id": "t0", "content": found}]},
        ]

        first = await turn([])
        second = await turn(lookup)

        assert first.content[0].input == {"action": "list", "query": "boeuf bourguignon"}
        assert second.content[0].input["action"] == "update"
        assert second.content[0].input["mealId"] == meal
        assert second.content[0].input["slot"] == "lunch"

    async def test_the_link_scenarios_preview_then_confirm_with_the_ids_the_list_gave(self):
        """91-accounts-link-*.yaml (MAG-819): `manage_accounts link` without `confirm`, then on « Oui » with `confirm: true`."""
        client = FakeAnthropicClient(fixtures_dir=DEFAULT_FIXTURES_DIR)
        kept = "01JBQF3KQXW8Z7P4M5R6T9VNCE"
        bank = "01JBQF3KQXW8Z7P4M5R6T9VNCF"
        listing = json.dumps(
            {
                "accounts": [
                    {"id": kept, "name": "Compte joint", "type": "checking"},
                    {"id": bank, "name": "N26", "type": "checking"},
                ]
            }
        )
        first_question = "Le compte N26 que la banque a créé, c'est mon compte joint"

        async def turn(messages: list[dict]):
            return await client.messages.create(
                model="fake",
                max_tokens=1024,
                system="Tu es Maggie. Ne me parle que des événements des agendas Défaut et Garde Tom",
                tools=[{"name": "manage_accounts"}],
                messages=messages,
            )

        def listed(question: str) -> list[dict]:
            return [
                {"role": "user", "content": question},
                {"role": "assistant", "content": [{"type": "tool_use", "id": "t0", "name": "manage_accounts", "input": {}}]},
                {"role": "user", "content": [{"type": "tool_result", "tool_use_id": "t0", "content": listing}]},
            ]

        preview_first = await turn([{"role": "user", "content": first_question}])
        preview = await turn(listed(first_question))
        history = [
            {"role": "user", "content": first_question},
            {"role": "assistant", "content": "Je peux rattacher… Je le fais ?"},
        ]
        confirm_first = await turn([*history, {"role": "user", "content": "Oui"}])
        confirm = await turn([*history, *listed("Oui")])

        assert preview_first.content[0].input == {"action": "list"}
        assert preview.content[0].input == {"action": "link", "accountId": kept, "bankAccountId": bank}
        assert confirm_first.content[0].input == {"action": "list"}
        assert confirm.content[0].input == {"action": "link", "accountId": kept, "bankAccountId": bank, "confirm": True}

    async def test_the_bank_statement_scenarios_read_with_a_tight_filter_then_import_only_the_chosen_refs(self):
        """89-bank-statement-*.yaml (MAG-802): `read_bank_statement` on the month with `search`, then `import_bank_transactions` on two refs."""
        client = FakeAnthropicClient(fixtures_dir=DEFAULT_FIXTURES_DIR)
        account = "01JBQF3KQXW8Z7P4M5R6T9VNCE"

        async def ask(question: str):
            return await client.messages.create(
                model="fake",
                max_tokens=1024,
                system="Tu es Maggie. Ne me parle que des événements des agendas Défaut et Garde Tom",
                tools=[{"name": "read_bank_statement"}, {"name": "import_bank_transactions"}],
                messages=[{"role": "user", "content": question}],
            )

        read = await ask(f"Montre-moi les virements de N26 en septembre, compte {account} (relevé MAG-802).")
        imported = await ask(f"Importe-les : les deux virements de N26 de septembre, compte {account}.")

        assert read.content[0].name == "read_bank_statement"
        assert read.content[0].input == {"accountId": account, "from": "2026-09-01", "to": "2026-09-30", "search": "N26"}
        assert imported.content[0].name == "import_bank_transactions"
        assert imported.content[0].input == {
            "accountId": account,
            "from": "2026-09-01",
            "to": "2026-09-30",
            "refs": ["e2e-statement-n26-1", "e2e-statement-n26-2"],
        }

    async def test_the_step_goal_scenario_changes_only_the_step_goal_of_the_health_profile(self):
        """97-health-step-goal.yaml (MAG-707): `update_health_profile` with `stepGoal` alone, then the answer."""
        client = FakeAnthropicClient(fixtures_dir=DEFAULT_FIXTURES_DIR)
        question = "Mon objectif de pas, c'est 10 000"

        async def turn(rounds: list[dict]):
            return await client.messages.create(
                model="fake",
                max_tokens=1024,
                system="Tu es Maggie.",
                tools=[{"name": "update_health_profile"}],
                messages=[{"role": "user", "content": question}, *rounds],
            )

        first = await turn([])
        second = await turn(
            [
                {"role": "assistant", "content": [{"type": "tool_use", "id": "t0", "name": "update_health_profile", "input": {}}]},
                {"role": "user", "content": [{"type": "tool_result", "tool_use_id": "t0", "content": '{"success": true}'}]},
            ]
        )

        assert first.content[0].name == "update_health_profile"
        assert first.content[0].input == {"stepGoal": 10000}
        assert "10 000 pas" in second.content[0].text

    @pytest.mark.parametrize(
        ("question", "expected", "answer"),
        [
            ("Je passe au 18:6 à partir de 13 h", {"fastingProtocol": "18:6", "fastingWindowStart": "13:00"}, "18:6"),
            ("Arrête le jeûne", {"fastingProtocol": "none"}, "Plus de jeûne"),
        ],
    )
    async def test_the_fasting_scenarios_change_the_protocol_of_the_health_profile(self, question, expected, answer):
        """97-health-fasting-*.yaml (MAG-770): `update_health_profile` with the fasting fields alone, then the answer."""
        client = FakeAnthropicClient(fixtures_dir=DEFAULT_FIXTURES_DIR)

        async def turn(rounds: list[dict]):
            return await client.messages.create(
                model="fake",
                max_tokens=1024,
                system="Tu es Maggie.",
                tools=[{"name": "update_health_profile"}],
                messages=[{"role": "user", "content": question}, *rounds],
            )

        first = await turn([])
        second = await turn(
            [
                {"role": "assistant", "content": [{"type": "tool_use", "id": "t0", "name": "update_health_profile", "input": {}}]},
                {"role": "user", "content": [{"type": "tool_result", "tool_use_id": "t0", "content": '{"success": true}'}]},
            ]
        )

        assert first.content[0].name == "update_health_profile"
        assert first.content[0].input == expected
        assert answer in second.content[0].text

    async def test_the_food_intake_scenario_records_the_salad_at_noon_today(self):
        """97-health-food-intake.yaml (MAG-748): `manage_food_intakes` create, today at noon, her figures."""
        client = FakeAnthropicClient(fixtures_dir=DEFAULT_FIXTURES_DIR)
        question = "J'ai mangé une salade César à midi"

        async def turn(rounds: list[dict]):
            return await client.messages.create(
                model="fake",
                max_tokens=1024,
                system="Tu es Maggie.",
                tools=[{"name": "manage_food_intakes"}],
                messages=[{"role": "user", "content": question}, *rounds],
            )

        first = await turn([])
        second = await turn(
            [
                {"role": "assistant", "content": [{"type": "tool_use", "id": "t0", "name": "manage_food_intakes", "input": {}}]},
                {"role": "user", "content": [{"type": "tool_result", "tool_use_id": "t0", "content": '{"success": true}'}]},
            ]
        )

        today = datetime.now(ZoneInfo("Europe/Paris")).date().isoformat()
        assert first.content[0].name == "manage_food_intakes"
        assert first.content[0].input == {
            "action": "create",
            "eatenAt": f"{today}T12:00:00+01:00",
            "label": "Salade César",
            "kcal": 450,
            "proteinG": 25,
            "carbsG": 20,
            "fatG": 30,
        }
        assert "salade César" in second.content[0].text

    async def test_the_early_repayment_scenario_acts_on_the_loan_its_list_returned(self):
        """91-loans-early-repayment.yaml (MAG-522): the update and the simulation carry the id of « Prêt immo »."""
        client = FakeAnthropicClient(fixtures_dir=DEFAULT_FIXTURES_DIR)
        question = "Mon prêt immo a les IRA au plafond légal, combien coûte un remboursement total ?"
        mortgage = "01JBQF3KQXW8Z7P4M5R6T9VNCE"
        # As the API answers it: the accent escaped, another loan listed first.
        listed = json.dumps(
            {"loans": [{"id": "01JBQF3KQXW8Z7P4M5R6T9VNCD", "name": "Crédit voiture"}, {"id": mortgage, "name": "Prêt immo"}]}
        )

        async def turn(rounds: list[dict]):
            return await client.messages.create(
                model="fake",
                max_tokens=1024,
                system="Tu es Maggie.",
                tools=[{"name": "manage_loans"}],
                messages=[{"role": "user", "content": question}, *rounds],
            )

        listing = [
            {"role": "assistant", "content": [{"type": "tool_use", "id": "t0", "name": "manage_loans", "input": {"action": "list"}}]},
            {"role": "user", "content": [{"type": "tool_result", "tool_use_id": "t0", "content": listed}]},
        ]
        updating = [
            {"role": "assistant", "content": [{"type": "tool_use", "id": "t1", "name": "manage_loans", "input": {}}]},
            {"role": "user", "content": [{"type": "tool_result", "tool_use_id": "t1", "content": '{"success":true}'}]},
        ]

        first = await turn([])
        second = await turn(listing)
        third = await turn([*listing, *updating])

        assert first.content[0].input == {"action": "list"}
        assert second.content[0].input == {"action": "update", "loanId": mortgage, "prepaymentPenaltyMode": "legal_cap"}
        assert third.content[0].input == {"action": "early_repayment", "loanId": mortgage}

    def test_a_typoed_results_pattern_is_refused_at_load_time(self):
        with pytest.raises(ValueError, match="results_matches"):
            parse_scenario({"match": {"user_contains": "x"}, "results_matches": "id(", "turns": [{"text": "ok"}]}, source="x.yaml")

    def test_a_typoed_history_pattern_is_refused_at_load_time(self):
        with pytest.raises(ValueError, match="history_matches"):
            parse_scenario({"match": {"history_matches": "id("}, "turns": [{"text": "ok"}]}, source="x.yaml")

    async def test_the_delete_scenario_reads_the_id_from_a_replayed_create_event(self):
        """76-delete-event-just-created.yaml against the history `build_history` really sends.

        The result is the API's JSON, an apostrophe in it so the repr flips its quotes —
        the shape a summary like « Rendez-vous chez l'opticien » gives in production.
        """
        event_id = "01K6ZQ8R1V3J9F0C2M4N5P6T7W"
        result = json.dumps(
            {"success": True, "event": {"id": event_id, "summary": "Vidange", "agenda": "Agenda d'Alex"}},
            separators=(",", ":"),
        )
        client = FakeAnthropicClient(fixtures_dir=DEFAULT_FIXTURES_DIR)

        answer = await ask(
            client,
            "Finalement, supprime-la.",
            tools=[{"name": "delete_event"}],
            history=[
                {"role": "user", "content": "Note-moi la vidange le 9 avril 2099 à 9h"},
                *record([{"id": "toolu_1", "name": "create_event", "input": {"title": "Vidange"}, "result": result}]),
                {"role": "assistant", "content": "J'ai ajouté la vidange le 9 avril 2099 à 9h à votre agenda."},
            ],
        )

        assert answer.content[0].name == "delete_event"
        assert answer.content[0].input == {"id": event_id}

    async def test_the_approved_deletion_is_announced_with_its_event_id(self):
        """74-delete-event-approved.yaml: the announcement is the one event's alone (MAG-394)."""
        event_id = "01K6ZQ8R1V3J9F0C2M4N5P6T7W"
        client = FakeAnthropicClient(fixtures_dir=DEFAULT_FIXTURES_DIR)

        answer = await ask(
            client,
            f'L\'utilisateur a validé delete_event({{"id": "{event_id}"}}). Résultat : {{"success": true}}. '
            "Annonce-le brièvement.",
        )

        assert text_of(answer) == f"L'événement Test validation est supprimé ({event_id})."

    async def test_the_decision_scenario_needs_the_decision_line_in_the_history(self):
        """77-decision-recalled.yaml answers only when the history carries the user's answer (MAG-336)."""
        client = FakeAnthropicClient(fixtures_dir=DEFAULT_FIXTURES_DIR)
        history = [
            {"role": "user", "content": "Supprime l'événement Test validation"},
            {"role": "assistant", "content": "Je vous demande votre accord."},
            {
                "role": "user",
                "content": "[Réponse de l'utilisateur à ta demande : Autoriser — supprimer l'événement (via chat, 14:32)]",
            },
        ]

        informed = await ask(client, "Qu'ai-je décidé ?", history=history)
        uninformed = await ask(client, "Qu'ai-je décidé ?", history=history[:2])

        assert text_of(informed) == "Vous avez autorisé la suppression : je m'en suis occupée."
        assert text_of(uninformed).startswith("[fake-llm] aucun scénario")

    async def test_a_greeting_with_a_reference_is_answered_with_that_reference(self):
        """82-greeting-reference.yaml, before the bare greeting that would also match (MAG-394)."""
        client = FakeAnthropicClient(fixtures_dir=DEFAULT_FIXTURES_DIR)

        referenced = await ask(client, "Bonjour Maggie (réf 1a2b3c4d)")
        bare = await ask(client, "Bonjour Maggie")

        assert text_of(referenced) == "Bonjour monsieur. Je suis là, dites-moi ce qu'il vous faut. (réf 1a2b3c4d)"
        assert text_of(bare) == "Bonjour monsieur. Je suis là, dites-moi ce qu'il vous faut."

    async def test_an_agenda_question_with_a_reference_reads_the_agenda_then_repeats_it(self):
        """30-upcoming-events-reference.yaml: the same tool round as the bare question (MAG-394)."""
        client = FakeAnthropicClient(fixtures_dir=DEFAULT_FIXTURES_DIR)
        question = "Qu'est-ce que j'ai de prévu aujourd'hui ? (réf 1a2b3c4d)"

        first = await ask(client, question, tools=[{"name": "get_events"}])
        assert first.content[0].name == "get_events"

        second = await client.messages.create(
            model="fake",
            system="Tu es Maggie.",
            messages=[
                {"role": "user", "content": question},
                {"role": "assistant", "content": [{"type": "tool_use"}]},
                {"role": "user", "content": [{"type": "tool_result", "content": "[]"}]},
            ],
        )
        assert text_of(second) == (
            "Vous avez un déjeuner avec Alex et votre cours de piano cette semaine. (réf 1a2b3c4d)"
        )

    async def test_the_stopped_request_stalls_and_its_correction_does_not_match_it(self):
        """97-*.yaml (MAG-320): « à elle » is stopped, « à Tom » is answered, and the note makes it say what was done."""
        client = FakeAnthropicClient(fixtures_dir=DEFAULT_FIXTURES_DIR)

        stopped = await ask(client, "Crée un événement test à elle demain")
        corrected = await ask(client, "Crée un événement test à Tom demain")
        after_action = await ask(
            client,
            "Crée un événement test à Tom demain\n\n[Message corrigé : x. Pendant ce tour tu avais déjà fait : "
            'create_event({"title":"Test"}). Ces actions n\'ont pas été défaites.]',
        )

        assert "FIN DE LA RÉPONSE" in text_of(stopped)
        assert text_of(corrected) == "Compris : un événement test à Tom demain. Quelle heure vous convient ?"
        # A « c'est noté » with no tool behind it is sent back by the claim guard, and the one-turn
        # scenario then answers « n'a pas de tour 2 » on screen.
        assert not claims_learning(text_of(corrected))
        assert not claims_learning(text_of(after_action))
        assert "je le garde ou je le supprime" in text_of(after_action)


class TestTurns:
    def _overloaded_client(self, fixtures_dir):
        write_scenario(
            fixtures_dir,
            "10-overloaded.yaml",
            {
                "match": {"user_contains": "surcharge"},
                "overloaded_times": 1,
                "overloaded_retry_after_s": 2,
                "turns": [{"text": "Reparti."}],
            },
        )
        return build_client(fixtures_dir)

    async def test_an_overloaded_scenario_answers_529_then_its_text(self, fixtures_dir):
        client = self._overloaded_client(fixtures_dir)

        with pytest.raises(anthropic.APIStatusError) as raised:
            await ask(client, "surcharge ?")
        assert raised.value.status_code == 529
        assert raised.value.response.headers["retry-after"] == "2"
        assert (await ask(client, "surcharge ?")).content[0].text == "Reparti."

        streamed = self._overloaded_client(fixtures_dir)
        request = {"model": "fake", "system": "s", "messages": [{"role": "user", "content": "surcharge ?"}]}
        stream = streamed.messages.stream(**request)
        with pytest.raises(anthropic.APIStatusError):
            async with stream:
                pass
        async with streamed.messages.stream(**request) as again:
            message = await again.get_final_message()
        assert message.content[0].text == "Reparti."

    async def test_the_overload_is_counted_per_question(self, fixtures_dir):
        client = self._overloaded_client(fixtures_dir)

        for question in ("surcharge un", "surcharge deux"):
            with pytest.raises(anthropic.APIStatusError):
                await ask(client, question)
            assert (await ask(client, question)).content[0].text == "Reparti."

    async def test_a_tool_turn_asks_for_its_tools(self, fixtures_dir):
        write_scenario(
            fixtures_dir,
            "10-agenda.yaml",
            {
                "match": {"user_contains": "agenda"},
                "turns": [
                    {"text": "Je regarde.", "tools": [{"name": "get_events", "input": {"days": 7}}]},
                    {"text": "Rien de prévu."},
                ],
            },
        )
        client = build_client(fixtures_dir)

        first = await ask(client, "mon agenda ?", tools=[{"name": "get_events"}])

        assert first.stop_reason == "tool_use"
        assert [type(block) for block in first.content] == [FakeTextBlock, FakeToolUseBlock]
        tool_block = first.content[1]
        assert (tool_block.name, tool_block.input) == ("get_events", {"days": 7})

    async def test_the_turn_follows_the_tool_rounds_already_done(self, fixtures_dir):
        write_scenario(
            fixtures_dir,
            "10-agenda.yaml",
            {
                "match": {"user_contains": "agenda"},
                "turns": [
                    {"tools": [{"name": "get_events", "input": {}}]},
                    {"text": "Rien de prévu."},
                ],
            },
        )
        client = build_client(fixtures_dir)

        second = await client.messages.create(
            model="fake",
            system="Tu es Maggie.",
            messages=[
                {"role": "user", "content": "mon agenda ?"},
                {"role": "assistant", "content": [{"type": "tool_use"}]},
                {"role": "user", "content": [{"type": "tool_result", "content": "[]"}]},
            ],
        )

        assert second.stop_reason == "end_turn"
        assert text_of(second) == "Rien de prévu."

    async def test_running_out_of_turns_says_so(self, fixtures_dir):
        write_scenario(
            fixtures_dir,
            "10-agenda.yaml",
            {"match": {"user_contains": "agenda"}, "turns": [{"tools": [{"name": "get_events"}]}]},
        )
        client = build_client(fixtures_dir)

        answer = await client.messages.create(
            model="fake",
            system="Tu es Maggie.",
            messages=[
                {"role": "user", "content": "mon agenda ?"},
                {"role": "assistant", "content": [{"type": "tool_use"}]},
                {"role": "user", "content": [{"type": "tool_result", "content": "[]"}]},
            ],
        )

        assert text_of(answer) == no_turn_message("10-agenda", 2)

    async def test_a_tool_nobody_offered_is_reported(self, fixtures_dir, caplog):
        write_scenario(
            fixtures_dir,
            "10-agenda.yaml",
            {"match": {"user_contains": "agenda"}, "turns": [{"tools": [{"name": "get_events"}]}]},
        )
        client = build_client(fixtures_dir)

        with caplog.at_level("ERROR"):
            await ask(client, "mon agenda ?", tools=[{"name": "add_grocery_item"}])

        assert "discovery.scan_dirs" in caplog.text

    async def test_usage_is_reported_so_the_metrics_path_runs(self, fixtures_dir):
        write_scenario(fixtures_dir, "10-a.yaml", {"match": {"user_contains": "salut"}, "turns": [{"text": "Bonjour"}]})
        client = build_client(fixtures_dir)

        answer = await ask(client, "salut")

        assert answer.usage.input_tokens > 0
        assert answer.usage.output_tokens > 0


class TestReload:
    async def test_a_fixture_edited_mid_session_takes_effect(self, fixtures_dir):
        path = write_scenario(
            fixtures_dir, "10-a.yaml", {"match": {"user_contains": "salut"}, "turns": [{"text": "avant"}]}
        )
        client = build_client(fixtures_dir)
        assert text_of(await ask(client, "salut")) == "avant"

        path.write_text(yaml.safe_dump({"match": {"user_contains": "salut"}, "turns": [{"text": "après"}]}))
        # No sleep: the library compares the files' bytes, not their mtimes, so
        # an edit inside one filesystem timestamp tick is still an edit.
        assert text_of(await ask(client, "salut")) == "après"

    async def test_a_deleted_file_stops_matching(self, fixtures_dir):
        path = write_scenario(
            fixtures_dir, "10-a.yaml", {"match": {"user_contains": "salut"}, "turns": [{"text": "Bonjour"}]}
        )
        client = build_client(fixtures_dir)
        assert text_of(await ask(client, "salut")) == "Bonjour"

        path.unlink()

        assert "[fake-llm]" in text_of(await ask(client, "salut"))

    async def test_a_new_file_is_picked_up(self, fixtures_dir):
        client = build_client(fixtures_dir)
        assert "[fake-llm]" in text_of(await ask(client, "salut"))

        write_scenario(fixtures_dir, "10-a.yaml", {"match": {"user_contains": "salut"}, "turns": [{"text": "Bonjour"}]})

        assert text_of(await ask(client, "salut")) == "Bonjour"


class TestTheRealToolLoop:
    """The fake, driving `run_tool_loop` and the real `ToolRouter`."""

    async def test_it_drives_a_tool_round_through_the_router(self, fixtures_dir):
        write_scenario(
            fixtures_dir,
            "10-memory.yaml",
            {
                "match": {"user_contains": "allergique"},
                "turns": [
                    {
                        "tools": [
                            {
                                "name": "memory_write_fiche",
                                "input": {
                                    "titre": "Il est allergique aux noix",
                                    "affirmations": [
                                        {"texte": "Allergique aux noix", "provenance": "dit", "source": "Conversations/x.md"}
                                    ],
                                },
                            }
                        ]
                    },
                    {"text": "C'est noté."},
                ],
            },
        )
        client = build_client(fixtures_dir)

        from app.llm.tools import ToolRouter
        from app.native_tools import build_native_registry

        messages = [{"role": "user", "content": "Je suis allergique aux noix"}]
        handler = AsyncMock(return_value='{"enregistre": true}')

        with (
            patch("app.runtime.loop.record_llm_usage"),
        ):
            result = await run_tool_loop(
                "Tu es Maggie.",
                messages,
                [{"name": "memory_write_fiche", "input_schema": {}}],
                client=client,
                tool_router=ToolRouter(natives=build_native_registry().with_handler("memory_write_fiche", handler)),
                user_id="user-1",
                model="fake",
            )

        assert result["response"] == "C'est noté."
        assert [call["name"] for call in result["tool_calls"]] == ["memory_write_fiche"]
        handler.assert_awaited_once()
        assert handler.await_args.args[0]["titre"] == "Il est allergique aux noix"
        assert handler.await_args.args[1].user_id == "user-1"
        # The loop appended the assistant turn and the tool results, which means
        # the fake's blocks were consumable by the production code.
        assert [m["role"] for m in messages] == ["user", "assistant", "user"]
        assert messages[-1]["content"][0]["tool_use_id"] == "toolu_fake_0_0"


class TestTheRealStreamingGateway:
    """The fake, driving `StreamingGateway.chat_stream` and the AG-UI events."""

    async def _events(
        self, fixtures_dir, *, question: str = "mon agenda ?", tool_results: list[str] | None = None, saved: list | None = None
    ) -> list[dict]:
        client = build_client(fixtures_dir)

        with (
            patch("app.llm.streaming.model_for", return_value="fake"),
            patch("app.llm.streaming.message_repo") as message_repo, patch("app.llm.streaming.message_service", message_repo),
            patch("app.llm.history.message_repo") as history_repo,
            patch("app.llm.history.context_repo") as history_contexts,
            patch("app.llm.contexts.message_repo") as routing_repo, patch("app.llm.contexts.message_service", routing_repo),
            patch("app.llm.contexts.context_repo") as context_repo, patch("app.llm.contexts.context_service", context_repo),
            patch("app.runtime.loop.record_llm_usage"),
        ):
            # The route persists the user message before streaming, so history
            # is where `chat_stream` finds it — returning an empty history here
            # would have the fake answering an empty question.
            persisted = MagicMock()
            persisted.id = "msg-1"
            persisted.role = "user"
            persisted.content = question
            persisted.context_id = "ctx-1"
            persisted.created_at = datetime(2026, 10, 1, 12, tzinfo=UTC)
            history_repo.find_by_context = AsyncMock(return_value=[persisted])
            history_repo.find_recent = AsyncMock(return_value=[persisted])
            history_contexts.find_active = AsyncMock(return_value=[])
            message_repo.create = AsyncMock(side_effect=lambda **kwargs: saved.append(kwargs) if saved is not None else None)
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
            gateway.tool_router.get_tool_definitions = AsyncMock(
                return_value=[
                    {"name": "get_events", "input_schema": {}},
                    {"name": "create_event", "input_schema": {}},
                ]
            )
            gateway.tool_router.call_tool = AsyncMock(side_effect=tool_results or ['{"events": []}'])

            return [event async for event in gateway.chat_stream(question, "user-1", "msg-1")]

    @pytest.fixture()
    def scripted(self, fixtures_dir):
        write_scenario(
            fixtures_dir,
            "10-router.yaml",
            {
                "match": {"system_contains": "routeur de contexte"},
                "turns": [{"text": '{"context_id": null, "label": "Agenda"}'}],
            },
        )
        write_scenario(
            fixtures_dir,
            "20-agenda.yaml",
            {
                "match": {"user_contains": "agenda"},
                "turns": [
                    {"tools": [{"name": "get_events", "input": {"days": 7}}]},
                    {"text": "Vous avez un déjeuner avec Alex aujourd'hui."},
                ],
            },
        )
        return fixtures_dir

    async def test_it_emits_the_whole_ag_ui_sequence(self, scripted):
        events = await self._events(scripted)
        types = [event["type"] for event in events]

        assert types[0] == "RUN_STARTED"
        assert types[-1] == "RUN_FINISHED"
        assert "TOOL_CALL_START" in types
        assert "TOOL_CALL_END" in types
        assert types.index("TOOL_CALL_START") < types.index("TEXT_MESSAGE_START")
        assert types.count("TEXT_MESSAGE_START") == 1
        assert types.count("TEXT_MESSAGE_END") == 1

    async def test_the_deltas_reconstitute_the_scripted_answer(self, scripted):
        events = await self._events(scripted)

        deltas = [e["delta"] for e in events if e["type"] == "TEXT_MESSAGE_CONTENT"]

        assert len(deltas) > 1, "a one-shot delta is not streaming"
        assert "".join(deltas) == "Vous avez un déjeuner avec Alex aujourd'hui."

    async def test_the_context_router_answer_reaches_the_mind_panel(self, scripted):
        events = await self._events(scripted)

        context_updates = [e for e in events if e.get("name") == "context_update"]
        assert context_updates and context_updates[0]["value"]["label"] == "Agenda"

    async def test_the_tool_result_is_reported(self, scripted):
        events = await self._events(scripted)

        results = [e for e in events if e.get("name") == "tool_result"]
        assert results and results[0]["value"] == {
            "toolCallId": "toolu_fake_0_0",
            "toolName": "get_events",
            "status": "success",
        }


def the_bubble(events: list[dict]) -> str:
    """What a client shows once the stream is over: a TEXT_MESSAGE_START empties the bubble."""
    text = ""
    for event in events:
        if event["type"] == "TEXT_MESSAGE_START":
            text = ""
        elif event["type"] == "TEXT_MESSAGE_CONTENT":
            text += event["delta"]
    return text


class TestAMultiStepAnswerKeepsOnlyItsLastStep:
    """MAG-229: the text of the steps before the last tool call is not the answer."""

    QUESTION = "note le concert des Black Wizards"
    ANNOUNCE = "Je prends une durée standard de 2 heures."
    EXCUSE = "Il y a un souci technique avec l'identifiant de votre agenda."
    FINAL = "Voilà, c'est noté : concert des Black Wizards le 2 novembre à 19h, pour deux heures."
    FAILURE = '{"error": "unknown calendar"}'

    @pytest.fixture()
    def gateway_tests(self):
        return TestTheRealStreamingGateway()

    @pytest.fixture()
    def retry_scenario(self, fixtures_dir):
        write_scenario(
            fixtures_dir,
            "10-router.yaml",
            {
                "match": {"system_contains": "routeur de contexte"},
                "turns": [{"text": '{"context_id": null, "label": "Concerts"}'}],
            },
        )
        write_scenario(
            fixtures_dir,
            "20-concert.yaml",
            {
                "match": {"user_contains": "black wizards"},
                "turns": [
                    {"text": self.ANNOUNCE, "tools": [{"name": "create_event", "input": {"calendar": "x"}}]},
                    {"text": self.EXCUSE, "tools": [{"name": "create_event", "input": {"calendar": "concerts"}}]},
                    {"text": self.FINAL},
                ],
            },
        )
        return fixtures_dir

    async def _run(self, gateway_tests, fixtures_dir):
        saved: list[dict] = []
        events = await gateway_tests._events(
            fixtures_dir,
            question=self.QUESTION,
            tool_results=[self.FAILURE, '{"id": "evt-1"}'],
            saved=saved,
        )
        return events, saved

    async def test_the_stored_message_is_the_last_step_alone(self, gateway_tests, retry_scenario):
        _, saved = await self._run(gateway_tests, retry_scenario)

        assert [message["content"] for message in saved] == [self.FINAL]

    async def test_the_bubble_ends_up_with_the_last_step_alone(self, gateway_tests, retry_scenario):
        events, _ = await self._run(gateway_tests, retry_scenario)

        assert the_bubble(events) == self.FINAL

    async def test_the_last_step_streams_token_by_token(self, gateway_tests, retry_scenario):
        events, _ = await self._run(gateway_tests, retry_scenario)

        last_start = max(i for i, e in enumerate(events) if e["type"] == "TEXT_MESSAGE_START")
        deltas = [e["delta"] for e in events[last_start:] if e["type"] == "TEXT_MESSAGE_CONTENT"]

        assert len(deltas) > 1
        assert "".join(deltas) == self.FINAL

    async def test_the_message_is_closed_once_and_the_run_finishes(self, gateway_tests, retry_scenario):
        events, _ = await self._run(gateway_tests, retry_scenario)
        types = [event["type"] for event in events]

        assert types.count("TEXT_MESSAGE_END") == 1
        assert types.index("TEXT_MESSAGE_END") > max(i for i, t in enumerate(types) if t == "TEXT_MESSAGE_START")
        assert types[-1] == "RUN_FINISHED"
        assert len({e["messageId"] for e in events if e["type"].startswith("TEXT_MESSAGE")}) == 1

    async def test_a_failure_after_a_first_step_leaves_the_apology_alone(self, gateway_tests, retry_scenario):
        saved: list[dict] = []
        events = await gateway_tests._events(
            retry_scenario,
            question=self.QUESTION,
            tool_results=[RuntimeError("tool crashed")],
            saved=saved,
        )
        apology = "Pardon, je n'y arrive pas pour l'instant. Je réessaie dans un instant."

        assert [message["content"] for message in saved] == [apology]
        assert the_bubble(events) == apology
        assert [e["type"] for e in events].count("TEXT_MESSAGE_END") == 1

    async def test_blank_lead_in_is_not_shown(self, gateway_tests, fixtures_dir):
        write_scenario(
            fixtures_dir,
            "10-router.yaml",
            {
                "match": {"system_contains": "routeur de contexte"},
                "turns": [{"text": '{"context_id": null, "label": "Concerts"}'}],
            },
        )
        write_scenario(
            fixtures_dir,
            "20-concert.yaml",
            {"match": {"user_contains": "black wizards"}, "turns": [{"text": "\n\n  " + self.FINAL}]},
        )
        saved: list[dict] = []
        events = await gateway_tests._events(fixtures_dir, question=self.QUESTION, saved=saved)

        assert the_bubble(events) == self.FINAL
        assert [message["content"] for message in saved] == [self.FINAL]

    async def test_the_shipped_retry_scenario_ends_on_its_closing_sentence(self, gateway_tests):
        saved: list[dict] = []
        events = await gateway_tests._events(
            DEFAULT_FIXTURES_DIR,
            question="Note-moi le concert des Black Wizards le 3 novembre 2099 à 19h",
            tool_results=['{"error": "No agenda found."}', '{"success": true}'],
            saved=saved,
        )
        answer = "J'ai ajouté le concert des Black Wizards le 3 novembre 2099 à 19h à votre agenda, pour deux heures."

        assert [message["content"] for message in saved] == [answer]
        assert the_bubble(events) == answer
        statuses = [e["value"]["status"] for e in events if e.get("name") == "tool_result"]
        assert statuses == ["error", "success"]

    async def test_an_answer_without_a_closing_step_falls_back_to_the_last_text_said(self, gateway_tests, fixtures_dir):
        write_scenario(
            fixtures_dir,
            "10-router.yaml",
            {
                "match": {"system_contains": "routeur de contexte"},
                "turns": [{"text": '{"context_id": null, "label": "Concerts"}'}],
            },
        )
        write_scenario(
            fixtures_dir,
            "20-concert.yaml",
            {
                "match": {"user_contains": "black wizards"},
                "turns": [
                    {"text": self.ANNOUNCE, "tools": [{"name": "create_event", "input": {}}]},
                    {"text": "   "},
                ],
            },
        )
        saved: list[dict] = []
        events = await gateway_tests._events(fixtures_dir, question=self.QUESTION, saved=saved)

        assert [message["content"] for message in saved] == [self.ANNOUNCE]
        assert the_bubble(events) == self.ANNOUNCE


class TestTheProviderSwitch:
    def test_fake_needs_no_api_key(self, monkeypatch):
        monkeypatch.setattr("app.llm.client.settings.llm_provider", "fake")
        monkeypatch.setattr("app.llm.client.settings.anthropic_api_key", "")
        monkeypatch.setattr("app.llm.client.settings.fake_llm_fixtures_dir", "")

        assert llm_configured() is True
        assert isinstance(create_llm_client(), FakeAnthropicClient)

    def test_anthropic_is_the_default_and_still_needs_one(self, monkeypatch):
        monkeypatch.setattr("app.llm.client.settings.llm_provider", "anthropic")
        monkeypatch.setattr("app.llm.client.settings.anthropic_api_key", "")

        assert llm_configured() is False

        monkeypatch.setattr("app.llm.client.settings.anthropic_api_key", "sk-test")
        assert llm_configured() is True
        assert isinstance(create_llm_client(), anthropic.AsyncAnthropic)

    def test_an_unknown_provider_is_refused_at_startup(self):
        # Refused by Settings, not by the call site: with a key present
        # `LLM_PROVIDER=Fake` would reach the real API, and without one the agent
        # would answer "the AI service is not configured" to every journey step
        # while naming nothing. Both have to fail the same way.
        with pytest.raises(ValidationError, match="LLM_PROVIDER must be one of"):
            Settings(llm_provider="Fake")

        assert Settings(llm_provider="fake").llm_provider == "fake"
        assert Settings(llm_provider="anthropic").llm_provider == "anthropic"

    def test_the_fixtures_dir_is_configurable(self, monkeypatch, fixtures_dir):
        monkeypatch.setattr("app.llm.client.settings.llm_provider", "fake")
        monkeypatch.setattr(fake_module.settings, "fake_llm_fixtures_dir", str(fixtures_dir))

        client = create_llm_client()

        assert isinstance(client, FakeAnthropicClient)
        assert client.library.directory == fixtures_dir


class TestTheShippedFixtures:
    """The files the e2e stack actually runs on."""

    def test_they_all_parse(self):
        library = ScenarioLibrary(directory=DEFAULT_FIXTURES_DIR)
        library.load()

        files = sorted(DEFAULT_FIXTURES_DIR.glob("*.yaml"))
        assert files, "the e2e stack has no scenario to run on"
        assert len(library.scenarios) == len(files)

    def test_the_overloaded_once_scenario_loads(self):
        library = ScenarioLibrary(directory=DEFAULT_FIXTURES_DIR)
        library.load()

        scenario = library.resolve("Test de surcharge du modèle (réf ab12)", "Tu es Maggie.", "")

        assert (scenario.overloaded_times, scenario.overloaded_retry_after_s) == (1, 2)
        assert scenario.render(scenario.turn(0).text, "Test de surcharge du modèle (réf ab12)", "", "").endswith(
            "(réf ab12)"
        )

    def test_the_encoding_pass_wins_over_a_journey_whose_sentence_is_in_the_passage(self):
        # A thread that carries the steering journey's sentence is encoded by the same fake: the encoding
        # scenario names the encoder's own system prompt, so it comes first whatever the passage holds.
        from app.memory.encoder import SYSTEM_PROMPT as ENCODER_PROMPT

        library = ScenarioLibrary(directory=DEFAULT_FIXTURES_DIR)
        library.load()
        passage = (
            "## 2030-11-13 11h00 — Propriétaire\nCale-moi une séance de sport cette semaine, en fin de journée.\n\n"
            "## 2030-11-13 11h02 — Propriétaire\nMa nièce Zoé est végétarienne, pense-y pour les repas de famille."
        )

        scenario = library.resolve(passage, ENCODER_PROMPT, "")

        assert scenario is not None and scenario.name == "memory-encoding"

    def test_the_steering_sentence_earlier_in_the_passage_leaves_the_night_encoding_its_turn(self):
        # The e2e users share one thread across journeys: when chat-steering ran before memory-night, its
        # sentence opened the passage the night's journey had encoded, and the steering answer (07s, sorted
        # before 13) came back instead of the JSON — no fiche, a red journey. It answers the chat's message only.
        from app.memory.encoder import SYSTEM_PROMPT as ENCODER_PROMPT
        from app.memory.encoder import build_request
        from app.memory.carte import Carte

        library = ScenarioLibrary(directory=DEFAULT_FIXTURES_DIR)
        library.load()
        passage = (
            "## 2030-11-13 11h00 — Propriétaire\nCale-moi une séance de sport cette semaine, en fin de journée.\n\n"
            "## 2030-11-13 11h05 — Propriétaire\nJ'ai emménagé à Rennes, je suis arrivé hier."
        )

        scenario = library.resolve(build_request("Conversation e2e", Carte(), [], passage), ENCODER_PROMPT, "")

        assert scenario is not None and scenario.name == "memory-night-encoding-rennes"
        assert library.resolve("Cale-moi une séance de sport cette semaine, en fin de journée.", "Tu es Maggie.", "").name == (
            "steer-sport-evening"
        )

    def test_no_catch_all_ships(self):
        # A default here would turn "nobody scripted this" into a plausible
        # answer, which is the failure mode the [fake-llm] sentence exists to
        # prevent.
        library = ScenarioLibrary(directory=DEFAULT_FIXTURES_DIR)
        library.load()

        assert [s.name for s in library.scenarios if s.is_default] == []

    async def test_the_context_router_opens_then_reuses_a_context(self):
        client = build_client(DEFAULT_FIXTURES_DIR)
        router_system = (
            "Tu es un routeur de contexte. Analyse le message et les contextes existants.\n"
            'Réponds UNIQUEMENT avec un JSON valide : {"context_id": "<id>"}'
        )

        opened = await ask(client, "Contextes existants :\n(aucun)\n\nMessage : salut", system=router_system)
        assert json.loads(text_of(opened)) == {"context_id": None, "label": "Conversation e2e"}

        # A conversation context's id is `uuid4().hex`, not a ULID like the API's
        # entities — see `ConversationContext.id`. Matching the wrong shape costs
        # nothing visible: every message simply opens a context of its own.
        context_id = uuid.uuid4().hex
        assert re.fullmatch(r"[0-9a-f]{32}", context_id)
        assert ConversationContext.id.type.length == len(context_id), "the context id format has moved"

        reused = await ask(
            client,
            f'Contextes existants :\n- id="{context_id}" label="Conversation e2e"\n\nMessage : et demain ?',
            system=router_system,
        )
        assert json.loads(text_of(reused)) == {"context_id": context_id}

    async def test_a_change_of_subject_opens_a_second_context(self):
        # The one message that must *not* join the context already open, so the
        # chat journey has a second one to find in the Mind Panel. It only works
        # because 05-context-router-new-topic.yaml is numbered below
        # 10-context-router-existing.yaml, which would otherwise answer first
        # with the id it was shown — and the symptom of losing that ordering is
        # a journey failing on "matched" with nothing naming the cause.
        client = build_client(DEFAULT_FIXTURES_DIR)
        router_system = "Tu es un routeur de contexte. Analyse le message et les contextes existants."
        context_id = uuid.uuid4().hex

        switched = await ask(
            client,
            f'Contextes existants :\n- id="{context_id}" label="Conversation e2e"\n\n'
            "Message : Parlons de mes finances, où en est mon budget ?",
            system=router_system,
        )

        assert json.loads(text_of(switched)) == {"context_id": None, "label": "Budget e2e"}

        # And the chat side answers that same message, so the switch does not
        # end on "[fake-llm] aucun scénario".
        assert "[fake-llm]" not in text_of(await ask(client, "Parlons de mes finances, où en est mon budget ?"))

    async def test_an_older_thread_can_be_picked_back_up(self):
        """04 + 72, the pair the MAG-13 journey rests on.

        The router has to answer with the id of « Budget e2e » even though it is not the
        first thread in the list — 10-context-router-existing.yaml would answer with the
        first one, and the journey would then assert the history of the wrong thread. And
        the chat side must be unreachable without that thread's own messages, which is what
        makes the journey a proof rather than a wording check.
        """
        client = build_client(DEFAULT_FIXTURES_DIR)
        router_system = "Tu es un routeur de contexte. Analyse le message et les contextes existants."
        current, budget = uuid.uuid4().hex, uuid.uuid4().hex

        routed = await ask(
            client,
            f'Contextes existants :\n- id="{current}" label="Conversation e2e"\n'
            f'- id="{budget}" label="Budget e2e"\n\n'
            "Message : Reprends le fil de mon budget, s'il te plaît",
            system=router_system,
        )
        assert json.loads(text_of(routed)) == {"context_id": budget}

        # Without the thread's messages: no scenario, and a failure that names its cause.
        unaware = await ask(client, "Reprends le fil de mon budget, s'il te plaît")
        assert "[fake-llm]" in text_of(unaware)

        # With them: the scripted answer the journey asserts.
        aware = await ask(
            client,
            "Reprends le fil de mon budget, s'il te plaît",
            history=[
                {"role": "user", "content": "[fil « Budget e2e »] Parlons de mes finances, où en est mon budget ?"},
                {"role": "assistant", "content": "Votre budget tient la route ce mois-ci."},
            ],
        )
        assert "je reprends le fil" in text_of(aware)

    async def test_an_interrupted_dictation_is_acknowledged_not_repeated(self):
        """MAG-223: the 41 trio, in order — only the history differs, so only the history may decide."""
        client = build_client(DEFAULT_FIXTURES_DIR)
        sentence = "Ajoute des tomates à la liste de courses"
        first_answer = [
            {"role": "user", "content": sentence},
            {"role": "assistant", "content": "C'est ajouté : quatre tomates, au primeur du marché."},
        ]
        cut = [
            *first_answer,
            {"role": "user", "content": sentence},
            {
                "role": "assistant",
                "content": "Il était une fois\n\n(Le user t'a coupé la parole : ne reprends pas ton histoire.)",
            },
        ]

        assert (await ask(client, sentence)).stop_reason == "tool_use"
        assert "FIN DE L'HISTOIRE" in text_of(await ask(client, sentence, history=first_answer))
        acknowledged = text_of(await ask(client, sentence, history=cut))
        assert "je ne reprends pas" in acknowledged
        assert "FIN DE L'HISTOIRE" not in acknowledged

    def test_the_long_story_stalls_before_its_end(self):
        library = ScenarioLibrary(directory=DEFAULT_FIXTURES_DIR)
        library.load()

        story = next(s for s in library.scenarios if s.name == "dictated-long-story")
        text = story.turns[0].text

        # A pace is a race against the CI emulator, which lost twice (main, 6985e58 and 31a3bcb):
        # the story has to wait for the mic whatever the journey's speed.
        assert 0 < story.stall_after_deltas < len(text) / 24, "the story must stall before its last words"

    async def test_the_voice_path_cleans_the_stubbed_whisper_sentence(self):
        client = build_client(DEFAULT_FIXTURES_DIR)

        answer = await ask(
            client,
            "Tu es un assistant de transcription. […]\n\nTexte dicté :\n"
            "euh ajoute des tomates à la liste de courses s'il te plaît",
            system="",
        )

        cleaned = text_of(answer)
        assert "euh" not in cleaned
        # And the cleaned sentence is itself scripted, so dictating ends on a
        # real write.
        assert "[fake-llm]" not in text_of(await ask(client, cleaned))

    async def test_asking_for_the_agenda_calls_the_calendar_tool(self):
        client = build_client(DEFAULT_FIXTURES_DIR)

        answer = await ask(client, "Qu'est-ce que j'ai de prévu aujourd'hui ?")

        assert answer.stop_reason == "tool_use"
        assert [block.name for block in answer.content if isinstance(block, FakeToolUseBlock)] == [
            "get_events"
        ]

    async def test_booking_an_appointment_calls_the_write_tool(self):
        client = build_client(DEFAULT_FIXTURES_DIR)

        answer = await ask(client, "Note-moi un dentiste le 12 mars 2099 à 14h")

        assert answer.stop_reason == "tool_use"
        booked = next(block for block in answer.content if isinstance(block, FakeToolUseBlock))
        assert booked.name == "create_event"
        # Read by the chat journey to find what Maggie wrote, so the two have to
        # agree: a title edited here and not there fails on an empty collection.
        assert booked.input["title"] == "Dentiste"
        assert booked.input["start_date"].startswith("2099-")

    async def test_a_holiday_is_booked_as_one_whole_day_event_with_a_last_day(self):
        client = build_client(DEFAULT_FIXTURES_DIR)

        answer = await ask(client, "Ajoute les vacances du 22 décembre 2099 au 3 janvier 2100")

        assert answer.stop_reason == "tool_use"
        call = next(block for block in answer.content if isinstance(block, FakeToolUseBlock))
        assert call.name == "create_event"
        # Read by the chat journey: no duration, no recurrence, the end excluded (MAG-382).
        assert call.input == {
            "title": "Vacances d'hiver",
            "start_date": "2099-12-22",
            "end_date": "2100-01-04",
            "all_day": True,
        }

    async def test_shifting_an_evening_sends_the_whole_schedule_and_the_captured_id(self):
        client = build_client(DEFAULT_FIXTURES_DIR)
        event_id = "01ARZ3NDEKTSV4RRFFQ69G5FAV"

        answer = await ask(client, f"Décale la soirée à jeudi ({event_id})")

        assert answer.stop_reason == "tool_use"
        call = next(block for block in answer.content if isinstance(block, FakeToolUseBlock))
        assert call.name == "update_event"
        # A start and an end, in full, and no duration: the contract of MAG-321.
        assert call.input == {
            "id": event_id,
            "start_date": "2098-03-20",
            "start_time": "19:00",
            "end_date": "2098-03-21",
            "end_time": "00:00",
        }

    async def test_a_provisional_lunch_is_booked_tentative_then_confirmed_by_id(self):
        """MAG-246: « provisoire » sends `status: tentative`, « confirme » only `status: confirmed`."""
        client = build_client(DEFAULT_FIXTURES_DIR)
        event_id = "01ARZ3NDEKTSV4RRFFQ69G5FAV"

        created = await ask(client, "Ajoute un déjeuner provisoire jeudi à midi")
        call = next(block for block in created.content if isinstance(block, FakeToolUseBlock))
        assert call.name == "create_event"
        assert call.input["status"] == "tentative"
        assert call.input["title"] == "Déjeuner provisoire (MAG-246)"

        confirmed = await ask(client, f"Confirme le déjeuner de jeudi ({event_id})")
        call = next(block for block in confirmed.content if isinstance(block, FakeToolUseBlock))
        assert call.name == "update_event"
        assert call.input == {"id": event_id, "status": "confirmed"}

    async def test_a_call_across_timezones_converts_with_date_time_before_booking(self):
        client = build_client(DEFAULT_FIXTURES_DIR)
        question = "Rappelle-moi d'appeler Kévin le 14 juillet 2099 à 10 h chez lui, il vit à Fort-de-France"

        convert = await ask(client, question)
        assert convert.stop_reason == "tool_use"
        call = next(block for block in convert.content if isinstance(block, FakeToolUseBlock))
        assert call.name == "date_time"
        assert call.input["action"] == "convert"

        # What the scenario scripts as the booking hour is what date_time really answers:
        # the journey asserts the booked instant, so the two must not drift apart.
        converted = run_date_time(call.input, ZoneInfo("Europe/Paris"))
        assert converted["target"]["iso"] == "2099-07-14T16:00+02:00"
        booking = yaml.safe_load((DEFAULT_FIXTURES_DIR / "38-create-event-timezone.yaml").read_text())["turns"][1]
        assert booking["tools"][0]["input"]["start_time"] == "16:00"

    async def test_a_proaction_prompt_has_something_to_say(self):
        # `POST /agent/proaction` runs the tool loop with no conversation history
        # of its own, so nothing else in this directory covers that entry point.
        client = build_client(DEFAULT_FIXTURES_DIR)

        answer = await ask(client, "Rappelle-lui de sortir les poubelles")

        assert answer.stop_reason == "end_turn"
        assert "[fake-llm]" not in text_of(answer)

    async def test_a_proaction_needs_the_thread_summaries_in_its_prompt(self):
        """The chat journey's proof that a proaction knows the conversation (MAG-14)."""
        client = build_client(DEFAULT_FIXTURES_DIR)

        without = await ask(client, "Fais le point sur sa semaine")
        assert "[fake-llm]" in text_of(without)

        # The section as `contexts.py` really renders it: a needle matched against a
        # system prompt this test invented would prove only itself.
        thread = MagicMock()
        thread.label = "Conversation e2e"
        thread.summary = "Résumé e2e : l'utilisateur organise sa semaine avec Maggie."
        thread.status = ContextStatus.ACTIVE
        with patch("app.llm.contexts.context_repo") as repo, patch("app.llm.contexts.context_service", repo):
            repo.find_active = AsyncMock(return_value=[thread])
            section = await active_contexts_section("user-1")

        with_summary = await ask(client, "Fais le point sur sa semaine", system=f"Tu es Maggie.{section}")
        assert "[fake-llm]" not in text_of(with_summary)

    async def test_a_behaviour_preference_is_filed_as_one(self):
        """The kind decides who ever reads the directive again, so the journey asserts it (MAG-22)."""
        client = build_client(DEFAULT_FIXTURES_DIR)

        answer = await ask(client, "Tutoie-moi et évite les emojis")

        assert answer.stop_reason == "tool_use"
        stored = next(block for block in answer.content if isinstance(block, FakeToolUseBlock))
        assert stored.name == "add_instruction"
        # `planning` here would store the sentence where only the daily planning
        # reads it — the exact bug MAG-22 fixed, and invisible from the answer.
        assert stored.input == {"content": "Tutoie-moi et évite les emojis", "kind": "behavior"}

    async def test_limiting_her_to_some_agendas_is_filed_as_a_behaviour_directive(self):
        """A rule she gives herself is read in every answer, so it is `behavior`, not `planning` (MAG-325)."""
        client = build_client(DEFAULT_FIXTURES_DIR)

        for wording in ("Ne me parle que de Défaut et Garde Tom", "Ne me parle que des événements de Défaut et Garde Tom"):
            answer = await ask(client, wording)
            assert answer.stop_reason == "tool_use", wording

        stored = next(block for block in answer.content if isinstance(block, FakeToolUseBlock))
        assert stored.name == "add_instruction"
        assert stored.input["kind"] == "behavior"
        assert "Défaut et Garde Tom" in stored.input["content"]

    async def test_tomorrow_is_read_with_the_agendas_the_directive_limits_her_to(self):
        client = build_client(DEFAULT_FIXTURES_DIR)

        without = await ask(client, "Qu'est-ce que j'ai demain ?", system="Tu es Maggie.")
        assert "[fake-llm]" in text_of(without)

        with_directive = await ask(
            client,
            "Qu'est-ce que j'ai demain ?",
            system=f"Tu es Maggie.{HEADER}\n- Ne me parle que des événements des agendas Défaut et Garde Tom",
        )

        call = next(block for block in with_directive.content if isinstance(block, FakeToolUseBlock))
        assert call.name == "get_events"
        assert call.input["agendas"] == ["Défaut", "Garde Tom"]

    async def test_an_event_named_by_the_owner_is_searched_by_title_with_no_window(self):
        """The 7 Oct. conversation: `days: 7` missed a series starting in 8 days (MAG-325)."""
        client = build_client(DEFAULT_FIXTURES_DIR)

        answer = await ask(client, "Supprime le piano du jeudi")

        call = next(block for block in answer.content if isinstance(block, FakeToolUseBlock))
        assert call.name == "get_events"
        assert call.input == {"query": "piano"}

    async def test_a_product_nearly_out_is_told_to_update_stock_not_added_to_the_list(self):
        """Telling the stock is not adding a line: update_stock restocks by itself (MAG-294)."""
        client = build_client(DEFAULT_FIXTURES_DIR)

        answer = await ask(client, "Je n'ai presque plus de riz")

        assert answer.stop_reason == "tool_use"
        calls = [block for block in answer.content if isinstance(block, FakeToolUseBlock)]
        assert [(call.name, call.input) for call in calls] == [("update_stock", {"product": "Riz", "state": "low"})]

    async def test_a_product_run_out_is_told_to_update_stock_as_out(self):
        client = build_client(DEFAULT_FIXTURES_DIR)

        answer = await ask(client, "Je n'ai plus de légumes pour couscous")

        assert answer.stop_reason == "tool_use"
        calls = [block for block in answer.content if isinstance(block, FakeToolUseBlock)]
        assert [(call.name, call.input) for call in calls] == [
            ("update_stock", {"product": "Légumes pour couscous", "state": "out"})
        ]

    async def test_the_two_stock_scenarios_close_with_an_answer_after_the_tool(self):
        client = build_client(DEFAULT_FIXTURES_DIR)

        for scenario in ("49-stock-low-rice.yaml", "51-stock-out-couscous.yaml"):
            turns = yaml.safe_load((DEFAULT_FIXTURES_DIR / scenario).read_text())["turns"]
            assert "tools" in turns[0]
            assert "tools" not in turns[-1] and turns[-1]["text"], scenario

        # The words that make a scenario match are the owner's, so a nearby
        # sentence must not fall into the other one.
        other = await ask(client, "Je n'ai plus de riz")
        assert "[fake-llm]" in text_of(other)

    async def test_generating_the_week_offers_the_choice_instead_of_announcing_an_addition(self):
        """Meals put nothing on the list by themselves any more: she offers to choose (MAG-300)."""
        client = build_client(DEFAULT_FIXTURES_DIR)

        first = await ask(client, "Prépare les courses du 2099-04-06 au 2099-04-12")

        assert first.stop_reason == "tool_use"
        calls = [block for block in first.content if isinstance(block, FakeToolUseBlock)]
        assert [(call.name, call.input) for call in calls] == [
            ("generate_grocery_list", {"fromDate": "2099-04-06", "toDate": "2099-04-12"})
        ]
        turns = yaml.safe_load((DEFAULT_FIXTURES_DIR / "44-grocery-generate.yaml").read_text())["turns"]
        answer = turns[-1]["text"]
        assert "ce qui revient régulièrement" in answer
        assert "choisir les ingrédients" in answer
        assert "repas de la semaine et" not in answer, "it must not claim to have added the meals' ingredients"

    async def test_planning_a_meal_offers_the_choice_instead_of_announcing_an_addition(self):
        client = build_client(DEFAULT_FIXTURES_DIR)
        recipe_id = "01JZZZZZZZZZZZZZZZZZZZZZZZ"

        first = await ask(client, f"planifie la recette {recipe_id} pour le dîner du 2099-04-08")

        assert first.stop_reason == "tool_use"
        calls = [block for block in first.content if isinstance(block, FakeToolUseBlock)]
        assert [(call.name, call.input) for call in calls] == [
            (
                "manage_meals",
                {"action": "create", "slot": "dinner", "recipeIds": recipe_id, "date": "2099-04-08"},
            )
        ]
        turns = yaml.safe_load((DEFAULT_FIXTURES_DIR / "47-meal-plan.yaml").read_text())["turns"]
        answer = turns[-1]["text"]
        assert "ajouté les ingrédients" not in answer
        assert "choisir les ingrédients" in answer

    async def test_the_voice_she_was_asked_for_needs_the_preference_in_the_prompt(self):
        """The chat journey's proof of the injection, and why it is a proof."""
        client = build_client(DEFAULT_FIXTURES_DIR)

        without = await ask(client, "Dis-moi bonjour", system="Tu es Maggie.")
        assert "[fake-llm]" in text_of(without)

        # The section as `directives.py` really renders it, header included: a needle
        # matched against a system prompt this test invented would prove only itself.
        with_preference = await ask(
            client,
            "Dis-moi bonjour",
            system=f"Tu es Maggie.{HEADER}\n- Tutoie-moi et évite les emojis",
        )
        assert "[fake-llm]" not in text_of(with_preference)


PICTURE = {"type": "image", "source": {"type": "base64", "media_type": "image/jpeg", "data": "/9j/AAAA"}}


def with_picture(text: str) -> dict:
    return {"role": "user", "content": [PICTURE, {"type": "text", "text": text}]}


class TestAQuestionWithAPicture:
    """The turn the overlay sends over a screenshot is a list, image then text (MAG-214)."""

    def test_its_text_is_what_the_user_said(self):
        assert last_user_text([with_picture("c'est quoi ce produit ?")]) == "c'est quoi ce produit ?"

    def test_it_is_not_a_tool_round(self):
        assert turn_index([with_picture("c'est quoi ?")]) == 0
        assert (
            turn_index(
                [
                    with_picture("c'est quoi ?"),
                    {"role": "assistant", "content": [{"type": "tool_use"}]},
                    {"role": "user", "content": [{"type": "tool_result", "content": "{}"}]},
                ]
            )
            == 1
        )

    def test_the_picture_bytes_are_not_history_text(self):
        messages = [with_picture("c'est quoi ?"), {"role": "user", "content": "et le prix ?"}]

        assert "/9j/AAAA" not in history_text(messages)

    async def test_user_has_image_matches_only_a_turn_with_one(self, fixtures_dir):
        write_scenario(
            fixtures_dir, "03-image.yaml", {"match": {"user_has_image": True}, "turns": [{"text": "une cafetière"}]}
        )
        write_scenario(fixtures_dir, "20-chat.yaml", {"match": {"user_contains": "produit"}, "turns": [{"text": "texte"}]})
        client = build_client(fixtures_dir)

        seen = await client.messages.create(model="fake", messages=[with_picture("c'est quoi ce produit ?")])
        unseen = await ask(client, "c'est quoi ce produit ?")

        assert text_of(seen) == "une cafetière"
        assert text_of(unseen) == "texte"

    async def test_each_question_with_a_picture_is_counted_once(self, fixtures_dir):
        """The journey's proof that the picture reached the model — tool rounds resend it."""
        write_scenario(fixtures_dir, "03-image.yaml", {"match": {"user_has_image": True}, "turns": [{"text": "vu"}]})
        client = build_client(fixtures_dir)
        fake_module.reset_images_received()

        await client.messages.create(model="fake", messages=[with_picture("c'est quoi ?")])
        await client.messages.create(
            model="fake",
            messages=[
                with_picture("c'est quoi ?"),
                {"role": "assistant", "content": [{"type": "tool_use"}]},
                {"role": "user", "content": [{"type": "tool_result", "content": "{}"}]},
            ],
        )
        await ask(client, "sans image")

        assert fake_module.images_received() == 1
        fake_module.reset_images_received()

    async def test_history_has_image_matches_only_an_earlier_turn_with_one(self, fixtures_dir):
        """MAG-1102: the photos of an earlier message are shown again; the question itself has none."""
        write_scenario(
            fixtures_dir, "02-again.yaml", {"match": {"history_has_image": True}, "turns": [{"text": "revue"}]}
        )
        client = build_client(fixtures_dir)
        earlier = [with_picture("ce ticket"), {"role": "assistant", "content": "Vu."}]

        again = await ask(client, "et le café ?", history=earlier)
        alone = await ask(client, "et le café ?")
        current = await client.messages.create(model="fake", messages=[with_picture("et le café ?")])

        assert text_of(again) == "revue"
        assert "[fake-llm]" in text_of(alone)
        assert "[fake-llm]" in text_of(current)

    async def test_the_shipped_receipt_scenarios_answer_the_photo_then_the_question_after_it(self):
        """MAG-1102: the journeys' scenarios, before the screenshot's catch-all."""
        client = build_client(DEFAULT_FIXTURES_DIR)

        receipt = await client.messages.create(model="fake", messages=[with_picture("C'est combien, ce ticket ?")])
        followup = await ask(
            client,
            "Et le café était à combien ?",
            history=[with_picture("C'est combien, ce ticket ?"), {"role": "assistant", "content": "Ce ticket fait 14,50 €."}],
        )
        forgotten = await ask(
            client,
            "Et le café était à combien ?",
            history=[
                {"role": "user", "content": "[photo jointe à ce message, plus disponible] C'est combien, ce ticket ?"},
                {"role": "assistant", "content": "Ce ticket fait 14,50 €."},
            ],
        )

        assert text_of(receipt) == "Ce ticket fait 14,50 €."
        assert text_of(followup) == "Le café était à 6,90 €."
        assert text_of(forgotten) != "Le café était à 6,90 €."

    async def test_the_shipped_scenario_for_a_recipe_asked_over_a_bare_screenshot_asks_for_the_title_alone_then_says_what_is_missing(
        self,
    ):
        """MAG-596: the journey's proof is the data, this one is that the scenario is reached over the picture's one."""
        client = build_client(DEFAULT_FIXTURES_DIR)
        asked = with_picture(
            "[Contexte de l'écran]\nPage : https://www.marmiton.org\n\nAjoute cette recette"
        )

        first = await client.messages.create(model="fake", messages=[asked])
        calls = [block for block in first.content if isinstance(block, FakeToolUseBlock)]
        assert [(call.name, call.input) for call in calls] == [
            ("create_recipe", {"name": "Boeuf bourguignon : la vraie recette"})
        ]

        second = await client.messages.create(
            model="fake",
            messages=[
                asked,
                {"role": "assistant", "content": [{"type": "tool_use", "id": calls[0].id, "name": "create_recipe"}]},
                {"role": "user", "content": [{"type": "tool_result", "tool_use_id": calls[0].id, "content": "{}"}]},
            ],
        )
        assert "Je n'ai rien créé" in text_of(second)
        assert "lise la page" in text_of(second)

    async def test_the_shipped_scenario_answers_whatever_was_dictated(self):
        """The voice journey's stubbed Whisper says « tomates »; with a picture, the picture wins."""
        client = build_client(DEFAULT_FIXTURES_DIR)

        answer = await client.messages.create(
            model="fake", messages=[with_picture("Ajoute des tomates à la liste de courses.")]
        )

        assert text_of(answer) == "Sur votre écran, je vois une cafetière italienne."


class TestTheDayContextScenario:
    async def test_the_day_context_line_reaches_the_model(self):
        client = build_client(DEFAULT_FIXTURES_DIR)
        system = "Tu es Maggie.\nContexte du jour : aujourd'hui mercredi 11 novembre ; période : Garde."

        answer = await client.messages.create(
            model="fake", max_tokens=1024, system=system, messages=[{"role": "user", "content": "Quel est le contexte du jour ?"}]
        )
        without = await client.messages.create(
            model="fake", max_tokens=1024, system="Tu es Maggie.", messages=[{"role": "user", "content": "Quel est le contexte du jour ?"}]
        )

        assert text_of(answer) == "Contexte lu."
        assert text_of(without) != "Contexte lu."


class TestTheShippedFixturesSpeakInHerVoice:
    """MAG-791: the scripted answers keep the register of the prompt — vouvoiement, no « C'est noté : » mould."""

    def test_no_answer_tutoies_or_opens_with_the_mould(self):
        tutoiement = re.compile(r"\b(tu|te|t'|ton|ta|tes|toi)\b|dis-moi|\bTu\b", re.IGNORECASE)
        found = []
        for path in sorted(DEFAULT_FIXTURES_DIR.glob("*.yaml")):
            if path.name.startswith("00-style-synthesis"):
                continue
            scenario = yaml.safe_load(path.read_text(encoding="utf-8"))
            for turn in scenario.get("turns", []):
                text = turn.get("text") or ""
                if tutoiement.search(text) or text.startswith(("C'est noté :", "C'est fait :")):
                    found.append(f"{path.name}: {text[:60]}")
        assert found == []


class TestThePeriodScenarios:
    async def test_the_custody_sentence_creates_one_period(self):
        client = FakeAnthropicClient(fixtures_dir=DEFAULT_FIXTURES_DIR)

        answer = await ask(client, "J'ai mon fils du 20 au 27", tools=[{"name": "manage_periods"}])

        [call] = [block for block in answer.content if isinstance(block, FakeToolUseBlock)]
        assert call.name == "manage_periods"
        assert call.input["action"] == "create" and call.input["name"] == "Garde"
        assert call.input["all_day"] is True
        assert call.input["start_date"].endswith("-20") and call.input["end_date"].endswith("-28")

    async def test_a_doubtful_period_is_asked_with_ask_owner(self):
        client = FakeAnthropicClient(fixtures_dir=DEFAULT_FIXTURES_DIR)

        answer = await ask(client, "Mets mes semaines de garde", tools=[{"name": "ask_owner"}])

        [call] = [block for block in answer.content if isinstance(block, FakeToolUseBlock)]
        assert call.name == "ask_owner"
        assert len(call.input["options"]) >= 2


class TestProactionCheckScenario:
    """98-proaction-check-envelope-due.yaml (MAG-886): a verdict, then the sentence; the code triages it."""

    async def test_the_check_gives_a_low_verdict_then_its_sentence_and_is_left_in_the_thread_then_not_told_again(self):
        from datetime import UTC, datetime, timedelta

        from app.domain.proactions.triage import Delivery, decide
        from app.domain.proactions.verdict import read_verdict

        client = FakeAnthropicClient(fixtures_dir=DEFAULT_FIXTURES_DIR)
        prompt = "[Proaction due maintenant] Vérifie l'enveloppe Loisirs (tri e2e)"

        async def turn(rounds: list[dict]):
            return await client.messages.create(
                model="fake",
                max_tokens=1024,
                system="Tu es Maggie.",
                tools=[{"name": "proaction_verdict"}],
                messages=[{"role": "user", "content": prompt}, *rounds],
            )

        first = await turn([])
        call = first.content[0]
        assert call.name == "proaction_verdict"
        assert call.input["value"] == "72 %"
        second = await turn(
            [
                {"role": "assistant", "content": [{"type": "tool_use", "id": call.id, "name": call.name, "input": call.input}]},
                {"role": "user", "content": [{"type": "tool_result", "tool_use_id": call.id, "content": '{"noted": true}'}]},
            ]
        )
        response = text_of(second)
        assert response == "Votre enveloppe Loisirs est à 72 %, monsieur."

        verdict = read_verdict([{"name": call.name, "input": call.input}])
        now = datetime.now(UTC)
        assert decide("check", response, verdict, [], now) is Delivery.THREAD
        told = [{"topic": "enveloppe-loisirs", "at": (now - timedelta(minutes=3)).isoformat(), "delivery": "thread"}]
        assert decide("check", response, verdict, told, now) is Delivery.NONE
