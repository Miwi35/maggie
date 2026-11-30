"""Every personal rule keeps its versions (MAG-1080): who wrote each one, what it said, and the turn behind it."""

import json
from unittest.mock import AsyncMock, patch

from app.db.instruction_model import InstructionKind
from app.db.rule_version_model import RULE_INSTRUCTION, RULE_SKILL
from app.db.rule_version_repository import rule_version_repo
from app.db.skill_repository import skill_repo
from app.domain.instructions.service import instruction_service
from app.instruction_tools import handle_add_instruction
from app.memory import paths
from app.memory.service import PassReport
from app.runtime.trace import TracingToolRouter
from app.skills.document import render_markdown
from app.skills.index import SkillIndex
from app.skills.store import skill_files

SCOPE = paths.SKILLS_SCOPE
RAPPEL = ("rappel-livraison", "Quand un rappel arrive", ["rappel"], "Une notification push.")


def _index() -> SkillIndex:
    index = SkillIndex()
    index._publisher.publish = AsyncMock()
    return index


async def _versions(name: str) -> list:
    return await rule_version_repo.list_versions(RULE_SKILL, name)


class _WritingRouter:
    """A router whose one tool writes a skill, as Maggie's `create_skill` does."""

    def __init__(self, index: SkillIndex):
        self.index = index

    async def call_tool(self, name: str, arguments: dict, **kwargs) -> str:
        await self.index.create(*RAPPEL, user_id="u")
        return "{}"


class TestSkillVersions:
    async def test_a_skill_maggie_creates_is_version_1_by_maggie(self, agent_db):
        entry = await _index().create(*RAPPEL, user_id="u")

        versions = await _versions(RAPPEL[0])
        assert entry.version == 1
        assert [(v.version, v.author, v.user_id) for v in versions] == [(1, "maggie", None)]
        assert versions[0].snapshot == {"description": RAPPEL[1], "tags": RAPPEL[2], "content": RAPPEL[3]}

    async def test_each_change_of_a_skill_adds_a_version_with_its_snapshot(self, agent_db):
        index = _index()
        await index.create(*RAPPEL, user_id="u")

        await index.update(RAPPEL[0], content="Un SMS.", user_id="u")
        await index.update(RAPPEL[0], description="Quand un colis arrive", user_id="u")
        entry = await index.update(RAPPEL[0], tags=["colis"], user_id="u")

        versions = await _versions(RAPPEL[0])
        assert entry is not None and entry.version == 4
        assert (await skill_repo.get(RAPPEL[0])).version == 4
        assert [v.version for v in versions] == [4, 3, 2, 1]
        assert versions[0].snapshot == {"description": "Quand un colis arrive", "tags": ["colis"], "content": "Un SMS."}
        assert versions[2].snapshot["content"] == "Un SMS."
        assert {v.author for v in versions} == {"maggie"}

    async def test_a_write_that_changes_nothing_adds_no_version(self, agent_db):
        index = _index()
        await index.create(*RAPPEL, user_id="u")

        entry = await index.update(RAPPEL[0], content=RAPPEL[3], user_id="u")

        assert entry is not None and entry.version == 1
        assert [v.version for v in await _versions(RAPPEL[0])] == [1]

    async def test_a_skill_written_from_the_admin_is_by_the_owner(self, agent_db):
        index = _index()
        await index.create(*RAPPEL, user_id="u", by_owner=True)
        await index.update(RAPPEL[0], content="Version du propriétaire.", user_id="u", by_owner=True)

        assert [(v.version, v.author) for v in await _versions(RAPPEL[0])] == [(2, "owner"), (1, "owner")]

    async def test_a_skill_file_corrected_in_the_bucket_adds_an_owner_version(self, agent_db):
        await _index().create(*RAPPEL, user_id="u")
        corrected = render_markdown(RAPPEL[0], RAPPEL[1], RAPPEL[2], "Un SMS, jamais de push.")
        skill_files.folder(SCOPE).write("rappel-livraison.md", corrected)

        await skill_files._reconcile_index(SCOPE, PassReport())

        versions = await _versions(RAPPEL[0])
        assert [(v.version, v.author) for v in versions] == [(2, "owner"), (1, "maggie")]
        assert versions[0].snapshot["content"] == "Un SMS, jamais de push."
        assert (await skill_repo.get(RAPPEL[0])).version == 2

    async def test_a_shipped_skill_is_by_shipped(self, agent_db, tmp_path):
        shipped = tmp_path / "shipped"
        shipped.mkdir()
        (shipped / "digest.md").write_text(render_markdown("digest", "Le digest", [], "Le matin."), encoding="utf-8")

        await _index().seed_builtin(shipped)

        assert [(v.version, v.author) for v in await _versions("digest")] == [(1, "shipped")]

    async def test_a_rebuilt_skill_table_keeps_its_version_numbers(self, agent_db):
        index = _index()
        await index.create(*RAPPEL, user_id="u")
        await index.update(RAPPEL[0], content="Un SMS.", user_id="u")

        assert await skill_files.rebuild_table() == 1

        assert (await skill_repo.get(RAPPEL[0])).version == 2
        assert [v.version for v in await _versions(RAPPEL[0])] == [2, 1]


