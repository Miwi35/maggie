"""A work in progress (MAG-1081): Maggie opens it in a chat turn, runs it in the background, reports in the thread.

Real queries on an in-memory database (the `work_db` fixture), the model faked, Mercure asserted.
"""

import asyncio
import json
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from app.background.work_runner import work_runner
from app.container import container
from app.db.work_model import WorkStatus
from app.db.work_repository import work_repo
from app.domain.work.service import work_service
from app.domain.work.tools import current_work, handle_start_work, handle_update_work
from app.llm.gateway import TASK_PREAMBLE, LLMGateway
from app.llm.runner import run_tool_loop
from app.llm.streaming import answer_message_id
from app.llm.tools import ToolRouter
from app.llm.turns import turn_runner
from app.native_tools import build_native_registry
from app.policy.checker import OwnerWords
from app.policy.engine import Mode, policy_engine
from app.policy.origin import OWNER_MESSAGE, OriginToolRouter, owner_message_origin
from app.providers.fake_llm import DEFAULT_FIXTURES_DIR, FakeAnthropicClient
from app.runtime.system_prompt import SystemPrompt
from app.runtime.tools.registry import ToolCallContext
from tests.prompt_helpers import stub_system_prompt
from tests.test_system_prompt import FakeSources, _cached

USER = "user-1"
MESSAGE = "m-1"
REQUEST = "Prépare les repas de la semaine prochaine, fais la liste de courses et dis-moi où c'est le moins cher."
START = {
    "title": "Repas et courses de la semaine",
    "request": "Préparer les repas, faire la liste et trouver le magasin le moins cher.",
    "doneWhen": "Menus, liste et magasin prêts.",
    "steps": ["Menus", "Liste", "Magasins"],
}


def chat_ctx(**overrides) -> ToolCallContext:
    options = {"user_id": USER, "source": "chat_stream", "context_id": "ctx-1", "origin": owner_message_origin(MESSAGE)}
    return ToolCallContext(**{**options, **overrides})


async def open_work(**fields):
    return await work_service.create(
        USER, title="Repas et courses de la semaine", request="La demande", message_id=MESSAGE, context_id="ctx-1",
        steps=[{"label": "Menus", "done": False}], **fields,
    )


def published(work_db) -> list[tuple[str, dict]]:
    return [call.args for call in work_db.published.await_args_list]


class FakeMcp:
    def __init__(self):
        self.calls: list[tuple[str, dict]] = []

    async def list_tools(self) -> list[dict]:
        return []

    async def call_tool(self, name: str, arguments: dict, user_id: str | None = None) -> str:
        self.calls.append((name, dict(arguments)))
        return json.dumps({"success": True})


@pytest.fixture()
def thread():
    """What the runner leaves in the thread: the stored message and its `message` notification."""
    create = AsyncMock(side_effect=lambda **kw: SimpleNamespace(id="a-1", content=kw["content"]))
    with (
        patch("app.background.work_runner.message_service.create", create),
        patch("app.background.work_runner.notify_message", AsyncMock()) as notify,
    ):
        yield SimpleNamespace(create=create, notify=notify)


def gateway(*, router=None, client=None, system=None) -> LLMGateway:
    return LLMGateway(
        client=client or MagicMock(),
        tool_router=router or ToolRouter(natives=build_native_registry()),
        system_prompt=system or stub_system_prompt([{"type": "text", "text": "Tu es Maggie." + TASK_PREAMBLE}]),
    )


async def run_work(work, gw: LLMGateway, loop):
    """Runs the work through the real runner and gateway, `loop` standing in for the tool loop."""
    history = AsyncMock(side_effect=lambda _u, **kw: [{"role": "user", "content": kw["pending_message"]}])
    with (
        container.override(llm_gateway=gw),
        patch("app.llm.gateway.build_history", history),
        patch("app.llm.gateway.client_for", AsyncMock(side_effect=lambda _u, c: c)),
        patch("app.policy.checker.client_for", AsyncMock(side_effect=lambda _u, c: c)),
        patch("app.llm.tools.mcp_client.list_tools", AsyncMock(return_value=[])),
        patch("app.llm.gateway.run_tool_loop", loop),
    ):
        work_runner.start(work)
        await work_runner.idle()


# --- start_work, update_work ---


async def test_start_work_stores_a_running_work_and_publishes_it(work_db):
    launched = []

    answer = json.loads(await handle_start_work(START, chat_ctx(), launch=launched.append))

    work = await work_repo.get(answer["workId"])
    assert answer["ok"] is True and [w.id for w in launched] == [work.id]
    assert work.status is WorkStatus.RUNNING
    assert (work.message_id, work.context_id) == (MESSAGE, "ctx-1")
    assert work.steps == [{"label": s, "done": False} for s in START["steps"]]
    ((topic, payload),) = published(work_db)
    assert topic == f"/work/{USER}"
    assert payload["status"] == "running" and payload["title"] == START["title"]
    assert payload["answerMessageId"] == answer_message_id(MESSAGE)
    assert payload["proactionId"] is None and payload["question"] is None


