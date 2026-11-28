"""Maggie reads the day's tasks late-first, offers one undated task, and writes only after a yes (MAG-409).

Whether a real model follows the prompt is judged on the real model; what this proves is the
run itself with the shipped scenarios: the tools it reaches and their arguments, the order of
the answer, and that the task is written once, by its own id, only on the second message.
"""

import json
from datetime import timedelta
from unittest.mock import patch

import pytest

from app.providers.fake_llm import DEFAULT_FIXTURES_DIR, FakeAnthropicClient, expand_days
from app.llm.runner import run_tool_loop
from app.llm.tool_blocks import replay
from app.llm.tools import ToolRouter
from app.native_tools import build_native_registry

USER = "user-1"
TASK_ID = "01K6ZQ8R1V3J9F0C2M4N5P6T7W"
OTHER_ID = "01K6ZQ8R1V3J9F0C2M4N5P6T7X"
OFFERED = [
    {"name": name, "input_schema": {}}
    for name in ("get_events", "get_tasks", "update_task", "add_grocery_item", "create_task")
]


class FakeTaskApi:
    def __init__(self):
        self.calls: list[tuple[str, dict]] = []

    async def ensure_connected(self) -> None:
        return None

    async def list_tools(self) -> list[dict]:
        return []

    async def call_tool(self, name: str, arguments: dict, user_id: str | None = None) -> str:
        self.calls.append((name, dict(arguments)))
        if name == "get_tasks" and arguments.get("day"):
            tasks = [{"id": OTHER_ID, "title": "Renouveler le passeport", "dueDate": "2030-11-11", "overdueDays": 2}]
        elif name == "get_tasks":
            tasks = [{"id": TASK_ID, "title": "Ranger le garage", "dueDate": None, "overdueDays": None}]
        else:
            return json.dumps({"success": True})
        return json.dumps({"tasks": tasks, "count": len(tasks)})


@pytest.fixture()
def api():
    fake = FakeTaskApi()
    with patch("app.llm.tools.mcp_client", fake):
        yield fake


async def ask(messages: list[dict]) -> dict:
    with patch("app.runtime.loop.record_llm_usage"):
        return await run_tool_loop(
            "Tu es Maggie.",
            messages,
            OFFERED,
            client=FakeAnthropicClient(fixtures_dir=DEFAULT_FIXTURES_DIR),
            tool_router=ToolRouter(natives=build_native_registry()),
            user_id=USER,
            model="fake",
            source="chat",
        )


def called(result: dict) -> list[str]:
    return [call["name"] for call in result["tool_calls"]]


class TestTheDay:
    async def test_it_reads_the_agenda_and_today_then_someday_and_writes_nothing(self, api):
        result = await ask([{"role": "user", "content": "Qu'est-ce que j'ai aujourd'hui ?"}])

        assert called(result) == ["get_events", "get_tasks", "get_tasks"]
        assert [args for name, args in api.calls if name == "get_tasks"] == [{"day": expand_days("${today}")}, {"dated": False}]
        assert "update_task" not in called(result)

    async def test_the_late_task_is_named_before_the_one_offered(self, api):
        result = await ask([{"role": "user", "content": "Qu'est-ce que j'ai aujourd'hui ?"}])

        answer = result["response"]
        assert answer.index("Renouveler le passeport") < answer.index("Ranger le garage")
        assert "en retard de 2 jours" in answer
        assert answer.count("Ranger le garage") == 1, "one task offered, not a list"


    async def test_a_refusal_line_naming_another_scenario_does_not_hijack_the_question(self, api):
        merged = "Refusé : supprimer l'événement Vidange\nQu'est-ce que j'ai aujourd'hui ?"

        result = await ask([{"role": "user", "content": merged}])

        assert called(result) == ["get_events", "get_tasks", "get_tasks"]


