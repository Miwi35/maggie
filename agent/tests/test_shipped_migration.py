"""The copies of the shipped skills left in the table or the folder go at start-up (MAG-1082): an untouched one is
deleted, an edited one becomes the owner's preference for that skill first."""

import hashlib
from unittest.mock import AsyncMock, patch

import pytest

from app.db.instruction_model import InstructionKind
from app.db.instruction_repository import instruction_repo
from app.db.rule_version_model import RULE_INSTRUCTION
from app.db.rule_version_repository import rule_version_repo
from app.db.skill_repository import skill_repo
from app.domain.instructions.service import instruction_service
from app.skills.document import render_markdown
from app.skills.index import SUPERSEDED_BUILTIN_BODIES, SkillIndex

DEPLOYED = "Météo, puis l'agenda."


@pytest.fixture()
def index(tmp_path) -> SkillIndex:
    shipped = tmp_path / "shipped"
    shipped.mkdir()
    (shipped / "digest.md").write_text(render_markdown("digest", "Le digest", [], DEPLOYED), encoding="utf-8")
    index = SkillIndex(shipped_dir=shipped)
    index._publisher.publish = AsyncMock()
    return index


@pytest.fixture(autouse=True)
def technical_accounts():
    with patch(
        "app.domain.user.timezone.is_technical_account", AsyncMock(side_effect=lambda user_id: user_id == "smoke")
    ):
        yield


async def _copy(index: SkillIndex, body: str) -> None:
    await index.store.save("digest", "copie", [], body)
    await skill_repo.upsert("digest", "copie", [], body, motivated_by=[])


async def _no_copy(index: SkillIndex) -> None:
    assert await skill_repo.get("digest") is None
    assert index.store.load("digest") is None


async def _owners() -> None:
    await instruction_service.store("owner", "Pas après 21h")
    await instruction_service.store("smoke", "Pas après 21h")


async def test_an_unedited_copy_is_deleted(agent_db, index):
    await _owners()
    await _copy(index, DEPLOYED)

    assert await index.migrate_shipped_copies() == ["digest"]

    await _no_copy(index)
    assert await instruction_repo.find_for_skill("owner") == []


async def test_a_copy_matching_an_earlier_shipped_text_is_deleted(agent_db, index):
    await _owners()
    await _copy(index, "Ancien digest")
    earlier = hashlib.sha256(b"Ancien digest").hexdigest()

    with patch.dict(SUPERSEDED_BUILTIN_BODIES, {"digest": frozenset({earlier})}):
        assert await index.migrate_shipped_copies() == ["digest"]

    await _no_copy(index)
    assert await instruction_repo.find_for_skill("owner") == []


async def test_an_edited_copy_becomes_one_preference_then_is_deleted(agent_db, index):
    await _owners()
    await _copy(index, "Mon digest à moi.")

    assert await index.migrate_shipped_copies() == ["digest"]

    await _no_copy(index)
    [preference] = await instruction_repo.find_for_skill("owner", "digest")
    assert (preference.content, preference.kind, preference.skill) == ("Mon digest à moi.", InstructionKind.SKILL, "digest")
    [version] = await rule_version_repo.list_versions(RULE_INSTRUCTION, preference.id)
    assert (version.version, version.author) == (1, "owner")
    assert await instruction_repo.find_for_skill("smoke") == []
    await index.rebuild()
    assert "- Mon digest à moi." in (await index.get("digest", "owner") or "")


async def test_an_edited_copy_with_no_owner_yet_is_kept(agent_db, index):
    await _copy(index, "Mon digest à moi.")

    assert await index.migrate_shipped_copies() == []

    assert index.store.load("digest") is not None


async def test_the_migration_twice_changes_nothing(agent_db, index):
    await _owners()
    await _copy(index, "Mon digest à moi.")

    await index.migrate_shipped_copies()
    assert await index.migrate_shipped_copies() == []

    await _no_copy(index)
    assert len(await instruction_repo.find_for_skill("owner")) == 1


async def test_a_preference_already_written_is_not_written_again(agent_db, index):
    """A start-up stopped between the preference and the deletion does not double it at the next one."""
    await _owners()
    await _copy(index, "Mon digest à moi.")
    await instruction_service.store("owner", "Mon digest à moi.", kind=InstructionKind.SKILL, skill="digest")

    await index.migrate_shipped_copies()

    assert len(await instruction_repo.find_for_skill("owner")) == 1

