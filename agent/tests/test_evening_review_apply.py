"""What the evening review does with a proposal (MAG-1092): written as a version of the rule, or only proposed."""

import json
from datetime import UTC, datetime, timedelta
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

import pytest

from app.db.instruction_model import InstructionKind
from app.db.rule_version_model import RULE_INSTRUCTION, RULE_SKILL
from app.db.rule_version_repository import rule_version_repo
from app.db.turn_review_model import TurnReview
from app.db.turn_review_repository import turn_review_repo
from app.domain.instructions.service import instruction_service
from app.review.apply import apply_proposal
from app.skills.document import SkillEntry
from app.skills.index import SkillIndex
from tests.conftest import _SyncSessionAsAsync

USER = "01JDEVENNGREVEW00000000000"
TURN_AT = datetime(2026, 11, 30, 9, 0, tzinfo=UTC)
SKILL = ("agenda", "Quand on parle d'agenda", ["agenda"], "Crée l'événement sans demander confirmation.")


@pytest.fixture()
def apply_db(agent_db):
    """The agent database of `agent_db`, with the table of the tagged runs, and a skill index of the test."""
    engine = agent_db.kw["bind"]
    TurnReview.__table__.create(engine)

    def open_session():
        return _SyncSessionAsAsync(agent_db())

    index = SkillIndex()
    index._publisher.publish = AsyncMock()
    index.shipped["digest"] = SkillEntry("digest", "Le digest", [], "Le digest du matin.", shipped=True)
    with (
        patch("app.db.turn_review_repository.agent_session", open_session),
        patch("app.review.apply.skill_index", index),
    ):
        yield index


def miss(rule_kind: str, rule_key: str, proposal: dict | None, *, scope: str = "personal") -> TurnReview:
    return TurnReview(
        id="r1", user_id=USER, turn_id="t1", day="2026-11-30", type="créer un événement", verdict="miss",
        rule_kind=rule_kind, rule_key=rule_key, rule_version="1", motif="Pas d'événement créé.", scope=scope,
        actions=[], proposal=proposal, created_at=datetime.now(UTC),
    )  # fmt: skip


async def filed(review: TurnReview) -> TurnReview:
    return await turn_review_repo.store(review)


async def test_a_personal_miss_on_a_learned_skill_patches_it_as_a_review_version(apply_db):
    await apply_db.create(*SKILL, user_id=USER)
    review = await filed(miss("skill", "agenda", {"old_text": "sans demander", "new_text": "après avoir demandé"}))

    applied = await apply_proposal(review, user_id=USER, turn_at=TURN_AT)

    assert applied == "version"
    assert review.proposal["applied"] == "version"
    entry = await apply_db.get_skill("agenda")
    assert entry.content == "Crée l'événement après avoir demandé confirmation."
    latest = (await rule_version_repo.list_versions(RULE_SKILL, "agenda"))[0]
    assert (latest.version, latest.author) == (2, "review")
    assert latest.motivated_by == [{"turnId": "t1", "at": TURN_AT.isoformat()}]
    assert latest.note == "Raté corrigé : Pas d'événement créé."


async def test_a_personal_miss_on_a_shipped_skill_adds_a_preference(apply_db):
    review = await filed(miss("skill", "digest", {"new_text": "Digest en trois phrases au plus."}))

    applied = await apply_proposal(review, user_id=USER, turn_at=TURN_AT)

    assert applied == "version"
    from app.db.instruction_repository import instruction_repo

    [preference] = await instruction_repo.find_for_skill(USER, "digest")
    assert (preference.content, preference.kind, preference.version) == (
        "Digest en trois phrases au plus.",
        InstructionKind.SKILL,
        1,
    )
    [version] = await rule_version_repo.list_versions(RULE_INSTRUCTION, preference.id)
    assert (version.author, version.note) == ("review", "Raté corrigé : Pas d'événement créé.")
    assert version.motivated_by == [{"turnId": "t1", "at": TURN_AT.isoformat()}]


async def test_a_personal_miss_on_a_preference_adds_a_version_of_it(apply_db):
    preference = await instruction_service.store(USER, "Digest long.", InstructionKind.SKILL, skill="digest")
    review = await filed(miss("instruction", preference.id, {"old_text": "long", "new_text": "court"}))

    applied = await apply_proposal(review, user_id=USER, turn_at=TURN_AT)

    assert applied == "version"
    versions = await rule_version_repo.list_versions(RULE_INSTRUCTION, preference.id)
    assert [(v.version, v.author) for v in versions] == [(2, "review"), (1, "owner")]
    assert versions[0].snapshot["content"] == "Digest court."


