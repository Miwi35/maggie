import asyncio
import hashlib
import json
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from tests.prompt_helpers import system_prompt_with
from app.db.skill_model import Skill
from app.llm.gateway import LLMGateway
from app.skills.index import RETIRED_BUILTIN_BODIES, SUPERSEDED_BUILTIN_BODIES, SkillEntry, SkillIndex
from app.memory.agent_memory import MemoryBlocks


def _index() -> SkillIndex:
    index = SkillIndex()
    index._publisher.publish = AsyncMock()
    return index


class TestSkillPersistence:
    async def test_skill_survives_a_restart(self, agent_db):
        """MAG-187: a skill created before a deploy is in the rebuilt index and loadable afterwards."""
        before = _index()
        await before.create("concert-link", "Lier un concert", ["concert"], "Cherche le lien", user_id="u")

        after_restart = _index()
        assert after_restart.entries == []
        await after_restart.rebuild()

        assert [e.name for e in after_restart.entries] == ["concert-link"]
        assert "- concert-link: Lier un concert" in after_restart.get_skills_index()
        assert "Cherche le lien" in (await after_restart.get("concert-link") or "")

    async def test_index_rebuilt_empty_after_restart_fails_the_build(self, agent_db):
        """The guard of MAG-187: stored skills must never come back as an empty index."""
        await _index().create("a-skill", "d", [], "body", user_id="u")

        restarted = _index()
        await restarted.rebuild()

        assert restarted.entries, "index rebuilt empty although a skill is stored"
        assert restarted.get_skills_index() != ""

    async def test_rebuild_empty_store(self, agent_db):
        index = _index()
        await index.rebuild()
        assert index.entries == []
        assert index.get_skills_index() == ""

    async def test_rebuild_propagates_a_store_failure(self):
        """An unreadable database must not be mistaken for 'no skill taught yet'."""
        index = _index()
        index.repo = MagicMock(list_all=AsyncMock(side_effect=RuntimeError("db down")))
        with pytest.raises(RuntimeError):
            await index.rebuild()

    async def test_rebuild_drops_skills_deleted_elsewhere(self, agent_db):
        index = _index()
        await index.create("gone", "d", [], "body", user_id="u")
        await index.repo.delete("gone")

        await index.rebuild()

        assert index.entries == []


