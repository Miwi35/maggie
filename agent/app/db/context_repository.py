from datetime import UTC, datetime

from sqlalchemy import delete, exists, or_, select, text

from app.db.agent_engine import agent_engine, agent_session
from app.db.context_model import ContextStatus, ConversationContext
from app.db.models import Message


def _as_utc(value: datetime | None) -> datetime | None:
    """SQLite hands datetimes back naive; Postgres keeps their zone. Compare them as UTC either way."""
    if value is not None and value.tzinfo is None:
        return value.replace(tzinfo=UTC)
    return value


class ContextRepository:
    """Async context persistence: SQL only. What a write tells Mercure lives in `ContextService` (MAG-1064)."""

    async def run_migrations(self) -> None:
        """Add the columns `create_all` cannot add, since it only ever creates whole tables.

        Every one of these is `IF NOT EXISTS` and runs on every boot: the agent database
        has no migration tool, so this function *is* the migration history.
        """
        async with agent_engine.begin() as conn:
            await conn.execute(text("ALTER TABLE agent_message ADD COLUMN IF NOT EXISTS context_id VARCHAR(32)"))
            # MAG-211 — the `tool_use` / `tool_result` rounds of a turn, so the next one
            # can read them. Nullable: every message written before this column existed
            # keeps its text and simply has no blocks to replay.
            await conn.execute(text("ALTER TABLE agent_message ADD COLUMN IF NOT EXISTS blocks JSONB"))
            # MAG-214 — a picture came with the message; the picture itself is never stored.
            await conn.execute(
                text("ALTER TABLE agent_message ADD COLUMN IF NOT EXISTS has_image BOOLEAN NOT NULL DEFAULT FALSE")
            )
            # MAG-11 — the thread's summary, and where it stops.
            await conn.execute(text("ALTER TABLE conversation_context ADD COLUMN IF NOT EXISTS summary TEXT"))
            await conn.execute(
                text("ALTER TABLE conversation_context ADD COLUMN IF NOT EXISTS summary_updated_at TIMESTAMPTZ")
            )
            # MAG-223 — an answer the user cut short.
            await conn.execute(
                text("ALTER TABLE agent_message ADD COLUMN IF NOT EXISTS interrupted BOOLEAN NOT NULL DEFAULT FALSE")
            )
            # MAG-22 — what a directive is for. Everything stored before this column
            # existed was written as a planning rule, which is what the default says.
            await conn.execute(
                text("ALTER TABLE instruction ADD COLUMN IF NOT EXISTS kind VARCHAR(20) NOT NULL DEFAULT 'planning'")
            )
            # MAG-1082 — the shipped skill a `skill` directive is about.
            await conn.execute(text("ALTER TABLE instruction ADD COLUMN IF NOT EXISTS skill VARCHAR(200)"))
            # MAG-731 — the model a journaled run spoke to.
            await conn.execute(text("ALTER TABLE agent_journal_run ADD COLUMN IF NOT EXISTS model VARCHAR(64)"))
            # MAG-995 — a chat turn's message, and the release every run ran on.
            await conn.execute(text("ALTER TABLE agent_journal_run ADD COLUMN IF NOT EXISTS message_id VARCHAR(32)"))
            await conn.execute(text("ALTER TABLE agent_journal_run ADD COLUMN IF NOT EXISTS release VARCHAR(64)"))
            # MAG-7 — the readable sentence of a held action. Null on the older ones.
            await conn.execute(text("ALTER TABLE agent_pending_action ADD COLUMN IF NOT EXISTS summary TEXT"))
            # MAG-344 — the idempotency key of a message, and the turn answering it.
            await conn.execute(text("ALTER TABLE agent_message ADD COLUMN IF NOT EXISTS client_key VARCHAR(64)"))
            await conn.execute(text("ALTER TABLE agent_message ADD COLUMN IF NOT EXISTS turn_status VARCHAR(16)"))
            await conn.execute(text("ALTER TABLE agent_message ADD COLUMN IF NOT EXISTS turn_lease_until TIMESTAMPTZ"))
            await conn.execute(text("ALTER TABLE agent_message ADD COLUMN IF NOT EXISTS turn_screen_context TEXT"))
            # MAG-872 — the calls of the running turn
            await conn.execute(text("ALTER TABLE agent_message ADD COLUMN IF NOT EXISTS turn_blocks JSONB"))
            # MAG-336 — the answer a `decision` line keeps: what, on which channel, to which action.
            await conn.execute(text("ALTER TABLE agent_message ADD COLUMN IF NOT EXISTS decision JSONB"))
            await conn.execute(
                text(
                    "CREATE UNIQUE INDEX IF NOT EXISTS idx_agent_message_client_key "
                    "ON agent_message (user_id, client_key)"
                )
            )
            # MAG-15 — where the encoding along the way stopped, per thread. The threads that already
            # exist are left to the night: they start with their watermark on their last message.
            had_watermark = (
                await conn.execute(
                    text(
                        "SELECT 1 FROM information_schema.columns "
                        "WHERE table_name = 'conversation_context' AND column_name = 'encoded_up_to'"
                    )
                )
            ).first()
            await conn.execute(
                text("ALTER TABLE conversation_context ADD COLUMN IF NOT EXISTS encoded_up_to TIMESTAMPTZ")
            )
            if had_watermark is None:
                await conn.execute(
                    text(
                        "UPDATE conversation_context c SET encoded_up_to = "
                        "(SELECT max(m.created_at) FROM agent_message m WHERE m.context_id = c.id)"
                    )
                )
            # MAG-159 — what the night leaves on a fiche's carte (archived, question), read by recall.
            await conn.execute(text("ALTER TABLE memory_file ADD COLUMN IF NOT EXISTS flags JSON"))
            # MAG-195 — French full-text search over the memory folder. The index is throwaway
            # (it is rebuilt from the files), so this one is created, never migrated.
            await conn.execute(
                text(
                    "CREATE INDEX IF NOT EXISTS idx_memory_file_fts "
                    "ON memory_file USING GIN (to_tsvector('french', search_text))"
                )
            )
            # MAG-23 — the owner's thumb on an answer, and up to when the style synthesis read them.
            await conn.execute(text("ALTER TABLE agent_message ADD COLUMN IF NOT EXISTS feedback VARCHAR(8)"))
            await conn.execute(text("ALTER TABLE agent_message ADD COLUMN IF NOT EXISTS feedback_comment TEXT"))
            await conn.execute(text("ALTER TABLE agent_message ADD COLUMN IF NOT EXISTS feedback_at TIMESTAMPTZ"))
            # MAG-685 — the audio attachment of a voice message; the MP3 itself is in the bucket.
            await conn.execute(text("ALTER TABLE agent_message ADD COLUMN IF NOT EXISTS audio JSONB"))
            # MAG-1102 — the photos a message carries, one entry each; the images themselves are in the bucket.
            await conn.execute(text("ALTER TABLE agent_message ADD COLUMN IF NOT EXISTS photos JSONB"))
            # MAG-709 — the screen a message belongs on (`digest`): its notification opens there.
            await conn.execute(text("ALTER TABLE agent_message ADD COLUMN IF NOT EXISTS screen VARCHAR(16)"))
            # MAG-717 — what a message shows besides its text: a question with boxes, the card of a task.
            await conn.execute(text("ALTER TABLE agent_message ADD COLUMN IF NOT EXISTS ui_blocks JSONB"))
            # MAG-1085 — a message that joined a running turn: the id of the message that turn answers.
            await conn.execute(text("ALTER TABLE agent_message ADD COLUMN IF NOT EXISTS joined_turn_id VARCHAR(26)"))
            await conn.execute(
                text("ALTER TABLE agent_user_setting ADD COLUMN IF NOT EXISTS style_synthesized_at TIMESTAMPTZ")
            )
            # MAG-1080 — every personal rule keeps its versions: the active one on the rule, the history in
            # `agent_rule_version`, and the versions a turn ran with on its journal row. A rule written before
            # starts at its version 1, by the owner, dated by its last change.
            await conn.execute(text("ALTER TABLE skill ADD COLUMN IF NOT EXISTS version INTEGER NOT NULL DEFAULT 1"))
            await conn.execute(
                text("ALTER TABLE instruction ADD COLUMN IF NOT EXISTS version INTEGER NOT NULL DEFAULT 1")
            )
            await conn.execute(text("ALTER TABLE agent_journal_run ADD COLUMN IF NOT EXISTS versions JSONB"))
            # MAG-1084 — what each model a run spoke to cost it.
            await conn.execute(text("ALTER TABLE agent_journal_run ADD COLUMN IF NOT EXISTS usage_by_model JSONB"))
            # MAG-1095 — the approval cards a work left, withdrawn when it is stopped.
            await conn.execute(text("ALTER TABLE agent_work ADD COLUMN IF NOT EXISTS approval_ids JSONB"))
            await conn.execute(
                text(
                    "INSERT INTO agent_rule_version "
                    "(id, user_id, rule_kind, rule_key, version, snapshot, author, motivated_by, created_at) "
                    "SELECT md5(random()::text || clock_timestamp()::text || s.name), NULL, 'skill', s.name, "
                    "s.version, jsonb_build_object('description', s.description, 'tags', s.tags::jsonb, "
                    "'content', s.content), 'owner', '[]'::jsonb, s.updated_at "
                    "FROM skill s WHERE NOT EXISTS (SELECT 1 FROM agent_rule_version v "
                    "WHERE v.rule_kind = 'skill' AND v.rule_key = s.name)"
                )
            )
            await conn.execute(
                text(
                    "INSERT INTO agent_rule_version "
                    "(id, user_id, rule_kind, rule_key, version, snapshot, author, motivated_by, created_at) "
                    "SELECT md5(random()::text || clock_timestamp()::text || i.id), i.user_id, 'instruction', i.id, "
                    "i.version, jsonb_build_object('content', i.content, 'kind', i.kind), 'owner', '[]'::jsonb, "
                    "i.updated_at "
                    "FROM instruction i WHERE NOT EXISTS (SELECT 1 FROM agent_rule_version v "
                    "WHERE v.rule_kind = 'instruction' AND v.rule_key = i.id)"
                )
            )

    async def create(self, user_id: str, label: str) -> ConversationContext:
        async with agent_session() as session:
            ctx = ConversationContext(user_id=user_id, label=label)
            session.add(ctx)
            await session.commit()
            await session.refresh(ctx)

        return ctx

    async def update_status(
        self, context_id: str, status: ContextStatus, idle_before: datetime | None = None
    ) -> ConversationContext | None:
        """Move a context to `status`.

        `idle_before` is for the lifecycle (MAG-12): the context only moves if nobody has
        spoken in it since that instant. The final summary is a model call that takes
        seconds, and a message routed into the thread meanwhile must not be put to sleep.
        Returns `None` when the context is gone or has been spoken in since.
        """
        async with agent_session() as session:
            query = select(ConversationContext).where(ConversationContext.id == context_id)
            if idle_before is not None:
                query = query.where(ConversationContext.updated_at < idle_before)
            # Locked, so a `touch` committing meanwhile is waited for and then fails the
            # `idle_before` check instead of being overwritten (a no-op on SQLite).
            ctx = (await session.execute(query.with_for_update())).scalar_one_or_none()
            if ctx is None:
                return None

            # `updated_at` stays: it is when the thread was last spoken in, and the close
            # threshold, the router's ranking and the panel all read it as that.
            ctx.status = status
            if status == ContextStatus.CLOSED:
                ctx.closed_at = datetime.now(UTC)
            await session.commit()
            await session.refresh(ctx)

        return ctx

    async def touch(self, context_id: str) -> tuple[ConversationContext, bool] | None:
        """A message was routed into this context: it was just spoken in, and it is awake (MAG-12).

        Resets the idle clock the lifecycle reads, and brings a dormant context back to
        active. A closed one is reopened too: the scheduler can close a thread between the
        router listing it and this call, and the message is already on its way in.

        Returns the context and whether its status changed: the service publishes only then.
        """
        async with agent_session() as session:
            # Locked like the lifecycle's transition, so the status read here is the one that
            # will be overwritten: a stale "active" would leave a sleeping thread asleep.
            result = await session.execute(
                select(ConversationContext).where(ConversationContext.id == context_id).with_for_update()
            )
            ctx = result.scalar_one_or_none()
            if ctx is None:
                return None

            woke = ctx.status != ContextStatus.ACTIVE
            ctx.status = ContextStatus.ACTIVE
            ctx.closed_at = None
            ctx.updated_at = datetime.now(UTC)
            await session.commit()
            await session.refresh(ctx)

        return ctx, woke

    async def find_idle(self, statuses: list[ContextStatus], before: datetime) -> list[ConversationContext]:
        """The contexts of every user, in one of `statuses`, nobody has spoken in since `before` (MAG-12)."""
        async with agent_session() as session:
            result = await session.execute(
                select(ConversationContext)
                .where(ConversationContext.status.in_(statuses), ConversationContext.updated_at < before)
                .order_by(ConversationContext.updated_at.asc())
            )
            return list(result.scalars().all())

    async def find_to_encode(
        self,
        silent_before: datetime,
        now: datetime | None = None,
        limit: int = 20,
        offset: int = 0,
        user_id: str | None = None,
    ) -> list[ConversationContext]:
        """The threads (of `user_id` only, if given) with something to encode and silent since `silent_before` (MAG-15).

        « Something to encode » is a message after `encoded_up_to`; « silent » is the clock of the
        messages themselves, not `updated_at` (a routed message touches it before it is answered) nor
        the dormancy of MAG-12. A thread whose answer is still being written is not silent. The oldest
        come first and at most `limit` per call, from `offset`: the caller pages past the threads it cannot encode.
        """
        now = now or datetime.now(UTC)
        in_context = Message.context_id == ConversationContext.id
        recent = exists().where(in_context, Message.created_at >= silent_before)
        answering = exists().where(in_context, Message.turn_status == "running", Message.turn_lease_until > now)
        unencoded = exists().where(
            in_context,
            or_(ConversationContext.encoded_up_to.is_(None), Message.created_at > ConversationContext.encoded_up_to),
        )
        query = select(ConversationContext).where(
            ConversationContext.updated_at < silent_before, unencoded, ~recent, ~answering
        )
        if user_id is not None:
            query = query.where(ConversationContext.user_id == user_id)
        async with agent_session() as session:
            result = await session.execute(
                query.order_by(ConversationContext.updated_at.asc()).limit(limit).offset(offset)
            )
            return list(result.scalars().all())

    async def set_encoded(self, context_id: str, up_to: datetime, expected: datetime | None) -> bool:
        """Move a thread's encoding watermark to `up_to`, only if it still is `expected` (MAG-15).

        The compare is what keeps two passes (two pods, a pass cut off and started again) from
        both moving it. False when the thread is gone or another pass got there first. Nothing is
        published: the watermark is not something a client shows.
        """
        async with agent_session() as session:
            ctx = (
                await session.execute(
                    select(ConversationContext).where(ConversationContext.id == context_id).with_for_update()
                )
            ).scalar_one_or_none()
            if ctx is None or _as_utc(ctx.encoded_up_to) != _as_utc(expected):
                return False
            ctx.encoded_up_to = up_to
            await session.commit()
            return True

    async def set_summary(
        self, context_id: str, summary: str, covers_up_to: datetime | None = None
    ) -> ConversationContext | None:
        """Store a thread's summary and the instant it covers up to (MAG-11).

        `covers_up_to` is the last message the summary was written from, not the moment
        it was written: the model call takes a second, and the summary fires exactly when
        the user is likely to be typing again. Stamping "now" would mark a message that
        arrived mid-call as covered, and every later pass would skip it. `None` means now,
        for a caller with no message to point at.

        `updated_at` is deliberately left alone: a summary is written *about* the
        conversation, not *in* it, and the context router ranks contexts by how recently
        they were spoken in. Stamping it here would make a summarized thread look like
        the freshest one.
        """
        async with agent_session() as session:
            result = await session.execute(select(ConversationContext).where(ConversationContext.id == context_id))
            ctx = result.scalar_one_or_none()
            if ctx is None:
                return None

            ctx.summary = summary
            ctx.summary_updated_at = covers_up_to or datetime.now(UTC)
            await session.commit()
            await session.refresh(ctx)

        return ctx

    async def append_tool_call(self, context_id: str, tool_call: dict) -> None:
        async with agent_session() as session:
            result = await session.execute(select(ConversationContext).where(ConversationContext.id == context_id))
            ctx = result.scalar_one_or_none()
            if ctx is None:
                return

            log = list(ctx.tool_calls_log or [])
            log.append(tool_call)
            ctx.tool_calls_log = log
            ctx.updated_at = datetime.now(UTC)
            await session.commit()

    async def find_active(self, user_id: str) -> list[ConversationContext]:
        """Return active + dormant contexts (for Mind Panel)."""
        async with agent_session() as session:
            result = await session.execute(
                select(ConversationContext)
                .where(
                    ConversationContext.user_id == user_id,
                    ConversationContext.status.in_([ContextStatus.ACTIVE, ContextStatus.DORMANT]),
                )
                .order_by(ConversationContext.updated_at.desc())
            )
            return list(result.scalars().all())

    async def find_by_user(self, user_id: str) -> list[ConversationContext]:
        async with agent_session() as session:
            result = await session.execute(
                select(ConversationContext)
                .where(ConversationContext.user_id == user_id)
                .order_by(ConversationContext.created_at.desc())
            )
            return list(result.scalars().all())

    async def delete_by_user(self, user_id: str) -> int:
        """Remove every thread of one user, and return how many there were."""
        async with agent_session() as session:
            result = await session.execute(delete(ConversationContext).where(ConversationContext.user_id == user_id))
            await session.commit()
            return result.rowcount

    async def delete_with_messages(self, context_id: str, user_id: str) -> list[str] | None:
        """Remove one of the user's threads and its messages, and return the ids of the messages that went (MAG-342).

        `None` when the thread does not exist or is somebody else's: the caller answers 404 for
        both, so nobody learns which ids exist. Thread and messages go in one transaction, so a
        thread is never left empty, nor its messages orphaned.
        """
        async with agent_session() as session:
            ctx = (
                await session.execute(
                    select(ConversationContext).where(
                        ConversationContext.id == context_id, ConversationContext.user_id == user_id
                    )
                )
            ).scalar_one_or_none()
            if ctx is None:
                return None

            message_ids = list(
                (
                    await session.execute(
                        select(Message.id).where(Message.context_id == context_id, Message.user_id == user_id)
                    )
                )
                .scalars()
                .all()
            )
            await session.execute(delete(Message).where(Message.context_id == context_id, Message.user_id == user_id))
            await session.execute(delete(ConversationContext).where(ConversationContext.id == context_id))
            await session.commit()

        return message_ids

    async def get(self, context_id: str) -> ConversationContext | None:
        async with agent_session() as session:
            result = await session.execute(select(ConversationContext).where(ConversationContext.id == context_id))
            return result.scalar_one_or_none()


context_repo = ContextRepository()
