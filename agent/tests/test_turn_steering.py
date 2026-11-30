"""A message sent while a turn runs joins that turn instead of opening another (MAG-1085)."""

import asyncio
import json
from unittest.mock import patch

import pytest

from app.api import chat_routes as routes
from app.api.message_routes import get_messages
from app.container import container
from app.db.message_repository import message_repo
from app.db.models import NOTHING_SAID
from app.domain.conversation.service import message_service
from app.llm.history import build_history
from app.llm.image import ChatImage
from app.llm.message_reply import ReplyTo
from app.llm.streaming import answer_message_id
from app.llm.turns import TurnRunner

USER = "user-1"
ASKED = "Trouve-moi une séance de sport cette semaine"
JOINED = "Plutôt mardi"


class HeldGateway:
    """A turn that waits for `release` before writing its answer, then reads its inbox the way the loop does.

    `reads` says how: `"round"` reads after a round of tools, then closes on the final answer; `"close"` closes the
    inbox at once and waits for `release` with it closed; `"never"` reads nothing (its budget is spent).
    """

    def __init__(self, reads: str = "round"):
        self.reads = reads
        self.release = asyncio.Event()
        self.started = asyncio.Event()
        self.asked: list[str] = []
        self.steered: list[str] = []

    async def chat_stream(self, message, user_id, user_msg_id, steer=None, **_kwargs):
        self.asked.append(message)
        yield {"type": "RUN_STARTED", "runId": user_msg_id}
        if self.reads == "close" and steer is not None:
            assert steer(True) == []
        self.started.set()
        await self.release.wait()
        if self.reads == "round" and steer is not None:
            self.steered += steer(False)
            self.steered += steer(True)
        await message_service.create(
            user_id=user_id, role="assistant", content="Mardi, donc.", message_id=answer_message_id(user_msg_id)
        )
        yield {"type": "RUN_FINISHED", "runId": user_msg_id}


def _events(chunks: list[str]) -> list[dict]:
    return [json.loads(chunk.removeprefix("data: ")) for chunk in chunks if chunk.startswith("data: ")]


async def _send(request: routes.ChatRequest) -> list[dict]:
    response = await routes.chat_stream(request, user_id=USER)
    return _events([chunk async for chunk in response.body_iterator])


async def _open_turn(gateway: HeldGateway):
    """The first message: its turn starts and holds. Its stream is left unread, as the client leaves it open."""
    await routes.chat_stream(routes.ChatRequest(message=ASKED), user_id=USER)
    await gateway.started.wait()
    return await message_repo.find_last(USER, role="user")


@pytest.fixture
def runner():
    held = TurnRunner()
    with patch.object(routes, "turn_runner", held):
        yield held


async def _user_rows():
    return [m for m in await message_repo.find_recent(USER) if m.role == "user"]