class TestSkillIndex:
    async def test_get_returns_markdown_with_frontmatter(self, agent_db):
        index = _index()
        await index.create("test-skill", "Test", ["test"], "Full content here", user_id="u")

        result = await index.get("test-skill")

        assert result is not None
        assert result.startswith("---\n")
        assert "name: test-skill" in result
        assert "Full content here" in result

    async def test_get_unknown_skill(self, agent_db):
        assert await _index().get("nonexistent") is None

    async def test_list_all(self, agent_db):
        index = _index()
        await index.create("skill-a", "A", ["a"], "Content", user_id="u")
        await index.create("skill-b", "B", ["b"], "Content", user_id="u")

        assert {e.name for e in index.list_all()} == {"skill-a", "skill-b"}

    async def test_create_stores_a_row_and_publishes(self, agent_db):
        index = _index()

        entry = await index.create("new-skill", "A new skill", ["tag1", "tag2"], "Procedure content", user_id="u")

        assert entry.name == "new-skill"
        with agent_db() as session:
            row = session.query(Skill).one()
            assert (row.name, row.description, row.tags, row.content) == (
                "new-skill",
                "A new skill",
                ["tag1", "tag2"],
                "Procedure content",
            )
        index._publisher.publish.assert_awaited_once()

    async def test_create_same_name_replaces_the_skill(self, agent_db):
        index = _index()
        await index.create("my-skill", "Old", ["old"], "Old body", user_id="u")
        entry = await index.create("my-skill", "New", ["new"], "New body", user_id="u")

        assert index.list_all() == [entry]
        assert index.entries[0].description == "New"
        assert "New body" in (await index.get("my-skill") or "")
        with agent_db() as session:
            assert session.query(Skill).count() == 1

    async def test_update_changes_only_the_given_fields(self, agent_db):
        index = _index()
        await index.create("my-skill", "Desc", ["t"], "Body", user_id="u")

        entry = await index.update("my-skill", content="New body", user_id="u")

        assert entry is not None
        assert (entry.description, entry.tags) == ("Desc", ["t"])
        assert "New body" in (await index.get("my-skill") or "")

    async def test_update_unknown_skill(self, agent_db):
        assert await _index().update("nope", description="x", user_id="u") is None

    async def test_delete_skill(self, agent_db):
        index = _index()
        await index.create("test-skill", "Test", ["test"], "Content", user_id="u")

        assert await index.delete("test-skill", user_id="u") is True

        assert index.entries == []
        with agent_db() as session:
            assert session.query(Skill).count() == 0
        assert await index.delete("test-skill", user_id="u") is False

    async def test_publish_failure_does_not_fail_the_write(self, agent_db):
        index = _index()
        index._publisher.publish = AsyncMock(side_effect=RuntimeError("mercure down"))

        await index.create("s", "d", [], "body", user_id="u")

        assert [e.name for e in index.entries] == ["s"]

    def test_skills_index_lists_name_and_description(self):
        """The index lists every skill as '- name: description'."""
        index = SkillIndex()
        index.entries = [
            SkillEntry("concert-link", "Concert links", ["concert"]),
            SkillEntry("recipe-grocery-link", "Lier recette et courses", ["recette"]),
        ]

        context = index.get_skills_index()
        assert "Compétences disponibles" in context
        assert "- concert-link: Concert links" in context
        assert "- recipe-grocery-link: Lier recette et courses" in context

    async def test_skills_index_injects_no_body(self, agent_db):
        """Skill bodies and tags never appear in the index."""
        index = _index()
        await index.create("concert-link", "Concert links", ["concert", "musique"], "Cherche le lien", user_id="u")

        context = index.get_skills_index()
        assert "Cherche le lien" not in context
        assert "musique" not in context

    def test_skills_index_order_is_stable(self):
        """The index is sorted by name whatever the insertion order, so it can be cached."""
        entries = [SkillEntry(n, "d", []) for n in ("zebra", "alpha", "mid")]
        first, second = SkillIndex(), SkillIndex()
        first.entries = list(entries)
        second.entries = list(reversed(entries))

        assert first.get_skills_index() == second.get_skills_index()
        lines = first.get_skills_index().splitlines()
        assert [line.split(":")[0] for line in lines if line.startswith("- ")] == ["- alpha", "- mid", "- zebra"]

    def test_skills_index_empty(self):
        """No skills means no section at all."""
        assert SkillIndex().get_skills_index() == ""


class TestLegacyImport:
    async def test_files_left_in_the_old_directory_move_to_the_database(self, agent_db, tmp_path):
        (tmp_path / "concert.md").write_text(
            "---\nname: concert-link\ndescription: Concert links\ntags: [concert]\n---\n\nCherche le lien\n"
        )
        (tmp_path / "invalid.md").write_text("no frontmatter here")
        (tmp_path / "broken.md").write_text("---\nnot: valid: yaml: [[\n---\n\nContent\n")
        index = _index()

        imported = await index.import_legacy_files(tmp_path)
        await index.rebuild()

        assert imported == 1
        assert [(e.name, e.description, e.tags) for e in index.entries] == [
            ("concert-link", "Concert links", ["concert"])
        ]
        assert "Cherche le lien" in (await index.get("concert-link") or "")

    async def test_import_never_overwrites_a_stored_skill(self, agent_db, tmp_path):
        (tmp_path / "s.md").write_text("---\nname: s\ndescription: old file\ntags: []\n---\n\nOld body\n")
        index = _index()
        await index.create("s", "kept", [], "Kept body", user_id="u")

        assert await index.import_legacy_files(tmp_path) == 0

        assert "Kept body" in (await index.get("s") or "")

    async def test_missing_directory_is_a_no_op(self, agent_db, tmp_path):
        assert await _index().import_legacy_files(tmp_path / "absent") == 0


