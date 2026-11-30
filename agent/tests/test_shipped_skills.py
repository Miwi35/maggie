"""The shipped skills are read as they are from the deployed files; the owner's preferences go below (MAG-1082)."""

import json
from pathlib import Path
from unittest.mock import AsyncMock, patch

import pytest

from app.db.instruction_model import InstructionKind
from app.db.rule_version_model import AUTHOR_MAGGIE
from app.db.skill_repository import skill_repo
from app.domain.instructions.service import instruction_service
from app.memory import paths
from app.memory.service import PassReport
from app.skills import tools
from app.skills.document import render_markdown
from app.skills.index import SkillIndex, shipped_preferences
from app.skills.shipped import PREFERENCES_HEADER, SHIPPED_SKILL_DETAIL, fingerprint
from app.skills.store import skill_files

DIGEST = ("digest", "Le digest du matin", ["moment:chat"], "Météo, puis l'agenda.")


def _ship(directory: Path, name: str, description: str, tags: list[str], body: str) -> None:
    directory.mkdir(exist_ok=True)
    (directory / f"{name}.md").write_text(render_markdown(name, description, tags, body), encoding="utf-8")


@pytest.fixture()
def shipped(tmp_path) -> Path:
    directory = tmp_path / "shipped"
    _ship(directory, *DIGEST)
    return directory


async def _index(shipped: Path) -> SkillIndex:
    index = SkillIndex(shipped_dir=shipped)
    index._publisher.publish = AsyncMock()
    await index.rebuild()
    return index


async def _prefer(user_id: str, text: str, skill: str = "digest"):
    return await instruction_service.store(
        user_id, text, kind=InstructionKind.SKILL, skill=skill, author=AUTHOR_MAGGIE
    )


def _folder():
    return skill_files.folder(paths.SKILLS_SCOPE)


async def test_a_shipped_skill_is_read_from_the_deployed_file(agent_db, shipped):
    index = await _index(shipped)

    loaded = await index.get("digest", "user-1") or ""

    assert "Météo, puis l'agenda." in loaded
    assert PREFERENCES_HEADER not in loaded
    entry = next(e for e in index.list_all() if e.name == "digest")
    assert (entry.shipped, entry.version) == (True, fingerprint(DIGEST[3]))


async def test_a_new_deployed_text_changes_the_next_load_even_with_preferences(agent_db, shipped):
    index = await _index(shipped)
    await _prefer("user-1", "Pas de météo le week-end.")

    _ship(shipped, "digest", DIGEST[1], DIGEST[2], "L'agenda d'abord, la météo ensuite.")
    await index.rebuild()

    loaded = await index.get("digest", "user-1") or ""
    assert "L'agenda d'abord, la météo ensuite." in loaded
    assert "Météo, puis l'agenda." not in loaded
    assert "- Pas de météo le week-end." in loaded


async def test_preferences_are_added_below_the_text_oldest_first(agent_db, shipped):
    index = await _index(shipped)
    await _prefer("user-1", "Pas de météo le week-end.")
    await _prefer("user-1", "Les repas avant les tâches.")
    await _prefer("user-2", "Celle d'un autre.")

    loaded = await index.get("digest", "user-1") or ""

    text = loaded.index("Météo, puis l'agenda.")
    header = loaded.index(PREFERENCES_HEADER)
    first = loaded.index("- Pas de météo le week-end.")
    second = loaded.index("- Les repas avant les tâches.")
    assert text < header < first < second
    assert "Celle d'un autre." not in loaded
    assert await skill_repo.get("digest") is None
    assert _folder().files() == []


async def test_a_moment_skill_carries_its_preferences(agent_db, shipped):
    from app.prompt_sources import MaggiePromptSources

    index = await _index(shipped)
    await _prefer("user-1", "Pas de météo le week-end.")

    with patch("app.prompt_sources.skill_index", index):
        block = await MaggiePromptSources().moment_skills("chat", "user-1")

    assert block.index("Météo, puis l'agenda.") < block.index("- Pas de météo le week-end.")
    assert index.skills_for_moment("chat").count(PREFERENCES_HEADER) == 0
    assert await shipped_preferences("user-2") == {}


async def test_no_copy_of_a_shipped_skill_is_in_the_table_or_the_bucket(agent_db, shipped):
    index = await _index(shipped)
    await index.store.save("digest", "ancienne copie", [], DIGEST[3])
    await skill_repo.upsert("digest", "ancienne copie", [], DIGEST[3], motivated_by=[])

    await index.migrate_shipped_copies()
    await index.rebuild()

    assert await skill_repo.get("digest") is None
    assert index.store.load("digest") is None
    assert [e.name for e in index.list_all()] == ["digest"]


@pytest.mark.parametrize(
    ("handler", "arguments"),
    [
        (tools.handle_create_skill, {"name": "digest", "description": "d", "tags": [], "content": "Autre."}),
        (tools.handle_update_skill, {"name": "digest", "content": "Autre."}),
        (tools.handle_patch_skill, {"name": "digest", "old_text": "Météo", "new_text": "Pluie"}),
        (tools.handle_delete_skill, {"name": "digest"}),
    ],
)
async def test_maggie_cannot_write_a_shipped_skill(agent_db, shipped, handler, arguments):
    index = await _index(shipped)

    with patch("app.skills.tools.skill_index", index):
        result = json.loads(await handler(arguments, "user-1"))

    assert result == {"error": "shipped", "skill": "digest", "detail": SHIPPED_SKILL_DETAIL}
    assert await skill_repo.get("digest") is None
    assert _folder().files() == []
    assert "Météo, puis l'agenda." in (await index.get("digest") or "")


async def test_the_admin_cannot_write_a_shipped_skill(agent_db, shipped, authed_client):
    index = await _index(shipped)

    with patch("app.api.skill_routes.skill_index", index):
        created = authed_client.post("/skills", json={"name": "digest", "description": "d", "tags": [], "content": "x"})
        updated = authed_client.put("/skills/digest", json={"content": "Autre."})
        deleted = authed_client.delete("/skills/digest")
        listed = authed_client.get("/skills")

    assert [r.status_code for r in (created, updated, deleted)] == [409, 409, 409]
    assert {r.json()["detail"] for r in (created, updated, deleted)} == {SHIPPED_SKILL_DETAIL}
    assert listed.json() == [{"name": "digest", "description": DIGEST[1], "tags": DIGEST[2], "shipped": True}]
    assert await skill_repo.get("digest") is None
    assert _folder().files() == []


async def test_a_bucket_file_named_like_a_shipped_skill_is_ignored(agent_db, shipped):
    _folder().write("digest.md", render_markdown("digest", "copie", [], "Ma copie."))
    _folder().write("rappel.md", render_markdown("rappel", "Un rappel", [], "Un SMS."))

    with patch.object(skill_files, "shipped_dir", shipped):
        await skill_files._reconcile_index(paths.SKILLS_SCOPE, PassReport())

    assert await skill_repo.get("digest") is None
    assert (await skill_repo.get("rappel")).content == "Un SMS."


async def test_the_trace_keeps_the_fingerprint_of_a_shipped_skill(agent_db, shipped):
    from app.domain.rules.versions import active_versions
    from app.skills.index import skill_index

    index = await _index(shipped)

    with patch.object(skill_index, "entries", index.entries):
        versions = await active_versions("user-1")

    assert versions["skills"] == {"digest": fingerprint(DIGEST[3])}
