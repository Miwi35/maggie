"""The evening review (MAG-1090): a judge, in a run of its own, files each turn of the day as a tagged run."""

import json
from datetime import UTC, datetime, timedelta
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch
from zoneinfo import ZoneInfo

import pytest

from app.config import settings
from app.db.journal_model import CHAT, NIGHT, PLANNING, PROACTION, REVIEW, JournalRun
from app.db.models import Message
from app.db.rule_version_model import RULE_SKILL, RuleVersion
from app.db.turn_review_model import TurnReview, TurnType
from app.domain import activity
from app.llm import models
from app.review import evening
from app.review.evening import EveningReview, normalize_type
from tests.conftest import _SyncSessionAsAsync

USER = "01JDEVENNGREVEW00000000000"
NOW = datetime(2026, 12, 1, 0, 30, tzinfo=UTC)  # 1 h 30 in Paris
OK = {
    "type": "créer un événement",
    "new_type_description": None,
    "verdict": "ok",
    "rule": {"kind": "generic", "key": None},
    "motif": None,
    "scope": None,
    "proposal": None,
}
SKILL_TEXT = "Pour un rendez-vous, crée l'événement avec create_event, sans demander confirmation."


class FakeJudge:
    """A client that answers each call with the next answer, and keeps what it was asked."""

    def __init__(self, *answers):
        self.answers = list(answers)
        self.calls: list[dict] = []
        self.messages = SimpleNamespace(create=self.create)

    async def create(self, **kwargs):
        self.calls.append(kwargs)
        answer = self.answers.pop(0) if len(self.answers) > 1 else self.answers[0]
        text = answer if isinstance(answer, str) else json.dumps(answer, ensure_ascii=False)
        return SimpleNamespace(
            content=[SimpleNamespace(text=text)],
            usage=SimpleNamespace(input_tokens=100, output_tokens=20),
        )

    def context(self, index: int = 0) -> dict:
        return json.loads(self.calls[index]["messages"][0]["content"])


@pytest.fixture()
def review_db():
    """The journal, the messages, the rule versions and the review's tables on one in-memory database."""
    from sqlalchemy import create_engine
    from sqlalchemy.orm import sessionmaker
    from sqlalchemy.pool import StaticPool

    engine = create_engine("sqlite://", poolclass=StaticPool, connect_args={"check_same_thread": False})
    for model in (JournalRun, Message, RuleVersion, TurnType, TurnReview):
        model.__table__.create(engine)
    factory = sessionmaker(engine, expire_on_commit=False)

    def open_session():
        return _SyncSessionAsAsync(factory())

    with (
        patch("app.db.journal_repository.agent_session", open_session),
        patch("app.db.message_repository.agent_session", open_session),
        patch("app.db.rule_version_repository.agent_session", open_session),
        patch("app.db.turn_review_repository.agent_session", open_session),
    ):
        yield factory
    engine.dispose()


@pytest.fixture(autouse=True)
def owner(monkeypatch):
    monkeypatch.setattr(evening, "resolve_user_timezone", AsyncMock(return_value=ZoneInfo("Europe/Paris")))
    monkeypatch.setattr(evening, "is_technical_account", AsyncMock(return_value=False))
    monkeypatch.setattr(evening, "resolve_user_email", AsyncMock(return_value="owner@example.com"))
    monkeypatch.setattr(evening, "client_for", AsyncMock(side_effect=lambda _u, c: c))


def add(factory, *rows):
    with factory() as session:
        session.add_all(rows)
        session.commit()


def turn(turn_id: str, at: datetime, kind: str = CHAT, **fields) -> JournalRun:
    return JournalRun(
        id=turn_id,
        user_id=fields.pop("user_id", USER),
        kind=kind,
        status="completed",
        day=at.astimezone(ZoneInfo("Europe/Paris")).date().isoformat(),
        started_at=at,
        duration_ms=1000,
        **fields,
    )


def chat_turn(factory, turn_id: str, at: datetime, text: str, *, context: str = "ctx-1", **fields) -> JournalRun:
    add(factory, Message(id=f"m-{turn_id}", user_id=USER, role="user", content=text, context_id=context, created_at=at))
    run = turn(turn_id, at, message_id=f"m-{turn_id}", **fields)
    add(factory, run)
    return run


