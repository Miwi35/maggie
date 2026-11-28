"""The night runs once across workers (MAG-1067): one advisory lock per owner, and a cached system prompt."""

import asyncio
from unittest.mock import AsyncMock, patch

import pytest

from app.db.memory_night_repository import memory_night_repo
from app.llm.prompt_cache import EPHEMERAL
from tests.memory.conftest import _HELD, USER_A, USER_B
from tests.memory.test_night import NOW, PARIS, NightModel, keeper


@pytest.fixture(autouse=True)
def wired(chat_db, env):
    paris = AsyncMock(return_value=PARIS)
    with (
        patch("app.memory.night.resolve_user_timezone", paris),
        patch("app.memory.night.resolve_user_email", AsyncMock(return_value=None)),
        patch("app.memory.night.is_technical_account", AsyncMock(return_value=False)),
        patch("app.memory.night.record_llm_usage"),
    ):
        yield
    _HELD.clear()


async def test_two_workers_start_the_night_once(env):
    first, second = keeper(env, NightModel()), keeper(env, NightModel())
    started, release = asyncio.Event(), asyncio.Event()

    async def slow_night(*_args):
        started.set()
        await release.wait()

    with patch.object(first, "_run", side_effect=slow_night):
        holder = asyncio.create_task(first.run(USER_A, NOW, force=True))
        await started.wait()
        assert await second.run(USER_A, NOW, force=True) is None
        assert await memory_night_repo.running(USER_A) is None
        assert not await memory_night_repo.has_night(USER_A, "2026-10-14")
        release.set()
        await holder


async def test_the_lock_is_released_when_the_night_fails(env):
    night = keeper(env, NightModel())
    with patch.object(night, "_run", AsyncMock(side_effect=RuntimeError("boom"))):
        assert await night.run(USER_A, NOW, force=True) is None
    assert not _HELD

    run = await night.run(USER_A, NOW, force=True)
    assert run is not None and run.status == "done"
    assert not _HELD


async def test_two_owners_do_not_block_each_other():
    async with memory_night_repo.try_lock_night(USER_A) as a, memory_night_repo.try_lock_night(USER_B) as b:
        assert a and b
        async with memory_night_repo.try_lock_night(USER_A) as again:
            assert not again


async def test_the_night_system_prompt_is_cached(env):
    model = NightModel(carte={"resume": "x", "moments": [], "personnes": [], "evoque": []})
    night = keeper(env, model)
    await night.ask("n'a pas de carte", "Une demande.")
    system = model.requests[0]["system"]
    assert system == [{"type": "text", "text": "n'a pas de carte", "cache_control": EPHEMERAL}]