class TestAMessageDuringATurn:
    async def test_a_message_sent_during_a_turn_joins_it_and_opens_no_turn(self, chat_db, runner):
        gateway = HeldGateway()
        with container.override(streaming_gateway=gateway):
            turn = await _open_turn(gateway)

            events = await _send(routes.ChatRequest(message=JOINED))

            joined = (await _user_rows())[-1]
            assert events == [
                {"type": "RUN_STARTED", "runId": joined.id},
                {
                    "type": "CUSTOM",
                    "name": "joined_turn",
                    "value": {"messageId": joined.id, "turnMessageId": turn.id},
                },
                {"type": "RUN_FINISHED", "runId": joined.id},
            ]
            assert list(runner._tasks) == [turn.id]
            gateway.release.set()
            await runner.idle()

        assert gateway.asked == [ASKED]
        assert gateway.steered == [JOINED]

    async def test_the_joined_message_is_stored_with_its_turn_and_published(self, chat_db, runner):
        gateway = HeldGateway()
        with container.override(streaming_gateway=gateway):
            turn = await _open_turn(gateway)
            await message_repo.update_context(turn.id, "ctx-1")

            await _send(routes.ChatRequest(message=JOINED))
            gateway.release.set()
            await runner.idle()

        joined = (await _user_rows())[-1]
        assert (joined.content, joined.joined_turn_id, joined.context_id) == (JOINED, turn.id, "ctx-1")
        assert joined.turn_status is None
        published = [call.args[1] for call in chat_db.chat_published.await_args_list]
        assert [p.get("joinedTurnId") for p in published if p["id"] == joined.id] == [turn.id]
        served = await get_messages(user_id=USER, after=None, before=None, limit=20, screen=None, with_audio=False)
        assert [(m["content"], m.get("joinedTurnId")) for m in served if m["role"] == "user"] == [
            (ASKED, None),
            (JOINED, turn.id),
        ]

    @pytest.mark.parametrize(
        "changes",
        [
            {"image": ChatImage(media_type="image/jpeg", data="/9j/AAAA")},
            {"in_reply_to": ReplyTo(id="maggie-1", text="Votre rappel")},
            {"replaces": "gone"},
        ],
        ids=["image", "reply", "correction"],
    )
    async def test_a_message_with_an_image_a_reply_or_a_correction_never_joins(self, chat_db, runner, changes):
        gateway = HeldGateway()
        with container.override(streaming_gateway=gateway):
            await _open_turn(gateway)

            events = await _send_and_release(routes.ChatRequest(message=JOINED, **changes), gateway)
            await runner.idle()

        assert gateway.asked == [ASKED, JOINED]
        assert gateway.steered == []
        assert all(m.joined_turn_id is None for m in await _user_rows())
        assert "joined_turn" not in [e.get("name") for e in events]

    async def test_a_message_with_no_turn_running_opens_its_own(self, chat_db, runner):
        gateway = HeldGateway()
        gateway.release.set()
        with container.override(streaming_gateway=gateway):
            await _send(routes.ChatRequest(message=JOINED))
            await runner.idle()

        assert gateway.asked == [JOINED]
        assert (await _user_rows())[-1].joined_turn_id is None

    async def test_a_message_after_the_turn_closed_opens_its_own_turn(self, chat_db, runner):
        gateway = HeldGateway(reads="close")
        with container.override(streaming_gateway=gateway):
            await _open_turn(gateway)

            events = await _send_and_release(routes.ChatRequest(message=JOINED), gateway)
            await runner.idle()

        assert gateway.asked == [ASKED, JOINED]
        joined = (await _user_rows())[-1]
        assert joined.joined_turn_id is None
        assert "joined_turn" not in [e.get("name") for e in events]

    async def test_a_message_left_when_the_turn_ends_gets_its_own_turn(self, chat_db, runner):
        gateway = HeldGateway(reads="never")
        with container.override(streaming_gateway=gateway):
            turn = await _open_turn(gateway)
            await _send(routes.ChatRequest(message=JOINED))

            gateway.release.set()
            await runner.idle()

        assert gateway.asked == [ASKED, JOINED]
        left = (await _user_rows())[-1]
        assert left.joined_turn_id is None
        assert await message_repo.get(answer_message_id(left.id)) is not None
        republished = [call.args[1] for call in chat_db.chat_published.await_args_list if call.args[1]["id"] == left.id]
        assert [p.get("joinedTurnId") for p in republished] == [turn.id, None]
        # Its turn reads the answer the turn it joined gave meanwhile.
        assert await build_history(USER, current_message_id=left.id) == [
            {"role": "user", "content": ASKED},
            {"role": "assistant", "content": "Mardi, donc."},
            {"role": "user", "content": JOINED},
        ]

    async def test_a_stop_drops_the_messages_left_to_join(self, chat_db, runner):
        gateway = HeldGateway()
        with container.override(streaming_gateway=gateway):
            turn = await _open_turn(gateway)
            await _send(routes.ChatRequest(message=JOINED))

            assert await runner.stop(turn.id) is True
            await runner.idle()

        assert gateway.asked == [ASKED]
        assert gateway.steered == []

    async def test_stop_after_a_joined_message_stops_the_running_turn(self, chat_db, runner):
        gateway = HeldGateway()
        with container.override(streaming_gateway=gateway):
            turn = await _open_turn(gateway)
            await _send(routes.ChatRequest(message=JOINED))

            cut = await routes.chat_interrupt(routes.InterruptRequest(spokenText=""), user_id=USER)
            await runner.idle()

        assert cut["id"] == answer_message_id(turn.id)
        assert (cut["content"], cut["interrupted"]) == (NOTHING_SAID, True)
        assert runner._tasks == {}
        assert (await message_repo.get(turn.id)).turn_status is None
        # Cut, not answered: the turn's answer is the interrupted row, and no turn opened for the joined message.
        assert gateway.asked == [ASKED]
        assert [m.content for m in await message_repo.find_recent(USER) if m.role == "assistant"] == [NOTHING_SAID]

    async def test_the_next_turn_sees_the_joined_message_before_the_answer(self, chat_db, runner):
        gateway = HeldGateway()
        with container.override(streaming_gateway=gateway):
            await _open_turn(gateway)
            await _send(routes.ChatRequest(message=JOINED))
            gateway.release.set()
            await runner.idle()

        turns = await build_history(USER)

        assert turns == [
            {"role": "user", "content": f"{ASKED}\n{JOINED}"},
            {"role": "assistant", "content": "Mardi, donc."},
        ]


async def _send_and_release(request: routes.ChatRequest, gateway: HeldGateway) -> list[dict]:
    """A message that opens a turn: its stream ends only once the held turns are let go."""
    response = await routes.chat_stream(request, user_id=USER)
    gateway.release.set()
    return _events([chunk async for chunk in response.body_iterator])