class TestShippedSkills:
    """The digest skill ships with Maggie (MAG-709): written once into the folder, then the owner's."""

    async def test_the_digest_skill_is_seeded_with_its_order_and_its_screen(self, agent_db):
        index = _index()

        assert await index.seed_builtin() == ["bilan-soir", "digest", "recette", "releves-bancaires", "trajets"]
        await index.rebuild()

        digest = await index.get("digest") or ""
        for tool in ("get_weather", "get_events", "get_tasks", "manage_meals", "get_grocery_list"):
            assert tool in digest
        for forbidden in ("list_trips", "get_finance_summary", "get_activity_status", "Tes consignes d'hier soir"):
            assert forbidden not in digest
        assert "N'appelle jamais `send_voice_message`" in digest
        assert "Aucune question" in digest
        assert "jamais récitée" in digest
        order = ["**Météo**", "**Déroulé chronologique**", "**Tâches du jour sans heure**", "**Décision éventuelle**"]
        assert [digest.index(part) for part in order] == sorted(digest.index(part) for part in order)
        assert index.store.load("digest") is not None

    async def test_the_recipe_skill_is_seeded(self, agent_db):
        index = _index()
        await index.seed_builtin()
        await index.rebuild()

        skill = await index.get("recette") or ""
        assert skill.index("avant tout create_recipe") < skill.index("Je la crée ?")
        entry = next(e for e in index.entries if e.name == "recette")
        assert not any(tag.startswith("moment:") for tag in entry.tags)

    async def test_the_bank_statement_skill_reads_first_and_imports_only_what_is_chosen(self, agent_db):
        index = _index()
        await index.seed_builtin()
        await index.rebuild()

        skill = await index.get("releves-bancaires") or ""
        assert skill.index("read_bank_statement") < skill.index("import_bank_transactions")
        assert "n'écrit rien" in skill
        assert "uniquement les `ref` choisis" in skill
        assert "Jamais une période entière" in skill

    async def test_the_trips_skill_is_seeded(self, agent_db):
        index = _index()

        assert "trajets" in await index.seed_builtin()
        await index.rebuild()

        trips = await index.get("trajets") or ""
        assert "moment:planification" in trips
        assert "`estimate_trip`" in trips
        assert index.store.load("trajets") is not None

    async def test_the_bilan_soir_skill_names_its_five_steps_in_order_and_its_tools(self, agent_db):
        index = _index()
        await index.seed_builtin()
        await index.rebuild()

        bilan = await index.get("bilan-soir") or ""
        steps = ["`journee`", "`finance`", "`sante`", "`consignes`", "`demain`"]
        assert [bilan.index(step) for step in steps] == sorted(bilan.index(step) for step in steps)
        for tool in ("get_activity_status", "save_bilan_step", "get_finance_summary", "get_tasks"):
            assert tool in bilan
        assert "sans verdict" in bilan
        assert "moment:bilan-soir" in bilan
        for rule in ("add_bilan_consigne", "`reminder`", "`task`", "`instruction`", "Tu hésites"):
            assert rule in bilan
        for literal in (
            "scheduled_at",
            "due_date",
            "ne le calcule pas de tête",
            "jamais un article de la liste de courses",
        ):
            assert literal in bilan

    async def test_the_owners_copy_is_never_overwritten(self, agent_db):
        index = _index()
        await index.create("digest", "le mien", [], "Mon digest à moi", user_id="u")

        assert await index.seed_builtin() == ["bilan-soir", "recette", "releves-bancaires", "trajets"]

        assert "Mon digest à moi" in (await index.get("digest") or "")


