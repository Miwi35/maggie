"""The activity journal (MAG-1084): `GET /activity` lists every turn — message, proaction, planning, night — with what
authorized it and what it cost, by model and in euros."""

import json
from datetime import UTC, datetime, timedelta
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.api.routes import router
from app.auth import get_current_user_id
from app.config import settings
from app.db.journal_model import JournalRun
from app.db.journal_repository import journal_repo
from app.metrics import cost_usd

SONNET = "claude-sonnet-4-5-20250929"
HAIKU = "claude-haiku-4-5-20251001"
OWNER_MESSAGE_ID = "01JMSGOWNER000000000000000"
OWNER_SAYS = "Rappelle-moi demain à 9 h d'appeler le garage pour la révision de la voiture, merci."
INSTRUCTION = {"id": "ins-1", "content": "Tous les matins à 7 h, fais-moi le digest de ma journée.", "kind": "planning"}
OTHER_INSTRUCTION = {"id": "ins-2", "content": "Le vendredi, rappelle-moi les courses.", "kind": "planning"}
PLANNED_ID = "01JDIGEST00000000000000000"
FROM_CHAT_ID = "01JGARAGE00000000000000000"


def _usage(model: str, input_tokens: int, output_tokens: int, cache_read: int = 0) -> dict:
    return {
        "input": input_tokens,
        "output": output_tokens,
        "cacheRead": cache_read,
        "cacheWrite": 0,
        "costUsd": cost_usd(model, input_tokens, output_tokens, cache_read),
    }


def _scheduled(proaction_id: str, summary: str, at: str) -> dict:
    return {
        "name": "schedule_proaction",
        "input": {"prompt": summary, "scheduled_at": at, "summary": summary},
        "result": json.dumps({"proaction": {"id": proaction_id, "summary": summary, "scheduledAt": at}}),
    }


def _planning_result(instructions: list[dict], scheduled: list[tuple[str, str]]) -> dict:
    return {
        "response": "C'est posé.",
        "tool_calls": [
            {"name": "list_instructions", "input": {}, "result": json.dumps(instructions)},
            *[_scheduled(pid, summary, "2026-11-30T07:00:00+01:00") for pid, summary in scheduled],
        ],
        "usage": {"input_tokens": 1000, "output_tokens": 100},
        "model": SONNET,
        "usage_by_model": {SONNET: _usage(SONNET, 1000, 100)},
    }


def _client(user_id: str | None = "user-1") -> TestClient:
    app = FastAPI()
    app.include_router(router)
    if user_id is not None:
        app.dependency_overrides[get_current_user_id] = lambda: user_id
    return TestClient(app)


@pytest.fixture
def owner_messages():
    """The owner's messages, as the message repository answers them for the lines' ids."""
    kept = {OWNER_MESSAGE_ID: SimpleNamespace(id=OWNER_MESSAGE_ID, content=OWNER_SAYS)}

    async def find_by_ids(user_id, ids):
        return {mid: kept[mid] for mid in ids if mid in kept and user_id == "user-1"}

    with patch("app.api.activity_routes.message_repo.find_by_ids", AsyncMock(side_effect=find_by_ids)) as found:
        yield found


def _ago(minutes: int) -> datetime:
    return datetime.now(UTC) - timedelta(minutes=minutes)


async def _chat(minutes: int = 10, *, calls: list[dict] | None = None, usage_by_model: dict | None = None):
    return await journal_repo.record_chat(
        "user-1",
        OWNER_MESSAGE_ID,
        "2026-11-30",
        _ago(minutes),
        1500,
        calls=calls or [],
        response="C'est noté, je te le rappelle demain à 9 h. Bonne soirée !",
        usage={"input_tokens": 100, "output_tokens": 10},
        model=SONNET,
        usage_by_model=usage_by_model if usage_by_model is not None else {SONNET: _usage(SONNET, 100, 10)},
    )


async def _proaction(proaction_id: str, summary: str, minutes: int = 5):
    return await journal_repo.record_proaction(
        "user-1",
        proaction_id,
        "Fais-le.",
        summary,
        "2026-11-30",
        _ago(minutes),
        800,
        result={"response": "Voilà.", "tool_calls": [], "usage_by_model": {HAIKU: _usage(HAIKU, 200, 20)}},
    )


