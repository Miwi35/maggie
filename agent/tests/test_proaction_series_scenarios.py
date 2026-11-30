"""A run of Maggie that comes back with no condition is one series, never a directive (MAG-1076)."""

import json
from unittest.mock import patch

import pytest

from app.providers.fake_llm import DEFAULT_FIXTURES_DIR, FakeAnthropicClient, expand_days
from app.llm.runner import run_tool_loop
from app.llm.tools import ToolRouter
from app.native_tools import build_native_registry

USER = "user-1"
OFFERED = [
    {"name": name, "input_schema": {}} for name in ("schedule_proaction", "list_proactions", "add_instruction")
]



class FakeApi:
    def __init__(self):
        self.calls: list[tuple[str, dict]] = []

    async def ensure_connected(self) -> None:
        return None

    async def list_tools(self) -> list[dict]:
        return []

    async def call_tool(self, name: str, arguments: dict, user_id: str | None = None) -> str:
        self.calls.append((name, dict(arguments)))
        return json.dumps({"success": True, "proaction": {"id": "pro-1", "status": "pending"}})


@pytest.fixture()
def api():
    fake = FakeApi()
    with patch("app.llm.tools.mcp_client", fake):
        yield fake


async def ask(messages: list[dict]) -> dict:
    with patch("app.runtime.loop.record_llm_usage"):
        return await run_tool_loop(
            "Tu es Maggie.",
            messages,
            OFFERED,
            client=FakeAnthropicClient(fixtures_dir=DEFAULT_FIXTURES_DIR),
            tool_router=ToolRouter(natives=build_native_registry()),
            user_id=USER,
            model="fake",
            source="chat",
        )


async def test_a_weekly_run_with_no_condition_is_one_series_and_no_directive(api):
    result = await ask([{"role": "user", "content": "Tous les vendredis à 18 h, faites-moi le point budget"}])

    assert [call["name"] for call in result["tool_calls"]] == ["schedule_proaction"]
    assert api.calls == [
        (
            "schedule_proaction",
            {
                "prompt": "Faites le point budget de la semaine avec monsieur.",
                "scheduled_at": expand_days("${next_friday}") + "T18:00:00",
                "summary": "Point budget",
                "rrule": "FREQ=WEEKLY;BYDAY=FR",
            },
        )
    ]
    assert "Chaque vendredi à 18 h" in result["response"]