class TestSupersededShippedSkills:
    """A stored copy that still equals an earlier shipped text takes the new one (MAG-753)."""

    async def test_an_untouched_earlier_shipped_copy_is_replaced(self, agent_db):
        index = _index()
        old_body = "Ancien texte livré"
        await index.create("bilan-soir", "ancien", [], old_body, user_id="u")
        digest = hashlib.sha256(old_body.encode()).hexdigest()

        with patch.dict(SUPERSEDED_BUILTIN_BODIES, {"bilan-soir": frozenset({digest})}):
            assert "bilan-soir" in await index.seed_builtin()
        await index.rebuild()

        assert "add_bilan_consigne" in (await index.get("bilan-soir") or "")

    @pytest.mark.parametrize(
        "deployed",
        [
            "865ed7bb25d31d55f85997030f664206cf77025ec70ce468b508b8af08779911",
            "8264ba9b4dadac5cb127765ad977ced1f6ec3ea459ff139a60f4d64ceb96ddc7",
            "a45371e2e7e7625c650317f86aca6cb2ad613d3333c24c8f978a342984520684",
        ],
    )
    def test_the_versions_deployed_by_mag_753_are_listed(self, deployed):
        assert deployed in SUPERSEDED_BUILTIN_BODIES["bilan-soir"]

    async def test_an_untouched_trips_copy_from_before_mag_856_is_replaced(self, agent_db):
        index = _index()
        old = "Pour chaque événement du jour qui a un lieu et qui n'a pas encore de trajet."
        await index.create("trajets", "ancien", [], old, user_id="u")
        digest = hashlib.sha256(old.encode()).hexdigest()

        with patch.dict(SUPERSEDED_BUILTIN_BODIES, {"trajets": SUPERSEDED_BUILTIN_BODIES["trajets"] | {digest}}):
            assert "trajets" in await index.seed_builtin()
        await index.rebuild()

        assert "## En conversation" in (await index.get("trajets") or "")

    def test_the_trips_body_deployed_before_mag_856_is_listed(self):
        assert "d83361f03e16dc8fa26a4f3fc82da33276c65d0ae55d3c28478a48be1d6ec157" in SUPERSEDED_BUILTIN_BODIES["trajets"]

    def test_the_digest_replaced_by_mag_807_is_listed(self):
        assert "edad938cdc10aad3cb738726f77f93eb11c214f7e843c2c99890b92e775bc6b1" in SUPERSEDED_BUILTIN_BODIES["digest"]

    def test_the_digest_replaced_by_mag_861_is_listed(self):
        assert "6c79d72a78d6fed17d333c7c5d98a52a2d5f35f264a844b9b20d8826853f9eec" in SUPERSEDED_BUILTIN_BODIES["digest"]

    def test_the_digest_still_deployed_on_13_nov_is_listed(self):
        assert "fa6c9fbe117c67ad53484bb531a9c0cd623873ffe3b17f4b42a5cff0b2d911e7" in SUPERSEDED_BUILTIN_BODIES["digest"]

    def test_the_bodies_shipped_before_mag_837_are_listed(self):
        assert "1388c31d86eae127d2a65a6c96f6568637617058f016bdbf4287cc7e1d11fdb1" in SUPERSEDED_BUILTIN_BODIES["digest"]
        assert "d7133b2abd3081fdd9e0e6e2fb608efa91dd43f70cef4256a14686a216d297da" in SUPERSEDED_BUILTIN_BODIES["bilan-soir"]

    def test_the_digest_shipped_before_mag_843_is_listed(self):
        assert "46d2535a0652939b4c7e798e97559660cb15e84a1a08e64a65293125b5bf65d5" in SUPERSEDED_BUILTIN_BODIES["digest"]

    async def test_an_untouched_previous_digest_is_replaced_by_the_shipped_one(self, agent_db):
        index = _index()
        await index.create("digest", "ancien", [], "Ancien digest", user_id="u")
        digest = hashlib.sha256(b"Ancien digest").hexdigest()

        with patch.dict(SUPERSEDED_BUILTIN_BODIES, {"digest": frozenset({digest})}):
            assert "digest" in await index.seed_builtin()
        await index.rebuild()

        assert "Contexte du jour" in (await index.get("digest") or "")

    async def test_an_untouched_previous_bilan_soir_is_replaced(self, agent_db):
        index = _index()
        await index.create("bilan-soir", "ancien", [], "Ancien bilan", user_id="u")
        digest = hashlib.sha256(b"Ancien bilan").hexdigest()

        with patch.dict(SUPERSEDED_BUILTIN_BODIES, {"bilan-soir": frozenset({digest})}):
            assert "bilan-soir" in await index.seed_builtin()
        await index.rebuild()

        assert "Paris" not in (await index.get("bilan-soir") or "")

    async def test_an_edited_copy_is_kept(self, agent_db):
        index = _index()
        await index.create("bilan-soir", "le mien", [], "Mon bilan édité", user_id="u")

        await index.seed_builtin()

        assert "Mon bilan édité" in (await index.get("bilan-soir") or "")


