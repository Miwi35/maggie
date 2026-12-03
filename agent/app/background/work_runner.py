"""The works in progress run here, in the background of the process that opened them (MAG-1081).

A run is Maggie herself on the chat's prefix (`LLMGateway.work`). It ends `waiting` when she set what she waits
for and when she looks again, `done` otherwise — its final text is then the report, posted in the thread as a
message. A stop cancels the run and everything it launched, delegations included.
"""

import asyncio
import logging
from datetime import UTC, datetime, timedelta

from app.background.message_notification import notify_message
from app.container import container
from app.db.work_model import ACTIVE, Work, WorkStatus
from app.db.work_repository import work_repo
from app.domain.conversation.service import message_service
from app.domain.work.service import work_service
from app.domain.work.tools import current_work
from app.error_tracking import capture_error
from app.llm.questions import asked_question
from app.llm.runner import ITERATION_LIMIT_MESSAGE
from app.llm.turns import turn_runner

logger = logging.getLogger(__name__)

# How long a stop waits for the run it cancels to wind down.
STOP_WAIT_SECONDS = 15
# How long a run waits for the chat turn that opened it: the report comes after « je m'en occupe ».
TURN_WAIT_SECONDS = 300
# A shutdown hands its runs over to a proaction this far ahead; a run silent for STALE_AFTER lost its process.
HANDOVER_DELAY = timedelta(minutes=1)
STALE_AFTER = timedelta(minutes=15)


class WorkRunner:
    def __init__(self) -> None:
        # Held: the event loop keeps only a weak reference to a running task.
        self._tasks: dict[str, asyncio.Task] = {}

    def start(self, work: Work) -> None:
        self._spawn(work)

    def _spawn(self, work: Work, *, resumed: bool = False) -> asyncio.Task:
        task = asyncio.create_task(self._run(work, resumed=resumed))
        self._tasks[work.id] = task
        task.add_done_callback(lambda _: self._tasks.pop(work.id, None))
        return task

    async def resume(self, work_id: str, user_id: str) -> None:
        """Take a work up again when its proaction falls due, and wait for the run to end (MAG-1083).

        Only a `waiting` work: one stopped since, or already running here, is left alone. `next_check` is
        cleared, so that only a new wait sets it again.
        """
        work = await work_repo.get_for_user(user_id, work_id)
        if work is None or work.status is not WorkStatus.WAITING or work_id in self._tasks:
            return
        if await work_service.update(work_id, status=WorkStatus.RUNNING, next_check=None) is None:
            return
        await asyncio.wait({self._spawn(work, resumed=True)})

    async def idle(self) -> None:
        """Wait until no work is running — tests."""
        while self._tasks:
            await asyncio.gather(*self._tasks.values(), return_exceptions=True)
            await asyncio.sleep(0)

    async def _run(self, work: Work, *, resumed: bool = False) -> None:
        current_work.set(work.id)
        try:
            if work.message_id:
                await turn_runner.wait(work.message_id, timeout=TURN_WAIT_SECONDS)
            result = await container.llm_gateway.work(
                work,
                resumed=resumed,
                on_held=lambda approval_id: work_repo.add_approval(work.id, approval_id),
            )
            if result.get("error") or result.get("response") == ITERATION_LIMIT_MESSAGE:
                logger.error(f"Work {work.id} failed: {result.get('error') or 'iteration limit'}")
                await work_service.finish(work.id, WorkStatus.FAILED)
                return
            await self._conclude(work, result)
        except asyncio.CancelledError:
            # A stop writes `stopped` itself; a shutdown leaves the work running for the next process.
            raise
        except Exception as exc:
            logger.exception(f"Work {work.id} failed")
            capture_error(exc, work_id=work.id, user_id=work.user_id)
            await work_service.finish(work.id, WorkStatus.FAILED)

    @staticmethod
    async def _conclude(work: Work, result: dict) -> None:
        current = await work_repo.get(work.id)
        if current is None or current.status not in ACTIVE:
            return
        report = result.get("response") or ""
        if current.waiting_for and current.next_check:
            await work_service.wait(work, current.next_check, report=report)
            return

        question = asked_question(result.get("tool_calls") or [])
        finished = await work_service.finish(
            work.id, WorkStatus.DONE, report=report, question=question["text"] if question else None
        )
        # A question with no text around it still goes in the thread: it is answered there too.
        if finished is None or not (report.strip() or question):
            return
        stored = await message_service.create(
            user_id=work.user_id,
            role="assistant",
            content=report or question["text"],
            context_id=work.context_id,
            blocks=result.get("blocks"),
            ui_blocks=result.get("ui_blocks"),
        )
        # A question already reached him as an interruption (`ask_owner` outside a chat turn).
        if question is None:
            await notify_message(work.user_id, stored.id, stored.content)

    async def stop(self, work_id: str, user_id: str) -> Work:
        """Cancel the run of the user's work and all it launched, then mark it `stopped`.

        Raises `WorkNotFound` or `WorkFinished`; a work with no run in this process is stopped all the same.
        """
        await work_service.stoppable(work_id, user_id)
        task = self._tasks.get(work_id)
        if task is not None and not task.done():
            task.cancel()
            await asyncio.wait({task}, timeout=STOP_WAIT_SECONDS)
        return await work_service.stop(work_id, user_id)

    async def shutdown(self) -> None:
        """Cancel the runs of this process and hand each work over to a proaction in a minute (MAG-1083)."""
        running = dict(self._tasks)
        for task in running.values():
            task.cancel()
        await asyncio.gather(*running.values(), return_exceptions=True)
        for work_id in running:
            work = await work_repo.get(work_id)
            if work is not None and work.status in ACTIVE:
                await work_service.wait(work, datetime.now(UTC) + HANDOVER_DELAY)

    async def resume_orphans(self) -> None:
        """At startup: a work still `running` with no update for STALE_AFTER lost its process; it comes back now."""
        for work in await work_repo.find_stale_running(datetime.now(UTC) - STALE_AFTER):
            await work_service.wait(work, datetime.now(UTC))


work_runner = WorkRunner()
