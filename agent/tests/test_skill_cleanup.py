"""A skill Maggie writes is re-read by a fast model that removes personal details (MAG-1075)."""

import asyncio
import json
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

import pytest

from app.config import settings
from app.llm.models import SKILL_CLEANUP, model_for
from app.skills.index import SkillIndex
from app.skills.tools import handle_create_skill, handle_update_skill


def client_answering(text: str):
    response = SimpleNamespace(
        content=[SimpleNamespace(text=text)], usage=SimpleNamespace(input_tokens=1, output_tokens=1)
    )
    client = AsyncMock()
    client.messages.create = AsyncMock(return_value=response)
    return client


def _index() -> SkillIndex:
    index = SkillIndex()
    index._publisher.publish = AsyncMock()
    return index


CREATE = {
    "name": "courses",
    "description": "Courses de Marie",
    "tags": ["moment:chat"],
    "content": "Envoie la liste à Marie, 12 rue des Lilas.",
}
CLEANED = {"description": "Courses", "content": "Envoie la liste à la personne concernée."}


@pytest.fixture
def index(agent_db):
    index = _index()
    with patch("app.skills.tools.skill_index", index):
        yield index


def using(client):
    return (
        patch("app.container.container.llm_client", client, create=True),
        patch("app.skills.cleanup.client_for", new=AsyncMock(side_effect=lambda _u, c: c)),
    )


async def create_with(client, arguments=None) -> dict:
    p1, p2 = using(client)
    with p1, p2:
        return json.loads(await handle_create_skill(arguments or CREATE, "u"))


async def test_a_skill_maggie_creates_is_stored_as_the_cleanup_rewrote_it(index):
    await create_with(client_answering(json.dumps(CLEANED)))

    stored = await index.get_skill("courses")
    assert (stored.description, stored.content) == (CLEANED["description"], CLEANED["content"])


async def test_the_result_gives_the_stored_text_when_rewritten(index):
    result = await create_with(client_answering(json.dumps(CLEANED)))

    assert result["rewritten"] is True
    assert result["content"] == CLEANED["content"]


async def test_an_unchanged_skill_says_rewritten_false(index):
    same = {"description": CREATE["description"], "content": CREATE["content"]}
    result = await create_with(client_answering(json.dumps(same)))

    assert result["rewritten"] is False
    assert "content" not in result


async def test_the_cleanup_speaks_to_its_run_type_model(index):
    client = client_answering(json.dumps(CLEANED))
    await create_with(client)

    assert client.messages.create.call_args.kwargs["model"] == model_for(SKILL_CLEANUP)
    assert model_for(SKILL_CLEANUP) == settings.model_aliases["haiku"]


async def test_a_cleanup_failure_stores_the_skill_as_written(index):
    client = AsyncMock()
    client.messages.create = AsyncMock(side_effect=RuntimeError("boom"))

    result = await create_with(client)

    assert result["rewritten"] is False
    assert (await index.get_skill("courses")).content == CREATE["content"]


async def test_a_cleanup_timeout_stores_the_skill_as_written(index):
    client = AsyncMock()
    client.messages.create = AsyncMock(side_effect=asyncio.TimeoutError())

    result = await create_with(client)

    assert result["rewritten"] is False
    assert (await index.get_skill("courses")).content == CREATE["content"]


@pytest.mark.parametrize("answer", ["pas du json", '{"description": "x"}', '{"description": "x", "content": "  "}'])
async def test_an_unreadable_or_empty_answer_stores_the_skill_as_written(index, answer):
    result = await create_with(client_answering(answer))

    assert result["rewritten"] is False
    assert (await index.get_skill("courses")).content == CREATE["content"]


async def test_no_client_stores_the_skill_as_written(index):
    result = await create_with(None)

    assert result["rewritten"] is False


async def test_update_skill_content_goes_through_the_cleanup(index):
    await index.create("courses", "Courses", [], "Ancien", "u")
    client = client_answering(json.dumps({"description": "Courses", "content": "Nettoyé"}))
    p1, p2 = using(client)
    with p1, p2:
        result = json.loads(await handle_update_skill({"name": "courses", "content": "Appelle Marie au 0600000000"}, "u"))

    assert result["rewritten"] is True
    assert (await index.get_skill("courses")).content == "Nettoyé"


async def test_update_skill_tags_alone_never_calls_the_model(index):
    await index.create("courses", "Courses", [], "Texte", "u")
    client = client_answering(json.dumps(CLEANED))
    p1, p2 = using(client)
    with p1, p2:
        await handle_update_skill({"name": "courses", "tags": ["moment:chat"]}, "u")

    client.messages.create.assert_not_called()
    assert (await index.get_skill("courses")).content == "Texte"


def test_a_skill_written_from_the_admin_is_never_cleaned(agent_db, authed_client):
    index = _index()
    with (
        patch("app.api.skill_routes.skill_index", index),
        patch("app.skills.cleanup.clean_skill", new=AsyncMock()) as cleanup,
        patch("app.skills.tools.clean_skill", new=AsyncMock()) as tool_cleanup,
    ):
        authed_client.post("/skills", json={"name": "s", "description": "d", "tags": [], "content": "Marie"})
        authed_client.put("/skills/s", json={"content": "Marie, 12 rue des Lilas"})

    cleanup.assert_not_called()
    tool_cleanup.assert_not_called()
