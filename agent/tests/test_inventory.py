"""Maggie reads a generated inventory of what she can do (MAG-1078)."""

import json
from unittest.mock import AsyncMock, patch

import pytest

from app.llm.runner import run_tool_loop
from app.llm.tools import ToolRouter
from app.native_tools import build_native_registry
from app.providers.fake_llm import DEFAULT_FIXTURES_DIR, FakeAnthropicClient
from app.skills.document import SkillEntry
from app.skills.inventory import INVENTORY_SKILL, build_inventory
from app.skills.tools import handle_create_skill, handle_get_skill

USER = "user-1"


class FakeMcp:
    def __init__(self, tools: list[dict]):
        self.tools = tools

    async def ensure_connected(self) -> None:
        return None

    async def list_tools(self) -> list[dict]:
        return self.tools

    async def call_tool(self, name, arguments, user_id=None) -> str:
        return json.dumps({"success": True})


def mcp_tool(name: str, description: str) -> dict:
    return {"name": name, "description": description, "inputSchema": {"type": "object", "properties": {}}}


class FakeIndex:
    def __init__(self, entries: list[SkillEntry]):
        self.entries = entries
        self.refresh = AsyncMock()

    def list_all(self):
        return list(self.entries)

    async def get(self, name, user_id=None):
        return "stored body" if name == "stored" else None


@pytest.fixture()
def setup():
    mcp = FakeMcp([mcp_tool("manage_loans", "Gère les prêts. Détail long."), mcp_tool("get_events", "Lit l'agenda.")])
    index = FakeIndex([SkillEntry("budget", "Suivre le budget", [])])
    router = ToolRouter(natives=build_native_registry())
    container = type("C", (), {"tool_router": router})()
    with (
        patch("app.llm.tools.mcp_client", mcp),
        patch("app.skills.tools.skill_index", index),
        patch("app.container.container", container),
    ):
        yield mcp, index


async def inventory(source: str = "chat") -> str:
    return json.loads(await handle_get_skill({"name": INVENTORY_SKILL}, USER, source))["content"]


async def test_the_inventory_lists_every_offered_tool_under_its_domain_with_its_first_sentence(setup):
    content = await inventory()

    assert "## Finance\n- `manage_loans` : Gère les prêts." in content
    assert "Détail long" not in content
    assert "## Calendrier\n- `get_events` : Lit l'agenda." in content
    assert "`get_skill`" in content


async def test_the_inventory_lists_every_skill_of_the_index(setup):
    content = await inventory()

    assert "## Compétences\n- budget : Suivre le budget" in content


async def test_a_tool_or_skill_added_shows_in_the_next_inventory(setup):
    mcp, index = setup
    assert "manage_workouts" not in await inventory()

    mcp.tools.append(mcp_tool("manage_workouts", "Gère les séances."))
    index.entries.append(SkillEntry("sport", "Coacher", []))
    content = await inventory()

    assert "## Santé\n- `manage_workouts` : Gère les séances." in content
    assert "- sport : Coacher" in content


async def test_the_inventory_follows_the_source_of_the_call(setup):
    seen = []
    from app.container import container

    original = container.tool_router.get_tool_definitions

    async def spy(source=None):
        seen.append(source)
        return await original(source=source)

    container.tool_router.get_tool_definitions = spy
    await inventory("proaction")

    assert seen == ["proaction"]


async def test_a2a_inventory_lists_only_what_that_source_is_offered(setup):
    content = await inventory("a2a")

    assert "`get_skill`" not in content
    assert "`update_task`" not in content


async def test_inventaire_is_a_reserved_skill_name(setup):
    _, index = setup
    index.create = AsyncMock()

    result = json.loads(
        await handle_create_skill({"name": "inventaire", "description": "d", "tags": [], "content": "c"}, USER)
    )

    assert "reserved" in result["error"]
    index.create.assert_not_called()


async def test_get_skill_still_loads_a_stored_skill(setup):
    assert json.loads(await handle_get_skill({"name": "stored"}, USER)) == {"name": "stored", "content": "stored body"}
    assert "not found" in json.loads(await handle_get_skill({"name": "nope"}, USER))["error"]


def test_a_domain_without_tools_is_not_listed():
    content = build_inventory([{"name": "get_events", "description": "x"}], [])

    assert "## Calendrier" in content
    assert "## Finance" not in content


async def test_the_owner_asking_what_maggie_can_do_reads_the_inventory(setup):
    router = ToolRouter(natives=build_native_registry())
    with patch("app.runtime.loop.record_llm_usage"):
        result = await run_tool_loop(
            "Tu es Maggie.",
            [{"role": "user", "content": "Qu'est-ce que tu sais faire ?"}],
            [{"name": "get_skill", "input_schema": {}}],
            client=FakeAnthropicClient(fixtures_dir=DEFAULT_FIXTURES_DIR),
            tool_router=router,
            user_id=USER,
            model="fake",
            source="chat",
        )

    assert [(c["name"], c["input"]) for c in result["tool_calls"]] == [("get_skill", {"name": "inventaire"})]
    assert "agenda" in result["response"]