def reviews(factory) -> list[TurnReview]:
    with factory() as session:
        return list(session.query(TurnReview).order_by(TurnReview.created_at).all())


def journal(factory, kind: str = REVIEW) -> list[JournalRun]:
    with factory() as session:
        return list(session.query(JournalRun).filter(JournalRun.kind == kind).all())


async def review(judge, now: datetime = NOW, *, force: bool = False):
    return await EveningReview(client=judge).run(USER, now, force=force)


AT = datetime(2026, 11, 30, 9, 0, tzinfo=UTC)


async def test_the_review_call_offers_no_tool(review_db):
    chat_turn(review_db, "t1", AT, "Ajoute le dentiste jeudi")
    judge = FakeJudge(OK)

    await review(judge)

    call = judge.calls[0]
    assert "tools" not in call and "tool_choice" not in call
    assert call["model"] == models.model_for(models.REVIEW)
    assert call == call | models.effort_kwargs(models.REVIEW)


async def test_the_judge_never_gets_maggies_prompt_nor_the_thread(review_db):
    add(review_db, Message(id="old", user_id=USER, role="user", content="Mon code secret est 1234", context_id="ctx-1",
                           created_at=AT - timedelta(minutes=5)))
    chat_turn(review_db, "t1", AT, "Ajoute le dentiste jeudi", response="C'est noté.")
    judge = FakeJudge(OK)

    await review(judge)

    call = judge.calls[0]
    assert call["system"] == evening.SYSTEM_PROMPT
    assert call["system"].startswith("Tu es le juge de la revue du soir")
    assert "Tu es Maggie" not in call["system"]
    assert len(call["messages"]) == 1
    sent = call["messages"][0]["content"]
    assert "Ajoute le dentiste jeudi" in sent
    assert "Mon code secret" not in sent


async def test_the_review_calls_no_tool_of_maggie(review_db):
    chat_turn(review_db, "t1", AT, "Ajoute le dentiste jeudi")
    mcp = AsyncMock(side_effect=AssertionError("the review called a tool"))
    with patch("app.mcp.client.mcp_client.call_tool", mcp):
        done = await review(FakeJudge(OK))

    assert done["reviewed"] == 1
    mcp.assert_not_awaited()


async def test_each_turn_of_the_day_becomes_one_tagged_run(review_db):
    calls = [{"name": "create_event", "input": {"title": "Dentiste"}, "result": '{"id": "e1"}', "error": None}]
    chat_turn(review_db, "t1", AT, "Ajoute le dentiste jeudi", tool_calls=calls, response="C'est noté.")
    add(review_db, turn("t2", AT + timedelta(hours=1), PROACTION, prompt="Rappelle les courses"))
    add(review_db, turn("t3", AT + timedelta(hours=2), PLANNING))
    add(review_db, turn("t4", AT + timedelta(hours=3), NIGHT))
    judge = FakeJudge(OK)

    done = await review(judge)

    assert done["reviewed"] == 3
    filed = reviews(review_db)
    assert [r.turn_id for r in filed] == ["t1", "t2", "t3"]
    first = filed[0]
    assert (first.type, first.verdict, first.rule_kind, first.rule_key, first.day) == (
        "créer un événement", "ok", "generic", None, "2026-11-30")
    assert first.actions == [{"tool": "create_event", "input": {"title": "Dentiste"}, "result": '{"id": "e1"}'}]
    assert judge.context(0)["tour"]["appels"][0]["outil"] == "create_event"
    assert judge.context(1)["tour"]["consigne"] == "Rappelle les courses"


async def test_a_run_keeps_the_version_of_its_rule_from_the_trace(review_db):
    add(review_db, RuleVersion(rule_kind=RULE_SKILL, rule_key="agenda", version=2, author="maggie",
                               snapshot={"description": "Agenda", "content": SKILL_TEXT}, motivated_by=[]))
    chat_turn(review_db, "t1", AT, "Ajoute le dentiste jeudi", versions={"skills": {"agenda": 2}, "instructions": {}})
    miss = OK | {"verdict": "miss", "rule": {"kind": "skill", "key": "agenda"}, "motif": "Pas d'événement créé.",
                 "scope": "personal", "proposal": {"old_text": "sans", "new_text": "avec", "note": "n"}}
    judge = FakeJudge(miss)

    with patch("app.review.evening.apply_proposal", AsyncMock(return_value="proposition")):
        done = await review(judge)

    filed = reviews(review_db)[0]
    assert (filed.rule_kind, filed.rule_key, filed.rule_version) == ("skill", "agenda", "2")
    assert (filed.scope, filed.motif, filed.proposal["new_text"]) == ("personal", "Pas d'événement créé.", "avec")
    assert judge.context()["regles"] == [
        {"kind": "skill", "key": "agenda", "version": "2", "texte": f"Agenda\n{SKILL_TEXT}"}
    ]
    assert done["misses"] == 1