class TestTheYes:
    async def test_tomorrow_is_written_on_the_task_the_read_returned(self, api):
        first = await ask([{"role": "user", "content": "Qu'est-ce que j'ai aujourd'hui ?"}])
        history = [
            {"role": "user", "content": "Qu'est-ce que j'ai aujourd'hui ?"},
            *replay(first["blocks"]),
            {"role": "assistant", "content": first["response"]},
            {"role": "user", "content": "Oui, demain"},
        ]
        api.calls.clear()

        result = await ask(history)

        assert called(result) == ["update_task"]
        assert api.calls == [("update_task", {"id": TASK_ID, "dueDate": expand_days("${tomorrow}")})]
        assert "Ranger le garage" in result["response"]

    async def test_without_the_read_in_the_history_nothing_is_written(self, api):
        result = await ask([{"role": "user", "content": "Oui, demain"}])

        assert called(result) == []
        assert result["response"].startswith("[fake-llm]")


class TestRelativeDays:
    def test_today_and_tomorrow_are_paris_days(self):
        from datetime import date

        today = date.fromisoformat(expand_days("${today}"))

        assert expand_days("${tomorrow}") == (today + timedelta(days=1)).isoformat()

    def test_a_text_without_a_placeholder_is_untouched(self):
        assert expand_days("rien à changer $5") == "rien à changer $5"

    def test_next_tuesday_is_the_tuesday_of_next_week(self):
        from datetime import date

        today = date.fromisoformat(expand_days("${today}"))
        tuesday = date.fromisoformat(expand_days("${next_tuesday}"))

        assert tuesday.weekday() == 1
        assert tuesday == date.fromisoformat(expand_days("${next_monday}")) + timedelta(days=1)
        assert 2 <= (tuesday - today).days <= 8


class TestTaskReminder:
    """MAG-703: « rappelle-moi d'aller faire X » files a task due that day, never an unbacked promise."""

    async def test_the_errand_becomes_a_task_due_tomorrow_and_no_proaction(self, api):
        result = await ask(
            [{"role": "user", "content": "Ajoute jambon à la liste des courses demain et rappelle-moi d'aller faire les courses demain matin"}]
        )

        assert called(result) == ["add_grocery_item", "create_task"]
        assert ("create_task", {"title": "Faire les courses", "dueDate": expand_days("${tomorrow}")}) in api.calls
        assert "schedule_proaction" not in called(result)
        assert "tâches de demain" in result["response"]


class FakeShelfApi(FakeTaskApi):
    STORE_ID = "01K6ZQ8R1V3J9F0C2M4N5P6T7Y"
    PRODUCT_ID = "01K6ZQ8R1V3J9F0C2M4N5P6T7Z"

    async def call_tool(self, name: str, arguments: dict, user_id: str | None = None) -> str:
        self.calls.append((name, dict(arguments)))
        if name == "manage_stores":
            return json.dumps({"stores": [{"id": self.STORE_ID, "name": "Super U"}]})
        if name == "add_grocery_item":
            return json.dumps({"success": True, "itemId": OTHER_ID, "productId": self.PRODUCT_ID})
        return json.dumps({"success": True})


class TestMag714:
    async def test_the_shelf_is_set_on_the_product_after_reading_the_stores_and_without_a_question(self):
        api = FakeShelfApi()
        with patch("app.llm.tools.mcp_client", api):
            result = await ask([{"role": "user", "content": "Ajoute huile moteur, je l'achète à super U au rayon pile/voiture"}])

        assert called(result) == ["manage_stores", "add_grocery_item", "assign_product_store"]
        assert api.calls[-1] == (
            "assign_product_store",
            {"productId": api.PRODUCT_ID, "preferredStoreId": api.STORE_ID, "aisle": "pile/voiture"},
        )
        assert "?" not in result["response"]

    async def test_a_list_to_not_forget_is_a_checklist_due_the_friday_before(self, api):
        result = await ask(
            [{"role": "user", "content": "Pour mon weekend je dois ajouter une tâche de préparation avec des choses à ne pas oublier : chargeur, passeport, clés"}]
        )

        assert called(result) == ["create_task"]
        _, args = api.calls[0]
        assert args["description"].splitlines() == ["- [ ] Chargeur", "- [ ] Passeport", "- [ ] Clés"]
        assert args["dueDate"] == expand_days("${friday}")

    async def test_a_bare_done_calls_no_reminder_tool(self, api):
        result = await ask([{"role": "user", "content": "c'est fait"}])

        assert "answer_task_reminder" not in called(result)
        assert called(result) == ["get_tasks"]