async def test_start_work_is_refused_inside_a_work(work_db):
    token = current_work.set("w-1")
    try:
        answer = json.loads(await handle_start_work(START, chat_ctx(), launch=AsyncMock()))
    finally:
        current_work.reset(token)

    assert "error" in answer
    assert await work_repo.find_active(USER) == []


@pytest.mark.parametrize("source", ["proaction", "subagent:researcher", "a2a", "work", "planning"])
def test_start_work_outside_a_chat_turn_is_denied_by_the_policy(source):
    assert policy_engine.evaluate("start_work", dict(START), source) is Mode.DENY


@pytest.mark.parametrize("source", ["chat", "chat_stream"])
def test_start_work_in_a_chat_turn_is_allowed(source):
    assert policy_engine.evaluate("start_work", dict(START), source) is Mode.ALLOW


async def test_update_work_replaces_now_and_steps_and_publishes(work_db):
    work = await open_work()
    work_db.published.reset_mock()
    steps = [{"label": "Menus", "done": True}, {"label": "Liste", "done": False}]

    token = current_work.set(work.id)
    try:
        answer = json.loads(
            await handle_update_work(
                {"now": "Je compare les trois magasins", "steps": steps, "waitingFor": "Le virement",
                 "nextCheck": "2026-12-01T09:00:00"},
                chat_ctx(source="work"),
            )
        )
        refused = json.loads(await handle_update_work({"nextCheck": "demain"}, chat_ctx(source="work")))
    finally:
        current_work.reset(token)

    assert answer["ok"] is True
    stored = await work_repo.get(work.id)
    assert stored.now == "Je compare les trois magasins" and stored.steps == steps
    assert stored.waiting_for == "Le virement" and stored.next_check is not None
    ((topic, payload),) = published(work_db)
    assert topic == f"/work/{USER}" and payload["now"] == "Je compare les trois magasins" and payload["steps"] == steps
    assert refused["error"] == "invalid_input" and refused["fields"][0]["field"] == "nextCheck"


async def test_update_work_outside_a_work_is_refused(work_db):
    work = await open_work()

    answer = json.loads(await handle_update_work({"now": "x"}, chat_ctx()))

    assert "error" in answer
    assert (await work_repo.get(work.id)).now is None


async def test_the_work_tools_are_never_read_by_the_checker():
    from app.policy.checker import needs_check

    assert not needs_check("start_work", START) and not needs_check("update_work", {"now": "x"})


# --- the run ---


async def test_the_work_run_shares_the_chat_cached_prefix_and_tools(work_db):
    seen: dict[str, dict] = {}

    async def loop(system, messages, tools, *, call_type, **kwargs):
        seen[call_type] = {"system": system, "tools": tools, "messages": list(messages), **kwargs}
        return {"response": "", "tool_calls": []}

    gw = gateway(system=SystemPrompt(FakeSources()))
    work = await open_work()
    with (
        patch("app.llm.gateway.run_tool_loop", loop),
        patch("app.llm.gateway.build_history", AsyncMock(return_value=[{"role": "user", "content": "x"}])),
        patch("app.llm.gateway.client_for", AsyncMock(side_effect=lambda _u, c: c)),
        patch("app.llm.tools.mcp_client", FakeMcp()),
    ):
        await gw.chat(REQUEST, USER)
        await gw.work(work)

    chat, run = seen["chat"], seen["work"]
    assert _cached(run["system"]) == _cached(chat["system"])
    assert run["tools"] == chat["tools"]
    assert {t["name"] for t in run["tools"]} >= {"start_work", "update_work", "ask_owner"}
    assert "Tu travailles en tâche de fond" in run["system"][-1]["text"]
    assert (run["model"], run["effort"]) == (chat["model"], chat["effort"])
    assert run["source"] == "work" and run["max_iterations"] == 20


async def test_a_finished_work_posts_its_report_as_a_message_and_notifies(work_db, thread):
    work = await open_work()
    ui_blocks = [{"type": "task", "id": "t-1"}]

    async def loop(*_a, **_k):
        return {"response": "Menus et liste prêts.", "tool_calls": [], "blocks": [{"b": 1}], "ui_blocks": ui_blocks}

    await run_work(work, gateway(), loop)

    stored = await work_repo.get(work.id)
    assert stored.status is WorkStatus.DONE and stored.report == "Menus et liste prêts." and stored.finished_at
    kwargs = thread.create.await_args.kwargs
    assert (kwargs["role"], kwargs["content"], kwargs["context_id"]) == ("assistant", "Menus et liste prêts.", "ctx-1")
    assert kwargs["ui_blocks"] == ui_blocks
    thread.notify.assert_awaited_once()
    assert published(work_db)[-1][1]["status"] == "done"