async def test_a_generic_run_keeps_the_release(review_db):
    chat_turn(review_db, "t1", AT, "Bonjour", release="abc123")

    await review(FakeJudge(OK))

    assert reviews(review_db)[0].rule_version == "abc123"


async def test_a_run_is_filed_under_an_existing_type(review_db):
    add(review_db, TurnType(name="créer un événement", description="Ajouter un rendez-vous à l'agenda"))
    chat_turn(review_db, "t1", AT, "ajoute le dentiste jeudi")
    judge = FakeJudge(OK)

    await review(judge)

    assert reviews(review_db)[0].type == "créer un événement"
    assert judge.context()["types"] == [
        {"name": "créer un événement", "description": "Ajouter un rendez-vous à l'agenda"}
    ]
    with review_db() as session:
        assert session.query(TurnType).count() == 1


async def test_a_new_type_named_like_an_existing_one_is_filed_under_it(review_db):
    add(review_db, TurnType(name="créer un événement", description="Ajouter un rendez-vous à l'agenda"))
    chat_turn(review_db, "t1", AT, "ajoute le dentiste jeudi")

    await review(FakeJudge(OK | {"type": "Creer  un  Evenement", "new_type_description": "Autre"}))

    assert reviews(review_db)[0].type == "créer un événement"
    with review_db() as session:
        assert session.query(TurnType).count() == 1


async def test_a_new_type_is_created_only_with_a_description(review_db):
    chat_turn(review_db, "t1", AT, "Ajoute du lait")
    chat_turn(review_db, "t2", AT + timedelta(hours=1), "Quel temps fait-il ?")

    await review(FakeJudge(
        OK | {"type": "ajouter aux courses", "new_type_description": "Mettre un article sur la liste"},
        OK | {"type": "donner la météo"},
    ))

    with review_db() as session:
        assert [t.name for t in session.query(TurnType).all()] == ["ajouter aux courses"]
    assert [r.type for r in reviews(review_db)] == ["ajouter aux courses", "donner la météo"]


def test_type_names_are_compared_without_case_accents_or_extra_spaces():
    assert normalize_type("  Créer   un ÉVÉNEMENT ") == normalize_type("creer un evenement")


async def test_the_owner_correction_is_the_next_owner_message_of_the_thread(review_db):
    chat_turn(review_db, "t1", AT, "Ajoute le dentiste jeudi")
    add(
        review_db,
        Message(id="a1", user_id=USER, role="assistant", content="C'est noté.", context_id="ctx-1",
                created_at=AT + timedelta(seconds=5)),
        Message(id="other", user_id=USER, role="user", content="Et la météo ?", context_id="ctx-2",
                created_at=AT + timedelta(minutes=1)),
        Message(id="fix", user_id=USER, role="user", content="Non, vendredi !", context_id="ctx-1",
                created_at=AT + timedelta(minutes=2)),
    )
    chat_turn(review_db, "t2", AT + timedelta(hours=1), "Merci", context="ctx-3")
    judge = FakeJudge(OK)

    await review(judge)

    assert judge.context(0)["correction_du_proprietaire"] == "Non, vendredi !"
    assert judge.context(1)["correction_du_proprietaire"] is None
    assert [r.owner_correction for r in reviews(review_db)] == ["Non, vendredi !", None]


@pytest.mark.parametrize(
    "answer",
    ["Ce tour est réussi.", json.dumps(OK | {"verdict": "peut-être"}), json.dumps({"type": "x"})],
)
async def test_an_unreadable_answer_leaves_the_turn_for_the_next_evening(review_db, answer):
    chat_turn(review_db, "t1", AT, "Ajoute le dentiste jeudi")

    await review(FakeJudge(answer))

    assert reviews(review_db) == []
    tomorrow = NOW + timedelta(days=1)
    await review(FakeJudge(OK), tomorrow)
    assert [r.turn_id for r in reviews(review_db)] == ["t1"]