class TestSystemPromptSkills:
    @pytest.mark.asyncio
    async def test_system_prompt_carries_index_without_body(self, agent_db):
        """The system prompt (used by chat and proactions) has the skill index but no skill body."""
        index = _index()
        await index.create("recipe-grocery-link", "Lier recette et courses", [], "Corps secret", user_id="u")

        gateway = LLMGateway.__new__(LLMGateway)
        gateway.system_prompt = system_prompt_with(
            personality=MagicMock(get_system_prompt=AsyncMock(return_value="BASE")),
            agent_memory=MagicMock(blocks=AsyncMock(return_value=MemoryBlocks())),
        )

        with patch("app.prompt_sources.skill_index", index):
            prompt = await gateway.system_prompt.build("user-1")

        text = "".join(block["text"] for block in prompt)
        assert "- recipe-grocery-link: Lier recette et courses" in text
        assert "Corps secret" not in text


class TestSkillRoutes:
    def test_skills_endpoint_requires_auth(self, client):
        """GET /skills without auth returns 401 or 403."""
        response = client.get("/skills")
        assert response.status_code in (401, 403)

    @patch("app.api.skill_routes.skill_index")
    def test_list_skills_with_auth(self, mock_index, authed_client):
        """GET /skills with valid auth returns skills list."""
        mock_index.refresh = AsyncMock()
        mock_index.list_all.return_value = [
            SkillEntry(name="s1", description="Skill 1", tags=["a"]),
        ]

        response = authed_client.get("/skills")

        assert response.status_code == 200
        data = response.json()
        assert len(data) == 1
        assert data[0]["name"] == "s1"
        mock_index.refresh.assert_awaited_once()


class TestSkillsCreatedByAnotherProcess:
    """MAG-432: each worker process holds its own index, so a read must reload it before answering."""

    async def test_two_indexes_on_one_database_disagree_until_refreshed(self, agent_db):
        one, other = _index(), _index()
        await other.rebuild()

        await one.create("gestion-des-dates", "Dates", [], "Corps", user_id="u")

        assert other.list_all() == []
        await other.refresh()
        assert [e.name for e in other.list_all()] == ["gestion-des-dates"]

    def test_get_skills_lists_a_skill_created_by_another_process(self, agent_db, authed_client):
        one, other = _index(), _index()
        asyncio.run(other.rebuild())
        asyncio.run(one.create("chercher-dans-les-agendas", "Agendas", ["moment:chat"], "Corps", user_id="u"))
        asyncio.run(one.create("gestion-des-dates", "Dates", [], "Corps", user_id="u"))

        with patch("app.api.skill_routes.skill_index", other):
            listing = authed_client.get("/skills")

        assert listing.status_code == 200
        assert [s["name"] for s in listing.json()] == ["chercher-dans-les-agendas", "gestion-des-dates"]

    def test_get_skills_does_not_change_the_database(self, agent_db, authed_client):
        one, other = _index(), _index()
        asyncio.run(one.create("s", "d", ["t"], "Corps", user_id="u"))

        def stored() -> list[tuple]:
            with agent_db() as session:
                return [(s.name, s.description, list(s.tags), s.content) for s in session.query(Skill).all()]

        before = stored()
        with patch("app.api.skill_routes.skill_index", other):
            authed_client.get("/skills")

        assert stored() == before

    def test_get_skills_drops_a_skill_deleted_by_another_process(self, agent_db, authed_client):
        one, other = _index(), _index()
        asyncio.run(one.create("gone", "d", [], "Corps", user_id="u"))
        asyncio.run(other.rebuild())
        asyncio.run(one.delete("gone"))

        with patch("app.api.skill_routes.skill_index", other):
            listing = authed_client.get("/skills")

        assert listing.json() == []

    async def test_list_skills_tool_sees_a_skill_created_by_another_process(self, agent_db):
        from app.llm.tools import ToolRouter
        from app.native_tools import build_native_registry

        one, other = _index(), _index()
        await other.rebuild()
        await one.create("gestion-des-dates", "Dates", [], "Corps", user_id="u")

        with patch("app.skills.tools.skill_index", other):
            listed = await ToolRouter(natives=build_native_registry()).call_tool("list_skills", {}, user_id="u")

        assert [s["name"] for s in json.loads(listed)] == ["gestion-des-dates"]

    async def test_sub_agent_prompt_lists_a_skill_created_by_another_process(self, agent_db):
        from app.agents.delegate import _system_prompt

        one, other = _index(), _index()
        await other.rebuild()
        await one.create("gestion-des-dates", "Dates", [], "Corps", user_id="u")
        definition = MagicMock(prompt="BASE")

        with (
            patch("app.agents.delegate.skill_index", other),
            patch("app.agents.delegate.AgentMemory") as memory,
        ):
            memory.return_value.get_memory_context = AsyncMock(return_value="")
            prompt = await _system_prompt(definition, "u", [{"name": "get_skill"}])

        assert "- gestion-des-dates: Dates" in prompt


