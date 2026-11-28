from unittest.mock import AsyncMock, MagicMock, patch

from app.config import settings
from app.container import Container
from app.background.proaction_consumer import start_consumer
from tests.prompt_helpers import stub_system_prompt


async def test_the_consumer_sets_the_prefetch_before_consuming():
    calls = MagicMock()
    channel = MagicMock()
    channel.set_qos = AsyncMock(side_effect=lambda **kw: calls.set_qos(**kw))
    queue = MagicMock()
    queue.consume = AsyncMock(side_effect=lambda *a, **kw: calls.consume())
    channel.declare_queue = AsyncMock(return_value=queue)

    with (
        patch("app.background.proaction_consumer.get_channel", return_value=channel),
        patch.object(settings, "proaction_prefetch", 3),
    ):
        await start_consumer()

    assert [c[0] for c in calls.mock_calls] == ["set_qos", "consume"]
    calls.set_qos.assert_called_once_with(prefetch_count=3)


async def test_a_proaction_runs_with_the_configured_iteration_ceiling():
    gateway = Container().llm_gateway
    gateway.client = MagicMock()
    gateway.system_prompt = stub_system_prompt([])
    gateway.tool_router = MagicMock()
    gateway.tool_router.get_tool_definitions = AsyncMock(return_value=[])
    loop = AsyncMock(return_value={"response": "", "tool_calls": []})

    with (
        patch("app.llm.gateway.run_tool_loop", loop),
        patch("app.llm.gateway.resolve_context", AsyncMock(return_value={"action": "none"})),
        patch.object(settings, "proaction_max_iterations", 7),
    ):
        await gateway.proaction("Rappelle-lui", "user-1")

    assert loop.await_args.kwargs["max_iterations"] == 7
