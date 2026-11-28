"""The daily planning, scripted by the fake LLM against the simulated API (MAG-327).

« Les jours où j'ai Tom, préviens-moi 15 min avant de le déposer » is an instruction; the
planning reads it with the day's agenda and the proactions already there, and poses one
only on a custody day. Whether a real model makes that call is judged on the real model;
what this proves is the run itself — the prompt, the tools it reaches, and that a second
run the same day leaves a single proaction.
"""

from datetime import UTC, date, datetime
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch
from zoneinfo import ZoneInfo

import pytest

from app.llm.gateway import PROACTION_MAX_ITERATIONS
from app.providers.fake_llm import DEFAULT_FIXTURES_DIR, FakeAnthropicClient
from app.llm.runner import run_tool_loop
from app.llm.tools import ToolRouter
from app.native_tools import build_native_registry
from app.background.scheduler import daily_planning_prompt
from tests.fake_proaction_api import FakeProactionApi

USER = "user-1"
CUSTODY_DAY = date(2030, 11, 14)
ORDINARY_DAY = date(2030, 11, 15)
INSTRUCTION = "Les jours où j'ai Tom, préviens-moi 15 min avant de le déposer à l'école (8 h 30)."
OFFERED = [
    {"name": name, "input_schema": {}}
    for name in (
        "list_instructions",
        "get_events",
        "list_proactions",
        "schedule_proaction",
        "date_time",
        "list_trips",
        "estimate_trip",
        "set_trip",
        "cancel_proaction",
    )
]
TRIP_DAY = date(2030, 11, 14)
DENTIST_ID = "01JDENTST00000000000000000"


@pytest.fixture()
def api():
    fake = FakeProactionApi()
    fake.agenda[CUSTODY_DAY.isoformat()] = [
        {"id": "01JGARDE", "summary": "Garde Tom", "startDate": CUSTODY_DAY.isoformat(), "allDay": True}
    ]
    instruction = SimpleNamespace(to_dict=lambda: {"id": "i-1", "content": INSTRUCTION, "kind": "planning"})
    with (
        patch("app.llm.tools.mcp_client", fake),
        patch("app.instruction_tools.instruction_repo.find_by_user", AsyncMock(return_value=[instruction])),
        patch("app.llm.time_tool.resolve_user_timezone", AsyncMock(return_value=ZoneInfo("Europe/Paris"))),
    ):
        yield fake


async def plan(day: date) -> dict:
    with patch("app.runtime.loop.record_llm_usage"):
        return await run_tool_loop(
            "Tu es Maggie.\n\nTu es en mode planification autonome.",
            [{"role": "user", "content": daily_planning_prompt(day)}],
            OFFERED,
            client=FakeAnthropicClient(fixtures_dir=DEFAULT_FIXTURES_DIR),
            tool_router=ToolRouter(natives=build_native_registry()),
            user_id=USER,
            model="fake",
            source="proaction",
            max_iterations=PROACTION_MAX_ITERATIONS,
        )


def tools_called(result: dict) -> list[str]:
    return [call["name"] for call in result["tool_calls"]]


class TestTheDailyPlanning:
    async def test_it_reads_the_instructions_the_day_s_agenda_and_proactions_before_anything(self, api):
        result = await plan(ORDINARY_DAY)

        assert tools_called(result)[:3] == ["list_instructions", "get_events", "list_proactions"]
        assert ("get_events", {"from": "2030-11-15", "to": "2030-11-15"}, USER) in api.calls
        assert ("list_proactions", {"from": "2030-11-15", "to": "2030-11-15"}, USER) in api.calls

    async def test_a_custody_day_gets_the_drop_off_reminder(self, api):
        result = await plan(CUSTODY_DAY)

        assert "schedule_proaction" in tools_called(result)
        assert [(p["prompt"], p["scheduledAt"], p["status"]) for p in api.of(USER)] == [
            ("Préviens l'utilisateur qu'il dépose Tom à l'école dans 15 minutes.", "2030-11-14T08:15:00+01:00", "pending")
        ]

    async def test_an_ordinary_day_gets_none(self, api):
        result = await plan(ORDINARY_DAY)

        assert "schedule_proaction" not in tools_called(result)
        assert api.of(USER) == []
        assert result["response"] == "Rien à poser aujourd'hui."

    async def test_planning_the_same_day_again_leaves_a_single_proaction(self, api):
        await plan(CUSTODY_DAY)
        await plan(CUSTODY_DAY)

        assert len(api.of(USER)) == 1


class _Frozen(datetime):
    """`${today}` of a scenario reads the clock: a day of the simulated API's future."""

    @classmethod
    def now(cls, tz=None):
        return datetime(2030, 11, 14, 8, 0, tzinfo=UTC).astimezone(tz)


@pytest.fixture()
def trip_api(api):
    api.agenda[TRIP_DAY.isoformat()] = [
        {
            "id": DENTIST_ID,
            "summary": "Dentiste",
            "startDate": TRIP_DAY.isoformat(),
            "location": "5 allée du Sourire Fictif, 35000 Rennes",
        }
    ]
    with patch("app.providers.fake_llm.datetime", _Frozen):
        yield api


async def replan(day: date) -> dict:
    with patch("app.runtime.loop.record_llm_usage"):
        return await run_tool_loop(
            "Tu es Maggie.",
            [{"role": "user", "content": f"Replanifier les trajets du {day.isoformat()}. Raison : un événement a bougé."}],
            OFFERED,
            client=FakeAnthropicClient(fixtures_dir=DEFAULT_FIXTURES_DIR),
            tool_router=ToolRouter(natives=build_native_registry()),
            user_id=USER,
            model="fake",
            source="proaction",
            max_iterations=PROACTION_MAX_ITERATIONS,
        )


