"""Reading the versions of a rule and going back to one, through the API (MAG-1080)."""

from unittest.mock import AsyncMock, patch

import pytest

from app.db.skill_repository import skill_repo
from app.domain.instructions.service import instruction_service
from app.skills.index import skill_index
from app.skills.store import skill_files

RAPPEL = ("rappel-livraison", "Quand un rappel arrive", ["rappel"], "Une notification push.")


@pytest.fixture()
def rules(agent_db):
    with patch.object(skill_index._publisher, "publish", AsyncMock()):
        yield


async def _three_versions() -> None:
    await skill_index.create(*RAPPEL, user_id="test-user")
    await skill_index.update(RAPPEL[0], content="Un SMS.", user_id="test-user")
    await skill_index.update(RAPPEL[0], content="Un appel.", user_id="test-user", by_owner=True)


class TestRuleVersions:
    async def test_versions_are_listed_newest_first_with_the_active_one(self, rules, authed_client):
        await _three_versions()

        response = authed_client.get(f"/rules/skill/{RAPPEL[0]}/versions")

        assert response.status_code == 200
        body = response.json()
        assert (body["kind"], body["key"], body["activeVersion"]) == ("skill", RAPPEL[0], 3)
        assert [(v["version"], v["author"]) for v in body["versions"]] == [(3, "owner"), (2, "maggie"), (1, "maggie")]
        assert body["versions"][1]["snapshot"] == {"description": RAPPEL[1], "tags": RAPPEL[2], "content": "Un SMS."}
        assert set(body["versions"][0]) == {"version", "snapshot", "author", "motivatedBy", "revertOf", "note", "createdAt"}

    async def test_revert_restores_the_snapshot_as_a_new_version(self, rules, authed_client):
        await _three_versions()

        response = authed_client.post(f"/rules/skill/{RAPPEL[0]}/revert", json={"version": 1})

        assert response.status_code == 200
        created = response.json()
        assert (created["version"], created["author"], created["revertOf"]) == (4, "owner", 1)
        assert created["snapshot"]["content"] == RAPPEL[3]
        stored = await skill_repo.get(RAPPEL[0])
        assert (stored.content, stored.version) == (RAPPEL[3], 4)
        assert skill_files.load(RAPPEL[0])[1].strip() == RAPPEL[3]
        listed = authed_client.get(f"/rules/skill/{RAPPEL[0]}/versions").json()
        assert listed["activeVersion"] == 4

    async def test_revert_of_an_instruction_restores_its_content(self, rules, authed_client):
        instruction = await instruction_service.store("test-user", "Pas après 21h")
        await instruction_service.update("test-user", instruction.id, "Pas après 22h")

        response = authed_client.post(f"/rules/instruction/{instruction.id}/revert", json={"version": 1})

        assert response.status_code == 200
        assert (response.json()["version"], response.json()["snapshot"]["content"]) == (3, "Pas après 21h")
        listed = authed_client.get(f"/rules/instruction/{instruction.id}/versions").json()
        assert listed["activeVersion"] == 3

    async def test_revert_to_the_active_version_is_409(self, rules, authed_client):
        await _three_versions()

        response = authed_client.post(f"/rules/skill/{RAPPEL[0]}/revert", json={"version": 3})

        assert response.status_code == 409
        assert (await skill_repo.get(RAPPEL[0])).version == 3

    async def test_an_unknown_rule_or_version_is_404(self, rules, authed_client):
        await _three_versions()

        assert authed_client.get("/rules/skill/inconnue/versions").status_code == 404
        assert authed_client.post("/rules/skill/inconnue/revert", json={"version": 1}).status_code == 404
        assert authed_client.post(f"/rules/skill/{RAPPEL[0]}/revert", json={"version": 9}).status_code == 404
        assert authed_client.get("/rules/instruction/inconnue/versions").status_code == 404

    async def test_an_instruction_of_another_user_is_404(self, rules, authed_client):
        instruction = await instruction_service.store("other-user", "Pas après 21h")
        await instruction_service.update("other-user", instruction.id, "Pas après 22h")

        assert authed_client.get(f"/rules/instruction/{instruction.id}/versions").status_code == 404
        response = authed_client.post(f"/rules/instruction/{instruction.id}/revert", json={"version": 1})
        assert response.status_code == 404

    def test_an_unknown_kind_is_422(self, authed_client):
        assert authed_client.get("/rules/personality/x/versions").status_code == 422
        assert authed_client.post("/rules/personality/x/revert", json={"version": 1}).status_code == 422

    def test_unauthenticated_is_401(self, client):
        assert client.get(f"/rules/skill/{RAPPEL[0]}/versions").status_code == 401
        assert client.post(f"/rules/skill/{RAPPEL[0]}/revert", json={"version": 1}).status_code == 401