async def test_a_work_left_waiting_posts_nothing(work_db, thread):
    work = await open_work()

    async def loop(*_a, tool_router, **_k):
        await tool_router.call_tool(
            "update_work", {"waitingFor": "Le virement", "nextCheck": "2026-12-01T09:00:00+01:00"},
            user_id=USER, source="work",
        )
        return {"response": "J'attends le virement.", "tool_calls": []}

    await run_work(work, gateway(), loop)

    stored = await work_repo.get(work.id)
    assert stored.status is WorkStatus.WAITING and stored.finished_at is None
    thread.create.assert_not_awaited()
    thread.notify.assert_not_awaited()
    assert published(work_db)[-1][1]["status"] == "waiting"


async def test_a_question_asked_by_the_work_interrupts_and_is_kept_on_it(work_db, thread):
    work = await open_work()
    question = {"text": "Quel magasin préférez-vous ?", "options": ["Leclerc", "Lidl"]}

    async def loop(*_a, tool_router, **_k):
        result = await tool_router.call_tool("ask_owner", question, user_id=USER, source="work")
        return {"response": question["text"], "tool_calls": [{"name": "ask_owner", "input": question, "result": result}]}

    with patch("app.llm.questions.notify_question", AsyncMock()) as interrupt:
        await run_work(work, gateway(), loop)

    interrupt.assert_awaited_once()
    stored = await work_repo.get(work.id)
    assert stored.question == "Quel magasin préférez-vous ?"
    assert published(work_db)[-1][1]["question"] == "Quel magasin préférez-vous ?"
    thread.notify.assert_not_awaited()


async def test_a_write_of_the_work_the_owner_did_not_ask_for_is_held(work_db, pending_db, thread):
    work = await open_work()
    mcp = FakeMcp()
    checker = AsyncMock(
        return_value=SimpleNamespace(
            content=[SimpleNamespace(text=json.dumps({"authorized": False}))],
            usage=SimpleNamespace(input_tokens=1, output_tokens=1),
        )
    )
    owner = OwnerWords(OWNER_MESSAGE, MESSAGE, REQUEST)
    answers = []

    async def loop(*_a, tool_router, **_k):
        answers.append(await tool_router.call_tool("delete_event", {"eventId": "e-1"}, user_id=USER, source="work"))
        answers.append(await tool_router.call_tool("add_grocery_item", {"label": "Lait"}, user_id=USER, source="work"))
        return {"response": "J'attends votre accord.", "tool_calls": []}

    with (
        patch("app.llm.tools.mcp_client", mcp),
        patch("app.policy.checker.origin_words", AsyncMock(return_value=[owner])) as origin,
        patch("app.policy.checker.planning_words", AsyncMock(return_value=[])),
    ):
        await run_work(work, gateway(client=MagicMock(messages=MagicMock(create=checker))), loop)

    assert [json.loads(a)["status"] for a in answers] == ["pending_approval", "pending_approval"]
    assert mcp.calls == []
    assert origin.await_args.args[0] == owner_message_origin(MESSAGE)
    sent = json.loads(checker.await_args.kwargs["messages"][0]["content"])
    assert sent["mots_du_proprietaire"][0]["texte"] == REQUEST
    assert pending_db.published.await_count == 2


async def test_stop_cancels_the_run_and_its_delegation(work_db, thread):
    work = await open_work()
    started, cancelled = asyncio.Event(), []

    async def slow_delegate(arguments: dict, ctx) -> str:
        started.set()
        try:
            await asyncio.sleep(60)
        except asyncio.CancelledError:
            cancelled.append(arguments["agent"])
            raise
        return "{}"

    router = ToolRouter(natives=build_native_registry().with_handler("delegate", slow_delegate))

    async def loop(*_a, tool_router, **_k):
        await tool_router.call_tool("delegate", {"agent": "researcher", "task": "x"}, user_id=USER, source="work")
        return {"response": "fini", "tool_calls": []}

    history = AsyncMock(return_value=[{"role": "user", "content": "x"}])
    with (
        container.override(llm_gateway=gateway(router=router)),
        patch("app.llm.gateway.run_tool_loop", loop),
        patch("app.llm.gateway.build_history", history),
        patch("app.llm.gateway.client_for", AsyncMock(side_effect=lambda _u, c: c)),
        patch("app.llm.tools.mcp_client", FakeMcp()),
    ):
        work_runner.start(work)
        await asyncio.wait_for(started.wait(), 1)
        stopped = await work_runner.stop(work.id, USER)
        await work_runner.idle()

    assert cancelled == ["researcher"]
    assert stopped.status is WorkStatus.STOPPED
    assert (await work_repo.get(work.id)).status is WorkStatus.STOPPED
    assert published(work_db)[-1][1]["status"] == "stopped"
    thread.create.assert_not_awaited()