class TestInstructionVersions:
    async def test_an_instruction_added_by_maggie_is_version_1_by_maggie(self, agent_db):
        result = json.loads(await handle_add_instruction({"content": "Tutoie-moi", "kind": "behavior"}, "user-1"))

        versions = await rule_version_repo.list_versions(RULE_INSTRUCTION, result["id"])
        assert result["version"] == 1
        assert [(v.version, v.author, v.user_id) for v in versions] == [(1, "maggie", "user-1")]
        assert versions[0].snapshot == {"content": "Tutoie-moi", "kind": "behavior"}

    async def test_an_instruction_added_from_the_admin_is_by_the_owner(self, agent_db):
        instruction = await instruction_service.store("user-1", "Pas après 21h")
        await instruction_service.update("user-1", instruction.id, "Pas après 22h")

        versions = await rule_version_repo.list_versions(RULE_INSTRUCTION, instruction.id)
        assert [(v.version, v.author) for v in versions] == [(2, "owner"), (1, "owner")]
        assert versions[0].snapshot == {"content": "Pas après 22h", "kind": InstructionKind.PLANNING.value}


class TestMotive:
    async def test_a_write_during_a_turn_is_motivated_by_that_turn(self, agent_db):
        tracer = TracingToolRouter(_WritingRouter(_index()))

        await tracer.call_tool("create_skill", {})

        motive = (await _versions(RAPPEL[0]))[0].motivated_by
        assert [m["turnId"] for m in motive] == [tracer.turn_id]
        assert motive[0]["at"]

    async def test_a_write_outside_a_turn_has_no_motivation(self, agent_db):
        await _index().create(*RAPPEL, user_id="u")
        instruction = await instruction_service.store("user-1", "Pas après 21h")

        assert (await _versions(RAPPEL[0]))[0].motivated_by == []
        assert (await rule_version_repo.list_versions(RULE_INSTRUCTION, instruction.id))[0].motivated_by == []

    async def test_an_explicit_motive_and_note_are_kept(self, agent_db):
        index = _index()
        await index.create(*RAPPEL, user_id="u")

        await index.update(
            RAPPEL[0], content="Un SMS.", user_id="u", motivated_by=[{"turnId": "t1", "at": "x"}], note="revue"
        )

        latest = (await _versions(RAPPEL[0]))[0]
        assert (latest.motivated_by, latest.note) == ([{"turnId": "t1", "at": "x"}], "revue")

    async def test_a_patch_can_name_its_author(self, agent_db):
        index = _index()
        await index.create(*RAPPEL, user_id="u")

        await index.patch(RAPPEL[0], "push", "SMS", user_id="u", author="review", note="revue du soir")

        latest = (await _versions(RAPPEL[0]))[0]
        assert (latest.version, latest.author, latest.note) == (2, "review", "revue du soir")
        assert latest.snapshot["content"] == "Une notification SMS."

    async def test_a_sync_pass_started_during_a_turn_is_not_motivated_by_it(self, agent_db):
        await _index().create(*RAPPEL, user_id="u")
        corrected = render_markdown(RAPPEL[0], RAPPEL[1], RAPPEL[2], "Un SMS.")
        skill_files.folder(SCOPE).write("rappel-livraison.md", corrected)

        class _Syncing:
            async def call_tool(self, name, arguments, **kwargs):
                await skill_files._reconcile_index(SCOPE, PassReport())
                return "{}"

        await TracingToolRouter(_Syncing()).call_tool("get_skill", {})

        latest = (await _versions(RAPPEL[0]))[0]
        assert (latest.author, latest.motivated_by) == ("owner", [])


class TestRevert:
    async def test_revert_of_a_locked_skill_keeps_it_locked(self, agent_db):
        index = _index()
        await index.create(*RAPPEL, user_id="u", by_owner=True)
        await index.update(RAPPEL[0], content="Un SMS.", user_id="u", by_owner=True)

        entry = await index.revert(RAPPEL[0], 1, user_id="u")

        assert entry.locked and entry.version == 3
        assert skill_files.load(RAPPEL[0])[0].locked
        assert skill_files.load(RAPPEL[0])[1].strip() == RAPPEL[3]
        latest = (await _versions(RAPPEL[0]))[0]
        assert (latest.version, latest.author, latest.revert_of) == (3, "owner", 1)

    async def test_revert_of_an_unlocked_skill_leaves_it_unlocked(self, agent_db):
        index = _index()
        await index.create(*RAPPEL, user_id="u")
        await index.update(RAPPEL[0], content="Un SMS.", user_id="u")

        entry = await index.revert(RAPPEL[0], 1, user_id="u")

        assert not entry.locked
        assert not skill_files.load(RAPPEL[0])[0].locked
        assert (await skill_repo.get(RAPPEL[0])).content == RAPPEL[3]

    async def test_revert_of_an_instruction_restores_its_content(self, agent_db):
        instruction = await instruction_service.store("user-1", "Pas après 21h", kind=InstructionKind.BEHAVIOR)
        await instruction_service.update("user-1", instruction.id, "Pas après 22h")

        assert await instruction_service.revert("user-1", instruction.id, 1) == 3

        versions = await rule_version_repo.list_versions(RULE_INSTRUCTION, instruction.id)
        assert (versions[0].snapshot["content"], versions[0].revert_of) == ("Pas après 21h", 1)


class TestActiveVersions:
    async def test_the_active_versions_name_each_skill_and_instruction_of_the_user(self, agent_db):
        from app.domain.rules.versions import active_versions
        from app.skills.index import skill_index

        index = _index()
        await index.create(*RAPPEL, user_id="u")
        entry = await index.update(RAPPEL[0], content="Un SMS.", user_id="u")
        instruction = await instruction_service.store("user-1", "Pas après 21h")
        await instruction_service.store("user-2", "Autre")

        with patch.object(skill_index, "entries", [entry]):
            versions = await active_versions("user-1")

        assert versions == {"skills": {RAPPEL[0]: 2}, "instructions": {instruction.id: 1}}
