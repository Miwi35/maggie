"""What a turn cost, by model (MAG-1084): every model call made during the turn counts in it, and none outside."""

import asyncio
from datetime import UTC, datetime, timedelta
from unittest.mock import AsyncMock, patch

import pytest

from app.db.journal_repository import journal_repo
from app.llm.models import CHAT, model_for
from app.metrics import LLM_COST_USD, cost_usd, current_turn_usage, record_llm_usage, turn_usage
from tests.test_turn_trace import _turn, _two_calls_gateway

SONNET = "claude-sonnet-4-5-20250929"
HAIKU = "claude-haiku-4-5-20251001"


def _call(model: str, input_tokens: int = 1000, output_tokens: int = 100, **cache) -> None:
    record_llm_usage(model, "test", input_tokens, output_tokens, 0.1, **cache)


class TestTheUsageOfATurn:
    def test_usage_recorded_during_a_turn_is_kept_by_model(self):
        with turn_usage() as usage:
            _call(SONNET)
            _call(SONNET, cache_read_input_tokens=2000, cache_creation_input_tokens=500)
            _call(HAIKU, 300, 30)

        assert usage[SONNET] == {
            "input": 2000,
            "output": 200,
            "cacheRead": 2000,
            "cacheWrite": 500,
            "costUsd": pytest.approx(
                cost_usd(SONNET, 1000, 100) + cost_usd(SONNET, 1000, 100, cache_read_input_tokens=2000,
                                                       cache_creation_input_tokens=500)
            ),
        }
        assert usage[HAIKU] == {"input": 300, "output": 30, "cacheRead": 0, "cacheWrite": 0,
                                "costUsd": pytest.approx(cost_usd(HAIKU, 300, 30))}

    def test_usage_outside_a_turn_is_kept_nowhere(self):
        with turn_usage() as usage:
            _call(SONNET)
        _call(HAIKU)

        assert current_turn_usage() is None
        assert list(usage) == [SONNET]

    async def test_a_task_started_in_the_turn_counts_in_it(self):
        async def checker():
            _call(HAIKU)

        with turn_usage() as usage:
            await asyncio.create_task(checker())

        assert list(usage) == [HAIKU]

    def test_a_turn_resumed_carries_on_from_what_it_had_counted(self):
        with turn_usage() as first:
            _call(HAIKU)
        with turn_usage(first) as second:
            _call(HAIKU)

        assert second[HAIKU]["input"] == 2000
        assert first[HAIKU]["input"] == 1000, "the earlier count is left as it was"

    def test_cost_usd_matches_the_metric(self):
        metric = LLM_COST_USD.labels(model=SONNET, call_type="test")
        before = metric._value.get()

        _call(SONNET, 1234, 567, cache_read_input_tokens=890, cache_creation_input_tokens=120)

        assert metric._value.get() - before == pytest.approx(
            cost_usd(SONNET, 1234, 567, cache_read_input_tokens=890, cache_creation_input_tokens=120)
        )


class TestAChatTurnKeepsItsCost:
    async def test_a_checker_call_inside_a_chat_turn_counts_in_its_cost(self, journal_db):
        gw = _two_calls_gateway()
        answer = gw.tool_router.call_tool.return_value

        async def call_tool(*_args, **_kwargs):
            # The checker and the recall plan speak to their own models while the turn runs.
            _call(HAIKU, 400, 40)
            return answer

        gw.tool_router.call_tool = AsyncMock(side_effect=call_tool)
        with patch("app.runtime.loop.record_llm_usage", record_llm_usage):
            await _turn(gw)

        [run] = await journal_repo.find_by_user("user-1", datetime.now(UTC) - timedelta(days=1), kinds=("chat",))
        usage = run.usage_by_model
        assert usage[HAIKU]["input"] == 800, "two calls of the checker"
        assert usage[model_for(CHAT)]["input"] == 30, "the three steps of the turn's own model"
        assert current_turn_usage() is None


class TestAProactionOrAPlanningKeepsItsCost:
    async def test_the_proaction_gateway_hands_over_the_usage_of_every_model(self):
        from tests.test_proaction_origin import Run

        async def loop(*_a, **_k):
            _call(SONNET, 500, 50)
            _call(HAIKU, 200, 20)  # the checker, inside the run
            return {"response": "ok", "tool_calls": []}

        gateway = Run().gateway()
        with (
            patch("app.llm.gateway.run_tool_loop", new=loop),
            patch("app.llm.contexts.context_repo") as contexts,
            patch("app.llm.contexts.context_service", contexts),
            patch("app.prompt_sources.behavior_directives_section", AsyncMock(return_value="")),
        ):
            contexts.find_active = AsyncMock(return_value=[])
            result = await gateway.proaction("Fais le digest.", "user-1", silent=True)

        assert {model: kept["input"] for model, kept in result["usage_by_model"].items()} == {SONNET: 500, HAIKU: 200}
        assert current_turn_usage() is None

    async def test_a_planning_and_a_proaction_keep_it_in_the_journal(self, journal_db):
        from tests.test_journal import PLANNING_RESULT, _execute, _gateway

        from app.background import scheduler

        usage = {HAIKU: {"input": 200, "output": 20, "cacheRead": 0, "cacheWrite": 0, "costUsd": 0.0003}}
        await scheduler.generate_proactions(_gateway(PLANNING_RESULT | {"usage_by_model": usage}), "user-1")
        await _execute({"response": "Voici ton digest.", "tool_calls": [], "usage_by_model": usage})

        runs = await journal_repo.find_by_user("user-1", datetime.now(UTC) - timedelta(days=1))
        assert sorted(run.kind for run in runs) == ["planning", "proaction"]
        assert all(run.usage_by_model == usage for run in runs)