async def test_a_fenced_answer_is_read(review_db):
    chat_turn(review_db, "t1", AT, "Ajoute le dentiste jeudi")

    await review(FakeJudge(f"```json\n{json.dumps(OK)}\n```"))

    assert len(reviews(review_db)) == 1


async def test_no_turn_no_call_and_no_journal_line(review_db):
    judge = FakeJudge(OK)

    assert await review(judge) is None

    assert judge.calls == []
    assert journal(review_db) == []


async def test_at_most_max_turns_are_reviewed_oldest_first(review_db):
    for i in range(settings.evening_review_max_turns + 2):
        add(review_db, turn(f"t{i:03d}", AT - timedelta(hours=3) + timedelta(minutes=i), PROACTION, prompt=str(i)))
    judge = FakeJudge(OK)

    done = await review(judge)

    assert done["reviewed"] == settings.evening_review_max_turns
    assert len(judge.calls) == settings.evening_review_max_turns
    filed = {r.turn_id for r in reviews(review_db)}
    assert filed == {f"t{i:03d}" for i in range(settings.evening_review_max_turns)}


async def test_a_turn_older_than_a_day_is_not_read_by_the_first_review(review_db):
    chat_turn(review_db, "old", NOW - timedelta(days=2), "Ancien")
    judge = FakeJudge(OK)

    assert await review(judge) is None
    assert judge.calls == []


async def test_the_review_is_due_once_per_evening_after_its_hour(review_db):
    chat_turn(review_db, "t1", AT, "Ajoute le dentiste jeudi")
    judge = FakeJudge(OK)
    before = datetime(2026, 11, 30, 23, 30, tzinfo=UTC)  # 0 h 30 in Paris

    assert await review(judge, before) is None
    assert judge.calls == []

    assert (await review(judge))["reviewed"] == 1
    chat_turn(review_db, "t2", NOW + timedelta(minutes=5), "Encore une chose")
    assert await review(judge, NOW + timedelta(minutes=20)) is None
    assert len(judge.calls) == 1


async def test_technical_accounts_are_skipped(review_db, monkeypatch):
    chat_turn(review_db, "t1", AT, "Ajoute le dentiste jeudi")
    monkeypatch.setattr(evening, "is_technical_account", AsyncMock(return_value=True))
    judge = FakeJudge(OK)

    assert await review(judge, force=True) is None
    assert judge.calls == []


async def test_run_all_leaves_technical_accounts_out(review_db, monkeypatch):
    chat_turn(review_db, "t1", AT, "Ajoute le dentiste jeudi")
    monkeypatch.setattr(evening, "resolve_user_email", AsyncMock(return_value="smoke@maggie.local"))
    monkeypatch.setattr(evening, "TECHNICAL_ACCOUNT_EMAILS", frozenset({"smoke@maggie.local"}))
    judge = FakeJudge(OK)

    assert await EveningReview(client=judge).run_all(NOW) == []
    assert judge.calls == []


async def test_run_all_reviews_every_owner_with_turns(review_db):
    chat_turn(review_db, "t1", AT, "Ajoute le dentiste jeudi")
    judge = FakeJudge(OK)

    done = await EveningReview(client=judge).run_all(NOW)

    assert [d["reviewed"] for d in done] == [1]


async def test_the_review_is_a_journal_line_with_its_usage(review_db):
    chat_turn(review_db, "t1", AT, "Ajoute le dentiste jeudi")
    chat_turn(review_db, "t2", AT + timedelta(hours=1), "Ajoute le pain")
    miss = OK | {"verdict": "miss", "motif": "Rien ajouté.", "scope": "generic", "proposal": {"suggestion": "s"}}

    with patch("app.review.evening.report", AsyncMock(return_value=True)):
        await review(FakeJudge(OK, miss))

    [line] = journal(review_db)
    assert (line.summary, line.day) == ("2 tours relus · 1 ratés · 0 corrections · 1 suggestions", "2026-12-01")
    model = models.model_for(models.REVIEW)
    assert line.usage_by_model[model]["input"] == 200
    assert line.usage_by_model[model]["output"] == 40
    entry = activity.entry(line.to_dict())
    assert entry["trigger"] == "night"
    assert entry["authorizedBy"] == {"kind": "night"}
