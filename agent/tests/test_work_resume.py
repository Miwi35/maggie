"""A waiting work comes back at its next check, by a one-off proaction carrying its id (MAG-1083)."""

import asyncio
from datetime import UTC, datetime, timedelta
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from sqlalchemy import update

from app.background.proaction_consumer import execute_proaction
from app.background.work_runner import work_runner
from app.container import container
from app.db.work_model import Work, WorkStatus
from app.db.work_repository import work_repo
from app.domain.proactions.api import Proaction
from app.domain.work.resume import work_id_of
from app.domain.work.service import work_service
from app.llm.gateway import work_message
from tests.test_work import USER, FakeMcp, gateway, open_work, published, run_work, thread  # noqa: F401

NEXT_CHECK = "2026-12-01T09:00:00+01:00"


@pytest.fixture()
def proactions():
    scheduled = SimpleNamespace(id="p-1")
    with (
        patch("app.domain.work.service.proactions_api.schedule", AsyncMock(return_value=scheduled)) as schedule,
        patch("app.domain.work.service.proactions_api.cancel", AsyncMock()) as cancel,
    ):
        yield SimpleNamespace(schedule=schedule, cancel=cancel)


def waits(then=None):
    """A run that ends waiting for a transfer, or `then` once resumed."""

    async def loop(*_a, tool_router, **_k):
        await tool_router.call_tool(
            "update_work", {"waitingFor": "Le virement", "nextCheck": NEXT_CHECK}, user_id=USER, source="work"
        )
        return {"response": "J'attends le virement.", "tool_calls": []}

    return loop


async def waiting_work():
    work = await open_work()
    await run_work(work, gateway(), waits())
    return await work_repo.get(work.id)


def due(work, **fields) -> Proaction:
    prompt = f"[travail {work.id}] Reprendre le travail « {work.title} »."
    return Proaction.from_api(
        {"id": "p-1", "userId": USER, "prompt": prompt, "status": "running", "summary": f"Travail : {work.title}"} | fields
    )


async def test_a_work_left_waiting_schedules_one_proaction_at_its_next_check(work_db, thread, proactions):
    work = await waiting_work()

    proactions.schedule.assert_awaited_once()
    args, kwargs = proactions.schedule.await_args
    assert args[0] == USER and args[2] == work.next_check
    assert kwargs == {"summary": f"Travail : {work.title}"}
    assert (work.status, work.proaction_id) == (WorkStatus.WAITING, "p-1")
    assert published(work_db)[-1][1]["proactionId"] == "p-1"


async def test_the_resume_prompt_carries_the_work_id_and_is_read_back(work_db, thread, proactions):
    work = await waiting_work()

    prompt = proactions.schedule.await_args.args[1]
    assert prompt == f"[travail {work.id}] Reprendre le travail « {work.title} »."
    assert work_id_of(prompt) == work.id
    assert work_id_of("Rappelle-moi le plombier") is None
    assert work_id_of("Pense au [travail abc]") is None


async def test_the_due_proaction_resumes_the_work_and_says_nothing(work_db, thread, proactions):
    work = await waiting_work()
    seen = []

    async def loop(system, messages, *_a, **_k):
        seen.append(messages[-1]["content"])
        return {"response": "Le virement est arrivé.", "tool_calls": []}

    gw = MagicMock()
    gw.proaction = AsyncMock()
    with (
        patch("app.background.proaction_consumer._record", AsyncMock()) as record,
        patch("app.llm.gateway.run_tool_loop", loop),
    ):
        await _resume(work, gw, due(work))

    gw.proaction.assert_not_awaited()
    assert record.await_args.args[1] == "completed"
    assert record.await_args.kwargs == {"response": "", "delivery": "none"}
    assert "[Travail en cours · reprise]" in seen[0] and "Le virement" in seen[0]
    assert (await work_repo.get(work.id)).status is WorkStatus.DONE


async def _resume(work, gw, proaction, *, dry_run=False):
    history = AsyncMock(side_effect=lambda _u, **kw: [{"role": "user", "content": kw["pending_message"]}])
    with (
        container.override(llm_gateway=gateway()),
        patch("app.llm.gateway.build_history", history),
        patch("app.llm.gateway.client_for", AsyncMock(side_effect=lambda _u, c: c)),
        patch("app.policy.checker.client_for", AsyncMock(side_effect=lambda _u, c: c)),
        patch("app.llm.tools.mcp_client.list_tools", AsyncMock(return_value=[])),
    ):
        return await execute_proaction(gw, proaction, dry_run=dry_run)


async def test_a_dry_run_of_a_resume_proaction_runs_nothing(work_db, thread, proactions):
    work = await waiting_work()
    gw = MagicMock()
    gw.proaction = AsyncMock()
    proaction = due(work, status="pending")

    result = await _resume(work, gw, proaction, dry_run=True)

    assert result == {"status": "pending", "message": None, "toolCalls": []}
    gw.proaction.assert_not_awaited()
    assert (await work_repo.get(work.id)).status is WorkStatus.WAITING