async def test_a_miss_on_an_instruction_is_only_proposed(apply_db):
    for kind in (InstructionKind.PLANNING, InstructionKind.BEHAVIOR):
        instruction = await instruction_service.store(USER, "Tutoie-moi.", kind)
        review = miss("instruction", instruction.id, {"old_text": "Tutoie", "new_text": "Vouvoie"})
        review.id, review.turn_id = f"r-{kind.value}", f"t-{kind.value}"

        assert await apply_proposal(await filed(review), user_id=USER) == "proposition"

        assert len(await rule_version_repo.list_versions(RULE_INSTRUCTION, instruction.id)) == 1


async def test_a_miss_on_a_locked_skill_is_only_proposed(apply_db):
    await apply_db.create(*SKILL, user_id=USER, by_owner=True)
    review = await filed(miss("skill", "agenda", {"old_text": "sans demander", "new_text": "après avoir demandé"}))

    assert await apply_proposal(review, user_id=USER) == "proposition"

    assert (await apply_db.get_skill("agenda")).content == SKILL[3]
    assert len(await rule_version_repo.list_versions(RULE_SKILL, "agenda")) == 1


async def test_a_passage_not_found_is_only_proposed(apply_db):
    await apply_db.create(*SKILL, user_id=USER)
    review = await filed(miss("skill", "agenda", {"old_text": "un passage absent", "new_text": "autre chose"}))

    assert await apply_proposal(review, user_id=USER) == "proposition"

    assert (await apply_db.get_skill("agenda")).content == SKILL[3]


async def test_a_failed_write_is_skipped_and_the_review_goes_on(apply_db):
    await apply_db.create(*SKILL, user_id=USER)
    review = await filed(miss("skill", "agenda", {"old_text": "sans demander", "new_text": "après avoir demandé"}))

    with patch.object(apply_db, "patch", AsyncMock(side_effect=RuntimeError("disk full"))):
        applied = await apply_proposal(review, user_id=USER)

    assert applied == "skipped"
    assert review.proposal["applied"] == "skipped"


class FakeCleaner:
    """A client whose cleanup answers with the text it is told to, and keeps what it was asked."""

    def __init__(self, content: str):
        self.content, self.calls = content, []
        self.messages = SimpleNamespace(create=self.create)

    async def create(self, **kwargs):
        self.calls.append(kwargs)
        return SimpleNamespace(
            content=[SimpleNamespace(text=json.dumps({"description": None, "content": self.content}))],
            usage=SimpleNamespace(input_tokens=10, output_tokens=5),
        )


async def test_a_generic_miss_becomes_a_cleaned_suggestion(apply_db):
    cleaner = FakeCleaner("Le rappel d'un rendez-vous devrait citer son lieu.")
    proposal = {"suggestion": "Le rappel du dentiste de Mme Martin devrait citer son lieu."}
    review = await filed(miss("generic", None, proposal, scope="generic"))

    applied = await apply_proposal(review, user_id=USER, client=cleaner)

    assert applied == "suggestion"
    assert review.proposal == {
        "suggestion": "Le rappel d'un rendez-vous devrait citer son lieu.",
        "applied": "suggestion",
    }
    assert "Mme Martin" in cleaner.calls[0]["messages"][0]["content"]


async def test_the_same_suggestion_within_30_days_is_not_repeated(apply_db):
    suggestion = {"suggestion": "Le rappel devrait citer son lieu."}
    first = await filed(miss("generic", None, suggestion, scope="generic"))
    assert await apply_proposal(first, user_id=USER, client=FakeCleaner(suggestion["suggestion"])) == "suggestion"
    again = miss("generic", None, suggestion, scope="generic")
    again.id, again.turn_id = "r2", "t2"

    assert await apply_proposal(await filed(again), user_id=USER, client=FakeCleaner("x")) == "duplicate"
    assert again.proposal["applied"] == "duplicate"

    assert not await turn_review_repo.is_duplicate(USER, first.type, None, datetime.now(UTC) + timedelta(days=1))