class TestSkillToolsAfterRestart:
    async def test_get_skill_tool_finds_a_skill_created_before_the_restart(self, agent_db):
        """MAG-187 journey, at the tool level: create_skill, restart, get_skill finds it and the prompt lists it."""
        from app.llm.tools import ToolRouter
        from app.native_tools import build_native_registry

        before = _index()
        with patch("app.skills.tools.skill_index", before):
            created = await ToolRouter(natives=build_native_registry()).call_tool(
                "create_skill",
                {"name": "concert-link", "description": "Lier un concert", "tags": ["concert"], "content": "Étapes"},
                user_id="u",
            )
        assert "error" not in created

        restarted = _index()
        await restarted.rebuild()
        with patch("app.skills.tools.skill_index", restarted):
            found = await ToolRouter(natives=build_native_registry()).call_tool("get_skill", {"name": "concert-link"}, user_id="u")

        assert "Étapes" in json.loads(found)["content"]
        assert "- concert-link: Lier un concert" in restarted.get_skills_index()


class TestLockedSkillTools:
    async def _locked_index(self) -> SkillIndex:
        index = _index()
        await index.create("verrouillee", "Desc", [], "Version du propriétaire", "u", by_owner=True)
        return index

    async def test_update_skill_on_a_locked_skill_says_locked_and_changes_nothing(self, agent_db):
        from app.llm.tools import ToolRouter
        from app.native_tools import build_native_registry
        from app.skills.index import LOCKED_SKILL_DETAIL

        index = await self._locked_index()
        before = (index.store.load("verrouillee"), await index.get("verrouillee"))
        with patch("app.skills.tools.skill_index", index):
            result = await ToolRouter(natives=build_native_registry()).call_tool(
                "update_skill", {"name": "verrouillee", "content": "Réécrit"}, user_id="u"
            )

        assert json.loads(result) == {"error": "locked", "skill": "verrouillee", "detail": LOCKED_SKILL_DETAIL}
        assert (index.store.load("verrouillee"), await index.get("verrouillee")) == before

    async def test_create_skill_over_a_locked_skill_says_locked(self, agent_db):
        from app.llm.tools import ToolRouter
        from app.native_tools import build_native_registry

        index = await self._locked_index()
        with patch("app.skills.tools.skill_index", index):
            result = await ToolRouter(natives=build_native_registry()).call_tool(
                "create_skill", {"name": "verrouillee", "description": "X", "tags": [], "content": "Remplacé"}, user_id="u"
            )

        assert json.loads(result)["error"] == "locked"
        assert "Version du propriétaire" in await index.get("verrouillee")