async def test_a_resumed_work_that_still_waits_schedules_the_next_check(work_db, thread, proactions):
    work = await waiting_work()
    proactions.schedule.return_value = SimpleNamespace(id="p-2")

    with patch("app.background.proaction_consumer._record", AsyncMock()), patch("app.llm.gateway.run_tool_loop", waits()):
        await _resume(work, MagicMock(), due(work))

    again = await work_repo.get(work.id)
    assert proactions.schedule.await_count == 2
    assert (again.status, again.proaction_id) == (WorkStatus.WAITING, "p-2")
    thread.create.assert_not_awaited()


async def test_a_resumed_work_that_finishes_posts_its_report(work_db, thread, proactions):
    work = await waiting_work()

    async def loop(*_a, **_k):
        return {"response": "Le virement est arrivé.", "tool_calls": []}

    with patch("app.background.proaction_consumer._record", AsyncMock()), patch("app.llm.gateway.run_tool_loop", loop):
        await _resume(work, MagicMock(), due(work))

    assert thread.create.await_args.kwargs["content"] == "Le virement est arrivé."
    thread.notify.assert_awaited_once()


def test_a_resumed_message_says_where_the_work_stood():
    work = SimpleNamespace(title="T", request="R", done_when=None, steps=[], now="Je surveille", waiting_for="Le virement")

    message = work_message(work, resumed=True)

    assert message.startswith("[Travail en cours · reprise] T")
    assert "Je surveille" in message and "Le virement" in message
    assert work_message(work).startswith("[Travail en cours] T")


async def test_stopping_a_waiting_work_cancels_its_proaction(work_db, thread, proactions):
    work = await waiting_work()

    stopped = await work_runner.stop(work.id, USER)

    proactions.cancel.assert_awaited_once_with(USER, "p-1")
    assert stopped.status is WorkStatus.STOPPED


async def test_a_stop_goes_through_when_the_cancellation_fails(work_db, thread, proactions):
    work = await waiting_work()
    proactions.cancel.side_effect = RuntimeError("api down")

    stopped = await work_runner.stop(work.id, USER)

    assert stopped.status is WorkStatus.STOPPED


async def test_a_stopped_work_is_not_resumed(work_db, thread, proactions):
    work = await waiting_work()
    await work_runner.stop(work.id, USER)

    await work_runner.resume(work.id, USER)

    assert (await work_repo.get(work.id)).status is WorkStatus.STOPPED


async def test_shutdown_hands_a_running_work_over_to_a_proaction_in_a_minute(work_db, thread, proactions):
    work = await open_work()
    await work_service.update(work.id, waiting_for="Le virement")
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
        before = datetime.now(UTC)
        await work_runner.shutdown()

    at = proactions.schedule.await_args.args[2]
    assert timedelta(seconds=55) < at - before < timedelta(seconds=70)
    stored = await work_repo.get(work.id)
    assert (stored.status, stored.waiting_for, stored.proaction_id) == (WorkStatus.WAITING, "Le virement", "p-1")


async def test_a_stale_running_work_is_taken_up_at_startup_and_a_recent_one_is_left_alone(work_db, thread, proactions):
    stale = await open_work()
    recent = await open_work()
    old = datetime.now(UTC) - timedelta(minutes=16)
    async with work_db.session() as session:
        await session.execute(update(Work).where(Work.id == stale.id).values(updated_at=old))
        await session.commit()

    await work_runner.resume_orphans()

    assert (await work_repo.get(stale.id)).status is WorkStatus.WAITING
    assert (await work_repo.get(recent.id)).status is WorkStatus.RUNNING
    proactions.schedule.assert_awaited_once()


async def test_a_proaction_without_the_marker_runs_as_before(work_db, thread, proactions):
    work = await waiting_work()
    gw = MagicMock()
    gw.proaction = AsyncMock(return_value={"response": "", "tool_calls": []})
    proaction = Proaction.from_api({"id": "p-9", "userId": USER, "prompt": "Rappelle-moi le plombier", "status": "running"})

    with (
        patch("app.background.proaction_consumer.proactions_api") as api,
        patch("app.background.proaction_consumer.publisher") as publisher,
        patch("app.background.proaction_consumer.work_runner.resume", AsyncMock()) as resume,
    ):
        api.record = AsyncMock(return_value=proaction)
        publisher.publish = AsyncMock()
        await execute_proaction(gw, proaction)

    gw.proaction.assert_awaited_once()
    resume.assert_not_awaited()
    assert (await work_repo.get(work.id)).status is WorkStatus.WAITING