async def test_shutdown_cancels_the_runs_and_leaves_them_running(work_db, thread):
    work = await open_work()
    started = asyncio.Event()

    async def loop(*_a, **_k):
        started.set()
        await asyncio.sleep(60)

    with (
        container.override(llm_gateway=gateway()),
        patch("app.llm.gateway.run_tool_loop", loop),
        patch("app.llm.gateway.build_history", AsyncMock(return_value=[])),
        patch("app.llm.gateway.client_for", AsyncMock(side_effect=lambda _u, c: c)),
        patch("app.llm.tools.mcp_client", FakeMcp()),
    ):
        work_runner.start(work)
        await asyncio.wait_for(started.wait(), 1)
        await work_runner.shutdown()

    assert (await work_repo.get(work.id)).status is WorkStatus.RUNNING


# --- the fake-model scenarios ---


async def test_a_complex_request_ends_the_chat_turn_before_the_work(work_db, thread):
    order: list[str] = []
    fake = FakeAnthropicClient(fixtures_dir=DEFAULT_FIXTURES_DIR)
    router = ToolRouter(natives=build_native_registry())
    thread.create.side_effect = lambda **kw: order.append("report") or SimpleNamespace(id="a-1", content=kw["content"])
    answer: dict = {}

    async def chat_turn():
        answer.update(
            await run_tool_loop(
                "Tu es Maggie.",
                [{"role": "user", "content": REQUEST}],
                await router.get_tool_definitions(),
                client=fake,
                tool_router=OriginToolRouter(router, owner_message_origin(MESSAGE)),
                user_id=USER,
                model="fake",
                source="chat_stream",
                context_id="ctx-1",
            )
        )
        # The turn is still busy once the work is launched (storing its answer): the run must wait for it.
        await asyncio.sleep(0.05)
        order.append("turn ended")

    # The run `start_work` launches reads `container.llm_gateway`: Maggie on the same fake model.
    history = AsyncMock(side_effect=lambda _u, **kw: [{"role": "user", "content": kw["pending_message"]}])
    with (
        container.override(llm_gateway=gateway(router=router, client=fake)),
        patch("app.llm.gateway.build_history", history),
        patch("app.llm.gateway.client_for", AsyncMock(side_effect=lambda _u, c: c)),
        patch("app.llm.tools.mcp_client", FakeMcp()),
        patch("app.runtime.loop.record_llm_usage"),
    ):
        task = asyncio.create_task(chat_turn())
        turn_runner._tasks[MESSAGE] = task
        try:
            await task
        finally:
            turn_runner._tasks.pop(MESSAGE, None)
        await work_runner.idle()

    assert answer["response"] == "Je m'en occupe, monsieur. Je reviens vers vous quand c'est prêt."
    assert order == ["turn ended", "report"]
    (work,) = await work_repo.find_finished(USER)
    assert work.title == "Repas et courses de la semaine" and work.status is WorkStatus.DONE
    assert work.report.startswith("Menus et liste prêts")
    assert work.now == "Je compare les trois magasins"
    assert [s["done"] for s in work.steps] == [True, True, False, False]


async def test_a_small_request_opens_no_work(work_db):
    router = ToolRouter(natives=build_native_registry())
    mcp = FakeMcp()
    with patch("app.llm.tools.mcp_client", mcp), patch("app.runtime.loop.record_llm_usage"):
        await run_tool_loop(
            "Tu es Maggie.",
            [{"role": "user", "content": "Qu'est-ce qu'il y a sur ma liste de courses ?"}],
            await router.get_tool_definitions(),
            client=FakeAnthropicClient(fixtures_dir=DEFAULT_FIXTURES_DIR),
            tool_router=OriginToolRouter(router, owner_message_origin(MESSAGE)),
            user_id=USER,
            model="fake",
            source="chat_stream",
        )

    assert [name for name, _ in mcp.calls] == ["get_grocery_list"]
    assert await work_repo.find_active(USER) == []
    work_db.published.assert_not_awaited()


async def test_a_run_that_runs_out_of_iterations_fails_and_posts_nothing(work_db, thread):
    from app.llm.runner import ITERATION_LIMIT_MESSAGE

    work = await open_work()

    async def loop(*_a, **_k):
        return {"response": ITERATION_LIMIT_MESSAGE, "tool_calls": []}

    await run_work(work, gateway(), loop)

    assert (await work_repo.get(work.id)).status is WorkStatus.FAILED
    thread.create.assert_not_awaited()