async def _night(minutes: int = 120, day: str = "2026-11-30"):
    return await journal_repo.record_night(
        "user-1", day, _ago(minutes), 60_000, "entretien nocturne : 2 fiche(s) écrite(s)", {SONNET: _usage(SONNET, 5000, 500)}
    )


def _entries(days: int = 7) -> list[dict]:
    return _client().get(f"/activity?days={days}").json()["entries"]


class TestTheLines:
    async def test_every_kind_of_turn_is_a_line_with_its_trigger(self, journal_db, owner_messages):
        await journal_repo.record_planning("user-1", "2026-11-30", _ago(60), 2000, result=_planning_result([], []))
        await _night(minutes=50)
        await _chat(minutes=20)
        await _proaction(PLANNED_ID, "Digest du matin", minutes=10)

        entries = _entries()

        assert [(e["kind"], e["trigger"]) for e in entries] == [
            ("proaction", "proaction"),
            ("chat", "message"),
            ("night", "night"),
            ("planning", "planning"),
        ], "newest first"
        night = entries[2]
        assert night["what"] == "entretien nocturne : 2 fiche(s) écrite(s)"
        assert night["authorizedBy"] == {"kind": "night"}
        assert night["durationMs"] == 60_000
        assert entries[0]["what"] == "Digest du matin"

    async def test_a_chat_line_is_authorized_by_the_owner_message(self, journal_db, owner_messages):
        await _chat()

        [line] = _entries()

        assert line["authorizedBy"] == {"kind": "owner_message", "text": OWNER_SAYS[:59] + "…"}
        assert len(line["authorizedBy"]["text"]) == 60
        assert line["what"] == "C'est noté, je te le rappelle demain à 9 h."

    async def test_a_proaction_line_is_authorized_by_the_instruction_of_its_planning(self, journal_db, owner_messages):
        await journal_repo.record_planning(
            "user-1", "2026-11-30", _ago(60), 0, result=_planning_result([INSTRUCTION], [(PLANNED_ID, "Digest")])
        )
        await journal_repo.record_planning(
            "user-1",
            "2026-11-30",
            _ago(50),
            0,
            result=_planning_result([INSTRUCTION, OTHER_INSTRUCTION], [("01JCOURSES0000000000000000", "Courses")]),
        )
        await _proaction(PLANNED_ID, "Digest", minutes=20)
        await _proaction("01JCOURSES0000000000000000", "Courses", minutes=10)
        await _proaction("01JUNKNOWN0000000000000000", "Venue d'ailleurs", minutes=5)

        unknown, courses, digest = (e for e in _entries() if e["kind"] == "proaction")

        assert digest["authorizedBy"] == {"kind": "instruction", "text": INSTRUCTION["content"]}
        assert courses["authorizedBy"] == {"kind": "instructions", "count": 2}
        assert unknown["authorizedBy"] == {"kind": "none"}

    async def test_a_proaction_scheduled_from_the_chat_is_authorized_by_that_message(self, journal_db, owner_messages):
        await _chat(minutes=30, calls=[_scheduled(FROM_CHAT_ID, "Appeler le garage", "2026-12-01T09:00:00+01:00")])
        await _proaction(FROM_CHAT_ID, "Appeler le garage", minutes=5)

        proaction, chat = _entries()

        assert proaction["authorizedBy"] == {"kind": "owner_message", "text": OWNER_SAYS[:59] + "…"}
        assert chat["calls"] == [{"name": "schedule_proaction", "count": 1, "error": None}]

    async def test_a_planning_line_counts_its_instructions_and_lists_what_it_scheduled(self, journal_db, owner_messages):
        await journal_repo.record_planning(
            "user-1",
            "2026-11-30",
            _ago(5),
            0,
            result=_planning_result([INSTRUCTION, OTHER_INSTRUCTION], [(PLANNED_ID, "Digest"), (FROM_CHAT_ID, "Garage")]),
        )

        [line] = _entries()

        assert line["what"] == "2 proactions programmées"
        assert line["authorizedBy"] == {"kind": "instructions", "count": 2}
        assert line["instructions"] == 2
        assert line["scheduled"] == [
            {"summary": "Digest", "scheduledAt": "2026-11-30T07:00:00+01:00"},
            {"summary": "Garage", "scheduledAt": "2026-11-30T07:00:00+01:00"},
        ]

    async def test_calls_are_grouped_by_name_in_order(self, journal_db, owner_messages):
        calls = [
            {"name": "get_events", "input": {}, "result": "{}"},
            {"name": "get_weather", "input": {}, "result": json.dumps({"error": "météo indisponible"})},
            {"name": "get_events", "input": {}, "result": "{}"},
            {"name": "get_weather", "input": {}, "result": "{}"},
        ]
        await _chat(calls=calls)

        [line] = _entries()

        assert line["calls"] == [
            {"name": "get_events", "count": 2, "error": None},
            {"name": "get_weather", "count": 2, "error": "météo indisponible"},
        ]


