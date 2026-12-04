"""Compaction (MAG-1093): a new version of a rule sums up the runs of the old one in its note, then deletes them."""

from datetime import UTC, datetime
from types import SimpleNamespace
from unittest.mock import patch

import pytest


from app.db.rule_version_model import RULE_INSTRUCTION, RULE_SKILL, RuleVersion
from app.db import rule_version_repository
from app.db.rule_version_repository import rule_version_repo
from app.db.turn_review_model import TurnReview
from app.review.compaction import compaction_note, merge_note
from app.review.evening import EveningReview
from tests.conftest import _SyncSessionAsAsync

USER = "01JDEVENNGREVEW00000000000"


@pytest.fixture()
def db():
    from sqlalchemy import create_engine
    from sqlalchemy.orm import sessionmaker
    from sqlalchemy.pool import StaticPool

    engine = create_engine("sqlite://", poolclass=StaticPool, connect_args={"check_same_thread": False})
    for model in (RuleVersion, TurnReview):
        model.__table__.create(engine)
    factory = sessionmaker(engine, expire_on_commit=False)

    def open_session():
        return _SyncSessionAsAsync(factory())

    with (
        patch("app.db.rule_version_repository.agent_session", open_session),
        patch("app.db.turn_review_repository.agent_session", open_session),
    ):
        yield factory
    engine.dispose()


def run(turn_id, verdict="ok", motif=None, kind=RULE_SKILL, key="agenda", version="1", **fields):
    return TurnReview(
        id=f"r-{turn_id}", user_id=USER, turn_id=turn_id, day="2026-11-30", type="t", verdict=verdict,
        rule_kind=kind, rule_key=key, rule_version=version, motif=motif, actions=[],
        created_at=datetime(2026, 11, 30, 9, int(turn_id[1:]), tzinfo=UTC), **fields,
    )


def add(factory, *rows):
    with factory() as session:
        session.add_all(rows)
        session.commit()


def turn_ids(factory) -> set[str]:
    with factory() as session:
        return {r.turn_id for r in session.query(TurnReview).all()}


def note_of(factory, version: int, key="agenda", kind=RULE_SKILL):
    with factory() as session:
        return session.query(RuleVersion).filter_by(rule_kind=kind, rule_key=key, version=version).one().note


async def write(content: str, key="agenda", kind=RULE_SKILL, **kwargs) -> int:
    async with rule_version_repository.agent_session() as session:
        version = await rule_version_repo.record(
            session, kind=kind, key=key, user_id=None, snapshot={"content": content}, author="maggie", **kwargs
        )
        await session.commit()
        return version


def test_the_note_counts_the_runs_without_miss_and_lists_the_misses():
    reviews = [run("t1"), run("t2"), run("t3", "miss", "Pas d'événement"), run("t4", "miss", "Pas d'événement"),
               run("t5", "miss", "Mauvais jour")]

    assert compaction_note(reviews) == "Cas couverts : 2 tours sans raté. Ratés : Pas d'événement ; Mauvais jour."
    assert compaction_note([run("t1"), run("t2")]) == "Cas couverts : 2 tours sans raté."


def test_the_note_is_added_after_a_correction_note():
    assert merge_note("Raté corrigé : x.", "Cas couverts : 1 tours sans raté.") == (
        "Raté corrigé : x. Cas couverts : 1 tours sans raté."
    )
    assert merge_note(None, "A.") == "A."


def test_no_run_leaves_the_note_as_it_is():
    assert compaction_note([]) is None


async def test_a_new_version_compacts_the_runs_of_the_old_one_and_deletes_them(db):
    await write("v1")
    add(db, run("t1"), run("t2"), run("t3", "miss", "Pas d'événement"))

    assert await write("v2") == 2

    assert note_of(db, 1) == "Cas couverts : 2 tours sans raté. Ratés : Pas d'événement."
    assert note_of(db, 2) is None
    assert turn_ids(db) == set()


async def test_the_note_follows_a_correction_note_on_the_old_version(db):
    await write("v1", note="Raté corrigé : x.")
    add(db, run("t1"))

    await write("v2")

    assert note_of(db, 1) == "Raté corrigé : x. Cas couverts : 1 tours sans raté."


async def test_no_run_leaves_the_note_of_the_old_version_as_it_is(db):
    await write("v1", note="Raté corrigé : x.")

    await write("v2")

    assert note_of(db, 1) == "Raté corrigé : x."


async def test_runs_of_another_rule_or_version_are_untouched(db):
    await write("v1")
    await write("v1", key="autre")
    add(db, run("t1"), run("t2", key="autre"), run("t3", version="2"),
        run("t4", kind=RULE_INSTRUCTION), run("t5", version="1-abc"))

    await write("v2")

    assert turn_ids(db) == {"t2", "t3", "t4", "t5"}
    assert note_of(db, 1, "autre") is None


async def test_a_write_with_no_new_version_compacts_nothing(db):
    await write("v1")
    add(db, run("t1"))

    assert await write("v1") == 1

    assert turn_ids(db) == {"t1"}
    assert note_of(db, 1) is None


async def test_a_revert_compacts_the_version_it_replaces(db):
    await write("v1")
    await write("v2")
    add(db, run("t1", version="2"), run("t2", version="1"))

    assert await write("v1 again", revert_of=1) == 3

    assert note_of(db, 2) == "Cas couverts : 1 tours sans raté."
    assert turn_ids(db) == {"t2"}


async def test_the_judge_only_sees_runs_of_active_versions_after_a_compaction(db):
    await write("v1")
    add(db, run("t1", "miss", "Ancien raté"))
    judge = EveningReview(client=None)
    turn = SimpleNamespace(release="r1")

    before = await judge._existing_runs(USER, turn, [{"kind": RULE_SKILL, "key": "agenda", "version": "1"}])
    await write("v2")
    after = await judge._existing_runs(USER, turn, [{"kind": RULE_SKILL, "key": "agenda", "version": "1"}])
    add(db, run("t2", version="2"))
    active = await judge._existing_runs(USER, turn, [{"kind": RULE_SKILL, "key": "agenda", "version": "2"}])

    assert len(before) == 1 and after == [] and len(active) == 1


async def test_a_generic_run_is_never_deleted(db):
    await write("v1")
    add(db, run("t1", kind="generic", key=None, version="r1"), run("t2"))
    with db() as session:
        session.query(TurnReview).filter_by(turn_id="t1").one().created_at = datetime(2025, 1, 1, tzinfo=UTC)
        session.commit()

    await write("v2")
    await write("v3")

    assert turn_ids(db) == {"t1"}
    with db() as session:
        assert session.query(RuleVersion).count() == 3