class TestTheMorningCardOfTrips:
    async def test_the_trip_is_estimated_and_kept_by_car_and_no_check_is_posted(self, trip_api):
        result = await plan(TRIP_DAY)

        assert tools_called(result)[4:] == [
            "list_trips",
            "estimate_trip",
            "set_trip",
        ]
        assert trip_api.trips[DENTIST_ID]["mode"] == "drive"
        assert trip_api.of(USER) == []

    async def test_a_day_without_a_place_to_go_posts_nothing(self, trip_api):
        trip_api.agenda[TRIP_DAY.isoformat()] = []

        result = await plan(TRIP_DAY)

        assert "set_trip" not in tools_called(result)
        assert trip_api.of(USER) == []

    async def test_the_replan_estimates_again_from_the_position_and_keeps_the_trip(self, trip_api):
        trip_api.depart_at["drive"] = "14:34"

        result = await replan(TRIP_DAY)

        assert tools_called(result) == ["list_trips", "get_events", "estimate_trip", "set_trip"]
        assert ("estimate_trip", {"eventId": DENTIST_ID, "modes": ["drive", "walk"], "origin": "position"}, USER) in trip_api.calls
        assert trip_api.trips[DENTIST_ID]["departAt"] == "2030-11-14T14:34:00+01:00"


STAY_ID = "01JSTAYGT00000000000000000"


class TestAStayInWholeDay:
    async def test_the_planning_asks_the_hour_of_arrival_instead_of_estimating(self, trip_api):
        trip_api.agenda[TRIP_DAY.isoformat()] = [
            {
                "id": STAY_ID,
                "summary": "Gîte maison de Vallet",
                "startDate": TRIP_DAY.isoformat(),
                "allDay": True,
                "location": "1 rue du Gîte, 44330 Vallet",
            }
        ]

        result = await plan(TRIP_DAY)

        assert "estimate_trip" not in tools_called(result)
        assert "set_trip" not in tools_called(result)
        [question] = trip_api.of(USER)
        assert question["summary"] == "Arrivée · Gîte maison de Vallet"
        assert STAY_ID in question["prompt"]
        assert "Vers quelle heure arrivez-vous" in question["prompt"]

    async def test_the_answer_keeps_the_trip_with_the_arrival_the_user_chose(self, trip_api):
        trip_api.agenda[TRIP_DAY.isoformat()] = [
            {"id": STAY_ID, "summary": "Gîte maison de Vallet", "startDate": TRIP_DAY.isoformat(), "allDay": True}
        ]
        history = [
            {"role": "assistant", "content": f"Vers quelle heure arrivez-vous à Vallet ? (événement {STAY_ID})"},
            {"role": "user", "content": "16 h"},
        ]

        with patch("app.runtime.loop.record_llm_usage"):
            result = await run_tool_loop(
                "Tu es Maggie.",
                history,
                OFFERED,
                client=FakeAnthropicClient(fixtures_dir=DEFAULT_FIXTURES_DIR),
                tool_router=ToolRouter(natives=build_native_registry()),
                user_id=USER,
                model="fake",
                source="chat",
                max_iterations=PROACTION_MAX_ITERATIONS,
            )

        assert tools_called(result) == ["estimate_trip", "set_trip"]
        trip = trip_api.trips[STAY_ID]
        assert trip["arriveAt"] == "2030-11-14T16:00:00+01:00"
        assert trip["originDecidedBy"] == "user"


RETURN_STAY_ID = "01JSTAYRT00000000000000000"


class TestTheReturnOfAStay:
    async def test_the_planning_asks_when_the_user_leaves_the_place(self, trip_api):
        trip_api.agenda[TRIP_DAY.isoformat()] = [
            {
                "id": RETURN_STAY_ID,
                "summary": "Gîte du Pouldu",
                "startDate": "2030-11-12",
                "endDate": "2030-11-15",
                "allDay": True,
                "location": "2 rue du Port, 29360 Clohars-Carnoët",
            }
        ]

        result = await plan(TRIP_DAY)

        assert "set_trip" not in tools_called(result)
        [question] = trip_api.of(USER)
        assert question["summary"] == "Retour · Gîte du Pouldu"
        assert RETURN_STAY_ID in question["prompt"]
        assert "À quelle heure repartez-vous" in question["prompt"]

    async def test_the_answer_keeps_the_return_with_the_hour_the_user_chose(self, trip_api):
        trip_api.agenda[TRIP_DAY.isoformat()] = [
            {"id": RETURN_STAY_ID, "summary": "Gîte du Pouldu", "startDate": "2030-11-12", "allDay": True}
        ]
        history = [
            {"role": "assistant", "content": f"À quelle heure repartez-vous de Pouldu ? (événement {RETURN_STAY_ID})"},
            {"role": "user", "content": "11 h"},
        ]

        with patch("app.runtime.loop.record_llm_usage"):
            result = await run_tool_loop(
                "Tu es Maggie.",
                history,
                OFFERED,
                client=FakeAnthropicClient(fixtures_dir=DEFAULT_FIXTURES_DIR),
                tool_router=ToolRouter(natives=build_native_registry()),
                user_id=USER,
                model="fake",
                source="chat",
                max_iterations=PROACTION_MAX_ITERATIONS,
            )

        assert tools_called(result) == ["estimate_trip", "set_trip"]
        trip = trip_api.trips[f"{RETURN_STAY_ID}:return"]
        assert trip["leg"] == "return"
        assert trip["departAt"] == "2030-11-15T11:00:00+01:00"
        assert trip["originDecidedBy"] == "user"