class TestTheCost:
    async def test_cost_is_split_by_model_in_euros(self, journal_db, owner_messages, monkeypatch):
        monkeypatch.setattr(settings, "llm_eur_per_usd", 0.9)
        await _chat(usage_by_model={SONNET: _usage(SONNET, 1000, 200, cache_read=4000), HAIKU: _usage(HAIKU, 500, 50)})

        [line] = _entries()

        sonnet, haiku = line["models"]
        assert (sonnet["model"], sonnet["label"], sonnet["tokens"]) == (SONNET, "Sonnet", 5200)
        assert (haiku["model"], haiku["label"], haiku["tokens"]) == (HAIKU, "Haiku", 550)
        assert sonnet["costEur"] == pytest.approx(cost_usd(SONNET, 1000, 200, 4000) * 0.9)
        assert haiku["costEur"] == pytest.approx(cost_usd(HAIKU, 500, 50) * 0.9)
        assert line["costEur"] == pytest.approx(sonnet["costEur"] + haiku["costEur"])
        assert line["tokens"] == 5750

    async def test_day_totals_sum_turns_tokens_and_cost(self, journal_db, owner_messages):
        await _chat(minutes=30)
        await _proaction(PLANNED_ID, "Digest", minutes=10)
        await _night(minutes=60 * 24 * 2, day="2026-11-28")

        body = _client().get("/activity").json()

        today = [e for e in body["entries"] if e["day"] == "2026-11-30"]
        assert body["days"] == [
            {
                "day": "2026-11-30",
                "turns": 2,
                "tokens": sum(e["tokens"] for e in today),
                "costEur": pytest.approx(sum(e["costEur"] for e in today)),
            },
            {"day": "2026-11-28", "turns": 1, "tokens": 5500, "costEur": pytest.approx(body["entries"][-1]["costEur"])},
        ]

    async def test_a_line_kept_before_usage_by_model_has_one_model(self, journal_db, owner_messages):
        await journal_repo._store(
            JournalRun(
                user_id="user-1",
                kind="proaction",
                status="completed",
                day="2026-11-30",
                started_at=_ago(5),
                proaction_id=PLANNED_ID,
                summary="Digest",
                input_tokens=1000,
                output_tokens=100,
                model=SONNET,
            )
        )

        [line] = _entries()

        assert line["models"] == [
            {"model": SONNET, "label": "Sonnet", "tokens": 1100, "costEur": pytest.approx(cost_usd(SONNET, 1000, 100) * settings.llm_eur_per_usd)}
        ]
        assert line["costEur"] > 0


class TestWhoMayRead:
    async def test_another_users_lines_are_never_listed(self, journal_db, owner_messages):
        await _chat()

        assert _client("user-2").get("/activity").json() == {"days": [], "entries": []}

    @pytest.mark.parametrize("days", [0, 367])
    def test_days_out_of_range_is_422(self, days):
        assert _client().get(f"/activity?days={days}").status_code == 422

    def test_unauthenticated_is_401(self):
        assert _client(None).get("/activity").status_code == 401