class FakeScheduleApi(FakeTaskApi):
    """The pending tasks, in TaskJson's key order: id, title, then description (MAG-718)."""

    IDS = {
        "Préparation du weekend": "01K6ZQ8R1V3J9F0C2M4N5P6T80",
        "Appel au garage": "01K6ZQ8R1V3J9F0C2M4N5P6T81",
        "Dossier CAF": "01K6ZQ8R1V3J9F0C2M4N5P6T82",
    }

    async def call_tool(self, name: str, arguments: dict, user_id: str | None = None) -> str:
        self.calls.append((name, dict(arguments)))
        if name == "get_tasks":
            tasks = [{"id": task_id, "title": title, "description": None} for title, task_id in self.IDS.items()]
            return json.dumps({"tasks": tasks, "count": len(tasks)})
        return json.dumps({"success": True})


@pytest.fixture()
def schedule_api():
    fake = FakeScheduleApi()
    with patch("app.llm.tools.mcp_client", fake):
        yield fake


async def written(api: FakeScheduleApi, message: str) -> dict:
    """What `update_task` received, after the read that gave the id."""
    result = await ask([{"role": "user", "content": message}])

    assert called(result) == ["get_tasks", "update_task"]
    return api.calls[-1][1]


class TestScheduledOrDue:
    """MAG-718: the day he plans to do it is the programmation, « au plus tard » the deadline."""

    async def test_friday_evening_schedules_the_task_on_the_evening(self, schedule_api):
        args = await written(schedule_api, "Mets la préparation du weekend vendredi soir")

        assert args == {
            "id": schedule_api.IDS["Préparation du weekend"],
            "scheduledDate": expand_days("${friday}"),
            "scheduledMoment": "evening",
        }

    async def test_friday_at_six_schedules_the_time_and_leaves_the_default_reminder(self, schedule_api):
        args = await written(schedule_api, "Mets l'appel au garage vendredi à 18 h")

        assert args == {
            "id": schedule_api.IDS["Appel au garage"],
            "scheduledDate": expand_days("${friday}"),
            "scheduledMoment": "time",
            "scheduledTime": "18:00",
        }

    async def test_at_the_latest_sets_the_deadline_and_no_programmation(self, schedule_api):
        args = await written(schedule_api, "Le dossier CAF, c'est pour vendredi au plus tard")

        assert args == {"id": schedule_api.IDS["Dossier CAF"], "dueDate": expand_days("${friday}")}


class TestTimedTask:
    """MAG-766: « médite 20 minutes ce soir » is done with a timer, for those 20 minutes."""

    async def test_meditating_20_minutes_tonight_creates_a_timed_task_on_the_evening(self, api):
        result = await ask([{"role": "user", "content": "Médite 20 minutes ce soir"}])

        assert called(result) == ["create_task"]
        _, args = api.calls[0]
        assert args["timed"] is True
        assert args["estimatedMinutes"] == 20
        assert args == {
            "title": "Méditer",
            "estimatedMinutes": 20,
            "timed": True,
            "scheduledDate": expand_days("${today}"),
            "scheduledMoment": "evening",
        }
        assert "au minuteur" in result["response"]


class TestRecurringTask:
    """MAG-870: « un mardi sur deux » is ONE task carrying the rule, from the Tuesday of next week."""

    async def test_every_other_tuesday_creates_one_recurring_task_on_next_tuesday(self, api):
        result = await ask([{"role": "user", "content": "Rappelle-moi un mardi sur deux de sortir la poubelle jaune"}])

        assert called(result) == ["create_task"]
        assert api.calls == [
            (
                "create_task",
                {
                    "title": "Sortir la poubelle jaune",
                    "scheduledDate": expand_days("${next_tuesday}"),
                    "rrule": "FREQ=WEEKLY;INTERVAL=2;BYDAY=TU",
                },
            )
        ]
        assert "un mardi sur deux" in result["response"]