class TestPatchSkillTool:
    async def _call(self, index, arguments) -> dict:
        from app.llm.tools import ToolRouter
        from app.native_tools import build_native_registry

        with patch("app.skills.tools.skill_index", index):
            result = await ToolRouter(natives=build_native_registry()).call_tool("patch_skill", arguments, user_id="u")
        return json.loads(result)

    async def test_patch_skill_replaces_the_one_passage_and_keeps_the_rest(self, agent_db):
        index = _index()
        await index.create("s", "Desc", ["t"], "Étape 1\n  Étape 2 : vieux\nÉtape 3", "u")

        result = await self._call(index, {"name": "s", "old_text": "vieux", "new_text": "neuf"})

        assert result["patched"] is True
        assert (await index.get_skill("s")).content == "Étape 1\n  Étape 2 : neuf\nÉtape 3"
        assert index.store.load("s")[1] == "Étape 1\n  Étape 2 : neuf\nÉtape 3"

    async def test_patch_skill_on_a_passage_absent_changes_nothing(self, agent_db):
        index = _index()
        await index.create("s", "Desc", [], "Étape 1", "u")

        result = await self._call(index, {"name": "s", "old_text": "absent", "new_text": "x"})

        assert result["found"] == 0 and "exactly once" in result["error"]
        assert (await index.get_skill("s")).content == "Étape 1"
        assert index.store.load("s")[1] == "Étape 1"

    async def test_patch_skill_on_a_passage_found_twice_changes_nothing(self, agent_db):
        index = _index()
        await index.create("s", "Desc", [], "a et a", "u")

        result = await self._call(index, {"name": "s", "old_text": "a", "new_text": "b"})

        assert result["found"] == 2
        assert (await index.get_skill("s")).content == "a et a"
        assert index.store.load("s")[1] == "a et a"

    async def test_patch_skill_on_a_locked_skill_says_locked_and_changes_nothing(self, agent_db):
        from app.skills.index import LOCKED_SKILL_DETAIL

        index = _index()
        await index.create("s", "Desc", [], "Version du propriétaire", "u", by_owner=True)
        before = (index.store.load("s"), await index.get("s"))

        result = await self._call(index, {"name": "s", "old_text": "Version", "new_text": "Autre"})

        assert result == {"error": "locked", "skill": "s", "detail": LOCKED_SKILL_DETAIL}
        assert (index.store.load("s"), await index.get("s")) == before

    async def test_patch_skill_on_an_unknown_skill_says_not_found(self, agent_db):
        result = await self._call(_index(), {"name": "nope", "old_text": "a", "new_text": "b"})

        assert "not found" in result["error"]

    async def test_the_new_passage_goes_through_the_cleanup(self, agent_db):
        from app.skills.cleanup import CleanedSkill

        index = _index()
        await index.create("s", "Desc", [], "Appelle X puis finis", "u")
        cleanup = AsyncMock(return_value=CleanedSkill(None, "la personne", True))
        with patch("app.skills.tools.clean_skill", new=cleanup):
            result = await self._call(index, {"name": "s", "old_text": "X", "new_text": "Marie"})

        assert cleanup.call_args.kwargs["content"] == "Marie"
        assert result["rewritten"] is True and result["new_text"] == "la personne"
        assert (await index.get_skill("s")).content == "Appelle la personne puis finis"


def test_skill_table_is_registered_for_create_all():
    """A model missing from app.main's imports is never created in maggie_agent, and every skill write then fails."""
    import app.main  # noqa: F401
    from app.db.base import AgentBase

    assert "skill" in AgentBase.metadata.tables


class TestSkillRoutesOnDatabase:
    """The REST endpoints against a real (SQLite) store, so a missed `await` or a wrong field fails here."""

    def test_create_then_read_back(self, agent_db, authed_client):
        index = _index()
        with patch("app.api.skill_routes.skill_index", index):
            created = authed_client.post(
                "/skills", json={"name": "concert-link", "description": "Lier", "tags": ["c"], "content": "Étapes"}
            )
            detail = authed_client.get("/skills/concert-link")
            listing = authed_client.get("/skills")

        assert created.status_code == 201
        assert detail.status_code == 200
        body = detail.json()
        assert (body["name"], body["description"], body["tags"]) == ("concert-link", "Lier", ["c"])
        assert "Étapes" in body["content"]
        assert [s["name"] for s in listing.json()] == ["concert-link"]

    def test_detail_unknown_is_404(self, agent_db, authed_client):
        with patch("app.api.skill_routes.skill_index", _index()):
            assert authed_client.get("/skills/nope").status_code == 404

    def test_create_rejects_a_too_long_name(self, agent_db, authed_client):
        with patch("app.api.skill_routes.skill_index", _index()):
            response = authed_client.post(
                "/skills", json={"name": "x" * 201, "description": "d", "tags": [], "content": "c"}
            )
        assert response.status_code == 422

    def test_update_and_delete(self, agent_db, authed_client):
        index = _index()
        with patch("app.api.skill_routes.skill_index", index):
            authed_client.post("/skills", json={"name": "s", "description": "d", "tags": [], "content": "old"})
            updated = authed_client.put("/skills/s", json={"content": "new"})
            deleted = authed_client.delete("/skills/s")
            gone = authed_client.get("/skills/s")

        assert updated.status_code == 200
        assert deleted.status_code == 200
        assert gone.status_code == 404

    def test_an_edit_from_the_admin_locks_the_skill(self, agent_db, authed_client):
        index = _index()
        with patch("app.api.skill_routes.skill_index", index):
            authed_client.post("/skills", json={"name": "s", "description": "d", "tags": [], "content": "old"})
            assert index.store.load("s")[0].locked
            authed_client.put("/skills/s", json={"content": "new"})

        assert index.store.load("s")[0].locked

    def test_update_unknown_is_404(self, agent_db, authed_client):
        with patch("app.api.skill_routes.skill_index", _index()):
            assert authed_client.put("/skills/missing", json={"content": "x"}).status_code == 404
            assert authed_client.delete("/skills/missing").status_code == 404

    def test_endpoints_require_auth(self, client):
        assert client.get("/skills/any").status_code in (401, 403)
        body = {"name": "s", "description": "d", "tags": [], "content": "c"}
        assert client.post("/skills", json=body).status_code in (401, 403)
        assert client.put("/skills/s", json={"content": "x"}).status_code in (401, 403)
        assert client.delete("/skills/s").status_code in (401, 403)


