import logging
from datetime import UTC, datetime

from sqlalchemy import delete, func, or_, select, text, update

from app.db.agent_engine import agent_engine, agent_session
from app.db.base import AgentBase
from app.db.models import TURN_EXPIRED, TURN_RUNNING, Message

logger = logging.getLogger(__name__)


# How many of the newest messages carrying blocks are searched for a question's id.
QUESTION_LOOKBACK = 200


class MessageRepository:
    """Async message persistence using SQLAlchemy + asyncpg. SQL only: publishing and the
    conversation's memory belong to `app.domain.conversation.service.message_service`."""

    async def ensure_table(self) -> None:
        """Create the agent_message table if it doesn't exist."""
        async with agent_engine.begin() as conn:
            await conn.run_sync(AgentBase.metadata.create_all)

    async def create(
        self,
        user_id: str,
        role: str,
        content: str,
        context_id: str | None = None,
        *,
        message_id: str | None = None,
        client_key: str | None = None,
        turn_lease_until: datetime | None = None,
        turn_screen_context: str | None = None,
        blocks: list[dict] | None = None,
        interrupted: bool = False,
        has_image: bool = False,
        decision: dict | None = None,
        audio: dict | None = None,
        photos: list[dict] | None = None,
        screen: str | None = None,
        ui_blocks: list[dict] | None = None,
        joined_turn_id: str | None = None,
    ) -> Message:
        """Store a message.

        `message_id` lets a streamed answer be stored under the id its stream announced: the
        device that streamed it then recognises the Mercure echo of the same message.

        A `turn_lease_until` says the message opens a turn that is running (MAG-344), and
        until when its process holds it. `client_key` is the client's idempotency key: a
        second message of the same user with the same key raises `IntegrityError`.

        `blocks` is what the turn did before it answered — its `tool_use` / `tool_result`
        rounds (MAG-211). Stored for the next model call only: the published payload is
        `to_dict()`, which does not carry them, so no client sees a thing change.
        """
        async with agent_session() as session:
            msg = Message(
                user_id=user_id,
                role=role,
                content=content,
                context_id=context_id,
                client_key=client_key,
                # `None` rather than `[]` for a turn that called nothing: the column then
                # says « no round », not « a round that is empty ».
                blocks=blocks or None,
                interrupted=interrupted,
                has_image=has_image,
                decision=decision,
                audio=audio,
                # Kept as given: `[]` (photos sent, none kept) is not `None` (no photo ever).
                photos=photos,
                screen=screen,
                ui_blocks=ui_blocks or None,
                joined_turn_id=joined_turn_id,
            )
            if turn_lease_until is not None:
                msg.turn_status = TURN_RUNNING
                msg.turn_lease_until = turn_lease_until
                msg.turn_screen_context = turn_screen_context
            if message_id:
                msg.id = message_id
            session.add(msg)
            await session.commit()
            await session.refresh(msg)

        return msg

    async def answer_question(
        self, user_id: str, question_id: str, choices: list[str]
    ) -> tuple[str, Message | None, dict | None]:
        """Settle the question block `question_id` of one of the user's messages, once (MAG-717).

        Returns `(status, message, block)`: `ok`, `unknown`, `answered` (someone got there first) or
        `invalid` (a choice that is not an option, or several for a single-choice question). The row
        is locked, so two answers at once cannot both win.
        """
        async with agent_session() as session:
            result = await session.execute(
                select(Message)
                .where(
                    Message.user_id == user_id,
                    Message.role == "assistant",
                    Message.ui_blocks.is_not(None),
                )
                .order_by(Message.created_at.desc())
                .limit(QUESTION_LOOKBACK)
                .with_for_update()
            )
            msg = next(
                (
                    m
                    for m in result.scalars()
                    if any(b.get("type") == "question" and b.get("id") == question_id for b in m.ui_blocks or [])
                ),
                None,
            )
            if msg is None:
                return "unknown", None, None
            blocks = [dict(b) for b in msg.ui_blocks or []]
            block = next(b for b in blocks if b.get("type") == "question" and b.get("id") == question_id)
            if block.get("answered") is not None:
                return "answered", msg, block
            options = block.get("options") or []
            if (
                not choices
                or len(set(choices)) != len(choices)
                or any(choice not in options for choice in choices)
                or (not block.get("multiple") and len(choices) != 1)
            ):
                return "invalid", msg, block
            block["answered"] = [option for option in options if option in choices]
            msg.ui_blocks = blocks
            await session.commit()
            await session.refresh(msg)

        return "ok", msg, block

    async def mark_digest_opened(self, user_id: str, message_id: str) -> tuple[str, Message | None]:
        """Set `openedAt` on the digest block of one of the user's messages, once (MAG-808).

        Returns `(status, message)`: `unknown` (not the user's, or no digest block), `already` or `ok`.
        The row is locked, so two openings at once set it once.
        """
        async with agent_session() as session:
            result = await session.execute(
                select(Message)
                .where(Message.id == message_id, Message.user_id == user_id, Message.role == "assistant")
                .with_for_update()
            )
            msg = result.scalar_one_or_none()
            blocks = [dict(b) for b in (msg.ui_blocks or [])] if msg else []
            block = next((b for b in blocks if b.get("type") == "digest"), None)
            if msg is None or block is None:
                return "unknown", None
            if block.get("openedAt"):
                return "already", None
            block["openedAt"] = datetime.now(UTC).isoformat()
            msg.ui_blocks = blocks
            await session.commit()
            await session.refresh(msg)

        return "ok", msg

    async def get(self, message_id: str) -> Message | None:
        async with agent_session() as session:
            result = await session.execute(select(Message).where(Message.id == message_id))
            return result.scalar_one_or_none()

    async def find_by_ids(self, user_id: str, message_ids: list[str]) -> dict[str, Message]:
        """The user's messages among `message_ids`, by id; the others' and the missing ones are left out."""
        if not message_ids:
            return {}
        async with agent_session() as session:
            result = await session.execute(
                select(Message).where(Message.user_id == user_id, Message.id.in_(message_ids))
            )
            return {message.id: message for message in result.scalars().all()}

    async def drop_audio_before(self, before: datetime) -> int:
        """Take the audio attachment off the voice messages older than `before` (MAG-685 retention).

        The message stays, its transcript as its text: only the attachment pointing at a purged MP3 goes.
        """
        async with agent_session() as session:
            result = await session.execute(
                update(Message)
                .where(Message.audio.is_not(None), Message.created_at < before)
                .values(audio=None)
                .execution_options(synchronize_session=False)
            )
            await session.commit()
            return int(result.rowcount or 0)

    async def drop_photos_before(self, before: datetime) -> int:
        """Empty the photos of the messages older than `before` (MAG-1102 retention).

        The text stays, and `[]` says there were some.
        """
        async with agent_session() as session:
            result = await session.execute(
                select(Message.id, Message.photos).where(Message.photos.is_not(None), Message.created_at < before)
            )
            # Read, then filtered here: an emptiness test on JSONB is not the same SQL on every engine.
            ids = [message_id for message_id, photos in result.all() if photos]
            if not ids:
                return 0
            await session.execute(
                update(Message)
                .where(Message.id.in_(ids))
                .values(photos=[])
                .execution_options(synchronize_session=False)
            )
            await session.commit()
            return len(ids)

    async def find_by_client_key(self, user_id: str, client_key: str) -> Message | None:
        """The message this user already sent under this idempotency key, if any."""
        async with agent_session() as session:
            result = await session.execute(
                select(Message).where(Message.user_id == user_id, Message.client_key == client_key)
            )
            return result.scalar_one_or_none()

    async def open_turn(
        self, message_id: str, lease_until: datetime, screen_context: str | None = None
    ) -> Message | None:
        """A message that could not join a running turn opens its own (MAG-1085): it no longer says it joined one.

        Dated now: the turn it joined may have stored its answer since, and a history stops at a message an
        answer follows (MAG-344) — this turn must read that answer.
        """
        async with agent_session() as session:
            await session.execute(
                update(Message)
                .where(Message.id == message_id)
                .values(
                    joined_turn_id=None,
                    created_at=datetime.now(UTC),
                    turn_status=TURN_RUNNING,
                    turn_lease_until=lease_until,
                    turn_screen_context=screen_context,
                )
            )
            await session.commit()
        return await self.get(message_id)

    async def finish_turn(self, message_id: str) -> None:
        """The turn answering this message is over: it is a message like any other again."""
        async with agent_session() as session:
            await session.execute(
                update(Message)
                .where(Message.id == message_id, Message.turn_status == TURN_RUNNING)
                .values(turn_status=None, turn_lease_until=None, turn_screen_context=None, turn_blocks=None)
            )
            await session.commit()

    async def extend_lease(self, message_id: str, until: datetime) -> None:
        async with agent_session() as session:
            await session.execute(
                update(Message)
                .where(Message.id == message_id, Message.turn_status == TURN_RUNNING)
                .values(turn_lease_until=until)
            )
            await session.commit()

    async def checkpoint_turn(self, message_id: str, blocks: list[dict]) -> None:
        """Keep the calls of the running turn, so a process that takes it up can close them (MAG-872)."""
        async with agent_session() as session:
            await session.execute(
                update(Message)
                .where(Message.id == message_id, Message.turn_status == TURN_RUNNING)
                .values(turn_blocks=blocks)
            )
            await session.commit()

    async def release_leases(self, message_ids: list[str]) -> None:
        """Let go of turns this process was running, so another one takes them up at once."""
        if not message_ids:
            return
        async with agent_session() as session:
            await session.execute(
                update(Message)
                .where(Message.id.in_(message_ids), Message.turn_status == TURN_RUNNING)
                .values(turn_lease_until=datetime.now(UTC))
            )
            await session.commit()

    async def expire_stale_turns(self, older_than: datetime) -> list[tuple[str, str]]:
        """Mark unanswered the messages whose turn was lost and that are too old to answer now.

        Returns the `(message id, user id)` of each one, for the error tracker.
        """
        async with agent_session() as session:
            result = await session.execute(
                update(Message)
                .where(
                    Message.turn_status == TURN_RUNNING,
                    Message.created_at < older_than,
                    or_(Message.turn_lease_until.is_(None), Message.turn_lease_until < datetime.now(UTC)),
                )
                .values(turn_status=TURN_EXPIRED, turn_lease_until=None, turn_screen_context=None, turn_blocks=None)
                .returning(Message.id, Message.user_id)
                .execution_options(synchronize_session=False)
            )
            expired = [(row.id, row.user_id) for row in result.all()]
            await session.commit()
            return expired

    async def claim_resumable_turns(self, since: datetime, lease_until: datetime, limit: int = 20) -> list[Message]:
        """The messages whose turn was lost, no older than `since`, now leased to the caller.

        Claimed one by one with a conditional update: two agent processes sweeping at the
        same moment never both get the same message.
        """
        now = datetime.now(UTC)
        lapsed = or_(Message.turn_lease_until.is_(None), Message.turn_lease_until < now)
        claimed: list[Message] = []
        async with agent_session() as session:
            result = await session.execute(
                select(Message)
                .where(Message.turn_status == TURN_RUNNING, Message.created_at >= since, lapsed)
                .order_by(Message.created_at.asc())
                .limit(limit)
            )
            for msg in result.scalars().all():
                won = await session.execute(
                    update(Message)
                    .where(Message.id == msg.id, Message.turn_status == TURN_RUNNING, lapsed)
                    .values(turn_lease_until=lease_until)
                    .execution_options(synchronize_session=False)
                )
                if won.rowcount:
                    claimed.append(msg)
            await session.commit()
        return claimed

    async def mark_interrupted(self, message_id: str, content: str) -> Message | None:
        """Cut a stored answer down to what was said or shown, and say it was cut (MAG-223)."""
        async with agent_session() as session:
            result = await session.execute(select(Message).where(Message.id == message_id))
            msg = result.scalar_one_or_none()
            if msg is None:
                return None
            msg.content = content
            msg.interrupted = True
            await session.commit()
            await session.refresh(msg)

        return msg

    async def find_recent(self, user_id: str, limit: int = 20) -> list[Message]:
        async with agent_session() as session:
            result = await session.execute(
                select(Message).where(Message.user_id == user_id).order_by(Message.created_at.desc()).limit(limit)
            )
            messages = list(result.scalars().all())
            messages.reverse()  # chronological order
            return messages

    async def find_recent_filtered(
        self, user_id: str, screen: str | None = None, with_audio: bool = False, limit: int = 20
    ) -> list[Message]:
        """The user's newest messages of a screen and/or with audio, in chronological order (MAG-773)."""
        async with agent_session() as session:
            query = select(Message).where(Message.user_id == user_id)
            if screen is not None:
                query = query.where(Message.screen == screen)
            if with_audio:
                query = query.where(Message.audio.is_not(None))
            result = await session.execute(query.order_by(Message.created_at.desc()).limit(limit))
            messages = list(result.scalars().all())
            messages.reverse()
            return messages

    async def find_without_context(self, user_id: str) -> list[Message]:
        """Every message of a user that no thread holds, oldest first (the legacy import groups them by day)."""
        async with agent_session() as session:
            result = await session.execute(
                select(Message)
                .where(Message.user_id == user_id, Message.context_id.is_(None))
                .order_by(Message.created_at)
            )
            return list(result.scalars().all())

    async def delete_by_user(self, user_id: str) -> int:
        """Remove every message of one user, and return how many there were."""
        async with agent_session() as session:
            result = await session.execute(delete(Message).where(Message.user_id == user_id))
            await session.commit()
            return result.rowcount

    async def delete_for_user(self, message_id: str, user_id: str) -> bool:
        """Remove one of the user's messages; `False` if not theirs or absent (MAG-342)."""
        async with agent_session() as session:
            result = await session.execute(delete(Message).where(Message.id == message_id, Message.user_id == user_id))
            await session.commit()
            return bool(result.rowcount)

    async def delete_many_for_user(self, message_ids: list[str], user_id: str) -> list[str]:
        """Remove some of the user's messages in one go (MAG-320)."""
        async with agent_session() as session:
            result = await session.execute(
                delete(Message).where(Message.id.in_(message_ids), Message.user_id == user_id).returning(Message.id)
            )
            deleted = [row.id for row in result.all()]
            await session.commit()
        return deleted

    async def set_feedback(
        self, message_id: str, user_id: str, rating: str | None, comment: str | None = None
    ) -> Message | None:
        """Put the owner's thumb on one of Maggie's answers, or take it off with `rating=None` (MAG-23).

        `None` when the message is not theirs, does not exist, or is not an answer: only what
        Maggie said can be rated. Not published: the thumb lives on the device that set it,
        and the next load of the history carries it everywhere else.
        """
        async with agent_session() as session:
            result = await session.execute(
                select(Message).where(Message.id == message_id, Message.user_id == user_id, Message.role == "assistant")
            )
            msg = result.scalar_one_or_none()
            if msg is None:
                return None
            msg.feedback = rating
            msg.feedback_comment = (comment or None) if rating else None
            msg.feedback_at = datetime.now(UTC) if rating else None
            await session.commit()
            await session.refresh(msg)
            return msg

    async def find_rated(self, user_id: str, since: datetime | None = None, limit: int = 50) -> list[Message]:
        """The first `limit` answers rated after `since`, oldest first — what the style synthesis reads (MAG-23).

        Oldest first, so a backlog is read in batches: the synthesis moves its marker to the last
        one read, and the rest follows on the next pass instead of falling behind the marker.
        """
        async with agent_session() as session:
            query = select(Message).where(Message.user_id == user_id, Message.feedback.is_not(None))
            if since is not None:
                query = query.where(Message.feedback_at > since)
            result = await session.execute(query.order_by(Message.feedback_at.asc()).limit(limit))
            return list(result.scalars().all())

    async def find_rated_user_ids(self) -> list[str]:
        """Every user with at least one rated answer."""
        async with agent_session() as session:
            result = await session.execute(
                select(Message.user_id).where(Message.feedback.is_not(None)).distinct().order_by(Message.user_id)
            )
            return list(result.scalars().all())

    async def find_question_before(self, message: Message) -> Message | None:
        """The user's message an answer replied to: the last one they sent before it."""
        async with agent_session() as session:
            result = await session.execute(
                select(Message)
                .where(
                    Message.user_id == message.user_id,
                    Message.role == "user",
                    Message.created_at < message.created_at,
                )
                .order_by(Message.created_at.desc())
                .limit(1)
            )
            return result.scalars().first()

    async def count_by_user_contexts(self, user_id: str) -> dict[str, int]:
        """How many messages each of the user's threads holds, by context id — what a thread's deletion takes away."""
        async with agent_session() as session:
            result = await session.execute(
                select(Message.context_id, func.count())
                .where(Message.user_id == user_id, Message.context_id.is_not(None))
                .group_by(Message.context_id)
            )
            return {context_id: int(count) for context_id, count in result.all()}

    async def find_last(self, user_id: str, exclude_id: str | None = None, role: str | None = None) -> Message | None:
        """The user's newest message, of `role` if given; `exclude_id` skips the one being answered (MAG-10)."""
        async with agent_session() as session:
            query = select(Message).where(Message.user_id == user_id)
            if role:
                query = query.where(Message.role == role)
            if exclude_id:
                query = query.where(Message.id != exclude_id)
            result = await session.execute(query.order_by(Message.created_at.desc()).limit(1))
            return result.scalars().first()

    async def find_unanswered(self, user_id: str, exclude_id: str | None = None, limit: int = 20) -> list[Message]:
        """Her messages sent since his last one, minus the first (the answer to it), oldest first (MAG-875).

        `exclude_id` skips the message being answered. With no message from him, all of hers count.
        """
        async with agent_session() as session:
            base = select(Message).where(Message.user_id == user_id)
            if exclude_id:
                base = base.where(Message.id != exclude_id)
            last_user = (
                (await session.execute(base.where(Message.role == "user").order_by(Message.created_at.desc()).limit(1)))
                .scalars()
                .first()
            )
            query = base.where(Message.role == "assistant")
            if last_user is not None:
                query = query.where(Message.created_at > last_user.created_at)
            rows = list((await session.execute(query.order_by(Message.created_at.asc()).limit(limit + 1))).scalars())
            if last_user is not None:
                rows = rows[1:]
            return rows[:limit]

    async def find_answer_to(self, user_id: str, question: Message) -> Message | None:
        """The first answer stored after a question — `POST /chat` stores its answer under no fixed id.

        A voice message the turn sent on its way (MAG-685) is not the answer: it is stored before it.
        """
        async with agent_session() as session:
            result = await session.execute(
                select(Message)
                .where(
                    Message.user_id == user_id,
                    Message.role == "assistant",
                    Message.audio.is_(None),
                    Message.created_at >= question.created_at,
                )
                .order_by(Message.created_at.asc())
                .limit(1)
            )
            return result.scalars().first()

    async def find_next_owner_message(self, message: Message) -> Message | None:
        """The owner's next message in the same thread after `message`: his correction of the turn (MAG-1090)."""
        if message.context_id is None:
            return None
        async with agent_session() as session:
            result = await session.execute(
                select(Message)
                .where(
                    Message.user_id == message.user_id,
                    Message.context_id == message.context_id,
                    Message.role == "user",
                    Message.created_at > message.created_at,
                )
                .order_by(Message.created_at.asc())
                .limit(1)
            )
            return result.scalars().first()

    async def find_before(self, user_id: str, before_id: str, limit: int = 20) -> list[Message]:
        """Load messages older than the given message ID (cursor-based pagination)."""
        async with agent_session() as session:
            # First get the target message's created_at
            target = await session.execute(select(Message).where(Message.id == before_id))
            target_msg = target.scalar_one_or_none()
            if target_msg is None:
                return []

            result = await session.execute(
                select(Message)
                .where(Message.user_id == user_id, Message.created_at < target_msg.created_at)
                .order_by(Message.created_at.desc())
                .limit(limit)
            )
            messages = list(result.scalars().all())
            messages.reverse()  # chronological order
            return messages

    async def search(self, user_id: str, query: str, limit: int = 20) -> list[Message]:
        """Full-text search on message content using ILIKE."""
        async with agent_session() as session:
            result = await session.execute(
                select(Message)
                .where(Message.user_id == user_id, Message.content.ilike(f"%{query}%"))
                .order_by(Message.created_at.desc())
                .limit(limit)
            )
            return list(result.scalars().all())

    async def find_around(self, user_id: str, message_id: str, limit: int = 40) -> dict:
        """Load ~limit/2 messages before and after a target message.

        Returns {"messages": [...], "targetIndex": N}.
        """
        half = limit // 2
        async with agent_session() as session:
            target = await session.execute(select(Message).where(Message.id == message_id))
            target_msg = target.scalar_one_or_none()
            if target_msg is None:
                return {"messages": [], "targetIndex": 0}

            # Messages before (desc, then reverse)
            before_result = await session.execute(
                select(Message)
                .where(Message.user_id == user_id, Message.created_at < target_msg.created_at)
                .order_by(Message.created_at.desc())
                .limit(half)
            )
            before = list(before_result.scalars().all())
            before.reverse()

            # Messages after (asc)
            after_result = await session.execute(
                select(Message)
                .where(Message.user_id == user_id, Message.created_at > target_msg.created_at)
                .order_by(Message.created_at.asc())
                .limit(half)
            )
            after = list(after_result.scalars().all())

            messages = [*before, target_msg, *after]
            target_index = len(before)

            return {"messages": messages, "targetIndex": target_index}

    async def find_by_context(
        self, context_id: str, since: datetime | None = None, limit: int = 100, user_id: str | None = None
    ) -> list[Message]:
        """The messages of one thread, oldest first — a summary (MAG-11) and a history (MAG-13) read this.

        `since` is the instant the last summary covers up to, so a re-summary only reads
        what is new. The limit is a floor under the cost of a thread nobody ever closed:
        it keeps the newest messages, which is why the query orders descending and the
        list is reversed afterwards.

        `user_id` narrows the thread to its owner. The context id a history is built around
        comes from a model's answer, and the router only hands back one of the user's own
        contexts (MAG-203) — this is the belt to that braces, and it costs nothing: the
        thread is loaded with the owner checked in the query rather than trusted.
        """
        async with agent_session() as session:
            query = select(Message).where(Message.context_id == context_id)
            if user_id is not None:
                query = query.where(Message.user_id == user_id)
            if since is not None:
                query = query.where(Message.created_at > since)
            result = await session.execute(query.order_by(Message.created_at.desc()).limit(limit))
            messages = list(result.scalars().all())
            messages.reverse()  # chronological order
            return messages

    async def count_by_context(self, context_id: str, since: datetime | None = None) -> int:
        """How many messages a thread has gained since `since` — the summary threshold."""
        async with agent_session() as session:
            query = select(func.count()).select_from(Message).where(Message.context_id == context_id)
            if since is not None:
                query = query.where(Message.created_at > since)
            result = await session.execute(query)
            return int(result.scalar_one() or 0)

    async def update_context(self, message_id: str, context_id: str) -> str | None:
        """Retroactively tag a message with a context ID; the message's `user_id`, `None` if it does not exist."""
        user_id = None
        async with agent_session() as session:
            result = await session.execute(select(Message).where(Message.id == message_id))
            msg = result.scalar_one_or_none()
            if msg:
                msg.context_id = context_id
                await session.commit()
                user_id = msg.user_id
        return user_id

    async def find_after(self, user_id: str, after: str | None = None) -> list[Message]:
        """Find messages after a given ISO timestamp (for incremental sync)."""
        async with agent_session() as session:
            query = select(Message).where(Message.user_id == user_id)
            if after:
                query = query.where(Message.created_at > text(f"'{after}'::timestamptz"))
            result = await session.execute(query.order_by(Message.created_at.asc()))
            return list(result.scalars().all())


message_repo = MessageRepository()