class TestCreateSkillToolValidation:
    @pytest.mark.parametrize(
        "arguments",
        [
            {"name": "x" * 201, "content": "c"},
            {"name": "s", "content": "c", "tags": "not-a-list"},
            {"name": "", "content": "c"},
            {"name": "s", "content": ""},
        ],
    )
    async def test_bad_input_is_refused_without_storing(self, agent_db, arguments):
        from app.llm.tools import ToolRouter
        from app.native_tools import build_native_registry

        index = _index()
        with patch("app.skills.tools.skill_index", index):
            result = await ToolRouter(natives=build_native_registry()).call_tool("create_skill", arguments, user_id="u")

        assert "error" in json.loads(result)
        with agent_db() as session:
            assert session.query(Skill).count() == 0


    async def test_update_refuses_non_list_tags(self, agent_db):
        from app.llm.tools import ToolRouter
        from app.native_tools import build_native_registry

        index = _index()
        await index.create("s", "d", ["t"], "body", user_id="u")
        with patch("app.skills.tools.skill_index", index):
            result = await ToolRouter(natives=build_native_registry()).call_tool("update_skill", {"name": "s", "tags": "oops"}, user_id="u")

        assert "error" in json.loads(result)
        assert index.entries[0].tags == ["t"]


async def test_a_skill_created_by_another_process_reaches_the_next_prompt():
    """7 Oct.: the agent runs two worker processes, each with its own index. A skill created
    through one was missing from the prompts the other built, until a restart."""
    from unittest.mock import AsyncMock, MagicMock

    from app.skills.index import SkillIndex

    stored = []
    repo = MagicMock()
    repo.list_all = AsyncMock(side_effect=lambda: list(stored))
    this_process = SkillIndex(repo=repo)
    await this_process.rebuild()
    assert this_process.get_skills_index() == ""

    stored.append(MagicMock(description="Quand un rappel arrive", tags=[]))
    stored[0].name = "delivrer-un-rappel"
    await this_process.refresh()

    assert "delivrer-un-rappel" in this_process.get_skills_index()


async def test_a_failed_refresh_keeps_the_last_index():
    from unittest.mock import AsyncMock, MagicMock

    from app.skills.index import SkillEntry, SkillIndex

    repo = MagicMock()
    repo.list_all = AsyncMock(side_effect=OSError("database unreachable"))
    index = SkillIndex(repo=repo, entries=[SkillEntry(name="delivrer-un-rappel", description="Quand un rappel arrive", tags=[])])

    await index.refresh()

    assert "delivrer-un-rappel" in index.get_skills_index()


class TestRetiredShippedSkills:
    """The skills that are no longer shipped leave the store, unless the owner edited them (MAG-1012)."""

    async def test_a_retired_shipped_skill_left_untouched_is_deleted_at_start(self, agent_db):
        index = _index()
        body = "Ancien texte livré"
        await index.create("taches", "ancien", [], body, user_id="u")
        digest = hashlib.sha256(body.encode()).hexdigest()

        with patch.dict(RETIRED_BUILTIN_BODIES, {"taches": frozenset({digest})}):
            assert await index.retire_builtin() == ["taches"]

        assert await index.get("taches") is None

    async def test_a_retired_shipped_skill_the_owner_edited_is_kept(self, agent_db):
        index = _index()
        await index.create("taches", "le mien", [], "Ma version", user_id="u")

        assert await index.retire_builtin() == []

        assert "Ma version" in (await index.get("taches") or "")
