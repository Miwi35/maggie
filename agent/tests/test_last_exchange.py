"""Maggie knowing when the conversation last happened (MAG-10)."""

from datetime import UTC, datetime, timedelta
from unittest.mock import AsyncMock, MagicMock, patch
from zoneinfo import ZoneInfo

from tests.prompt_helpers import system_prompt_with, stub_system_prompt
from app.skills.index import MOMENT_CHAT
from app.container import Container
from app.db.context_model import ConversationContext
from app.db.message_repository import message_repo
from app.db.models import Message
from app.llm.gateway import LLMGateway
from app.llm.last_exchange import last_exchange_section
from app.llm.streaming import StreamingGateway
from app.memory.agent_memory import MemoryBlocks
from app.personality.engine import last_exchange_line, unanswered_line


async def _write(
    chat_db,
    content: str,
    minutes_ago: int,
    *,
    user_id: str = "user-1",
    role: str = "user",
    context_id: str | None = None,
    message_id: str | None = None,
) -> str:
    async with chat_db.session() as session:
        message = Message(
            user_id=user_id,
            role=role,
            content=content,
            context_id=context_id,
            created_at=datetime.now(UTC) - timedelta(minutes=minutes_ago),
        )
        if message_id:
            message.id = message_id
        session.add(message)
        await session.commit()
        return message.id


async def _context(chat_db, label: str) -> str:
    async with chat_db.session() as session:
        context = ConversationContext(user_id="user-1", label=label)
        session.add(context)
        await session.commit()
        return context.id


class TestFindLast:
    async def test_returns_the_newest_message_whatever_its_role(self, chat_db):
        await _write(chat_db, "Il me faut de la farine", 30)
        await _write(chat_db, "C'est noté", 20, role="assistant")

        last = await message_repo.find_last("user-1")

        assert last is not None
        assert last.content == "C'est noté"

    async def test_skips_the_message_being_answered(self, chat_db):
        await _write(chat_db, "Hier soir", 600, role="assistant")
        await _write(chat_db, "Salut", 0, message_id="current")

        last = await message_repo.find_last("user-1", exclude_id="current")

        assert last is not None
        assert last.content == "Hier soir"

    async def test_another_users_messages_do_not_count(self, chat_db):
        await _write(chat_db, "Pas à lui", 5, user_id="user-2")

        assert await message_repo.find_last("user-1") is None

    async def test_a_user_with_no_message_has_no_last_one(self, chat_db):
        assert await message_repo.find_last("user-1") is None


PARIS = ZoneInfo("Europe/Paris")


class TestLastExchangeLineAroundClockChanges:
    """« il y a N h » is the real elapsed time, whatever the wall clock did in between (MAG-610)."""

    def test_the_night_the_clocks_go_back_counts_the_extra_hour(self):
        last = datetime(2026, 10, 24, 23, 51, tzinfo=PARIS)
        now = datetime(2026, 10, 25, 8, 51, tzinfo=PARIS)

        line = last_exchange_line(last, now=now)

        assert line == "Dernière conversation : hier à 23h51 (il y a 10h)."

    def test_the_night_the_clocks_go_forward_drops_the_missing_hour(self):
        last = datetime(2026, 3, 28, 23, 51, tzinfo=PARIS)
        now = datetime(2026, 3, 29, 8, 51, tzinfo=PARIS)

        line = last_exchange_line(last, now=now)

        assert line == "Dernière conversation : hier à 23h51 (il y a 8h)."

    def test_a_gap_without_clock_change_is_unchanged(self):
        last = datetime(2026, 7, 14, 23, 51, tzinfo=PARIS)
        now = datetime(2026, 7, 15, 8, 51, tzinfo=PARIS)

        assert "(il y a 9h)" in last_exchange_line(last, now=now)

    def test_instants_given_in_utc_give_the_same_answer(self):
        last = datetime(2026, 10, 24, 21, 51, tzinfo=UTC)
        now = datetime(2026, 10, 25, 7, 51, tzinfo=UTC)

        assert last_exchange_line(last, now=now) == "Dernière conversation : hier à 23h51 (il y a 10h)."


class TestYesterdayInTheUsersTimezone:
    def test_yesterday_is_counted_in_the_users_timezone(self):
        new_york = ZoneInfo("America/New_York")
        last = datetime(2026, 11, 10, 23, 30, tzinfo=new_york)
        now = datetime(2026, 11, 11, 7, 0, tzinfo=new_york)

        assert "hier à 23h30" in last_exchange_line(last, now=now, tz=new_york)
        assert "aujourd'hui" in last_exchange_line(last, now=now)


class TestFindUnanswered:
    async def test_her_messages_after_the_answer_to_his_last_one_count(self, chat_db):
        await _write(chat_db, "Question", 50)
        await _write(chat_db, "Réponse", 49, role="assistant")
        await _write(chat_db, "Rappel", 30, role="assistant")
        await _write(chat_db, "Digest", 10, role="assistant")

        found = await message_repo.find_unanswered("user-1")

        assert [m.content for m in found] == ["Rappel", "Digest"]

    async def test_the_answer_to_his_message_does_not_count(self, chat_db):
        await _write(chat_db, "Question", 50)
        await _write(chat_db, "Réponse", 49, role="assistant")

        assert await message_repo.find_unanswered("user-1") == []

    async def test_his_reply_resets_the_count(self, chat_db):
        await _write(chat_db, "Rappel 1", 50, role="assistant")
        await _write(chat_db, "Rappel 2", 40, role="assistant")
        await _write(chat_db, "Merci", 30)

        assert await message_repo.find_unanswered("user-1") == []

    async def test_without_a_message_from_him_all_of_hers_count(self, chat_db):
        await _write(chat_db, "Rappel 1", 50, role="assistant")
        await _write(chat_db, "Rappel 2", 40, role="assistant")

        assert len(await message_repo.find_unanswered("user-1")) == 2

    async def test_the_message_being_answered_is_skipped(self, chat_db):
        await _write(chat_db, "Ancien", 60)
        await _write(chat_db, "Réponse", 59, role="assistant")
        await _write(chat_db, "Rappel 1", 50, role="assistant")
        await _write(chat_db, "Rappel 2", 40, role="assistant")
        await _write(chat_db, "Salut", 0, message_id="current")

        found = await message_repo.find_unanswered("user-1", exclude_id="current")

        assert [m.content for m in found] == ["Rappel 1", "Rappel 2"]

    async def test_another_users_messages_do_not_count(self, chat_db):
        await _write(chat_db, "Rappel 1", 50, role="assistant", user_id="user-2")
        await _write(chat_db, "Rappel 2", 40, role="assistant", user_id="user-2")

        assert await message_repo.find_unanswered("user-1") == []


class TestUnansweredLine:
    def test_the_line_says_how_many_and_since_when(self):
        now = datetime(2026, 11, 20, 14, 0, tzinfo=ZoneInfo("Europe/Paris"))

        today = unanswered_line(3, now - timedelta(hours=2), now=now)
        earlier = unanswered_line(2, now - timedelta(days=1, hours=1), now=now)

        assert today == "Il n'a pas répondu à tes 3 derniers messages ; le premier date d'aujourd'hui à 12h00 (il y a 2h)."
        assert "le premier date de hier à 13h00 (il y a 25h)" in earlier

    def test_the_gap_crosses_a_clock_change_in_utc(self):
        paris = ZoneInfo("Europe/Paris")
        first = datetime(2026, 10, 24, 23, 0, tzinfo=paris)
        now = datetime(2026, 10, 25, 9, 0, tzinfo=paris)

        assert "(il y a 11h)" in unanswered_line(2, first, now=now)


class TestLastExchangeSection:
    async def test_the_line_carries_the_gap_and_the_thread_label(self, chat_db):
        context_id = await _context(chat_db, "Menus de la semaine")
        await _write(chat_db, "On mange quoi ?", 90, context_id=context_id)

        section = await last_exchange_section("user-1")

        assert section.startswith("\nDernière conversation : ")
        assert "(il y a 1h30)" in section
        assert section.endswith(", sujet : Menus de la semaine.")

    async def test_a_message_without_thread_has_no_topic(self, chat_db):
        await _write(chat_db, "Salut", 10)

        section = await last_exchange_section("user-1")

        assert "(il y a 10 min)" in section
        assert "sujet" not in section

    async def test_the_message_being_answered_is_not_the_last_conversation(self, chat_db):
        await _write(chat_db, "Hier soir", 600)
        await _write(chat_db, "Salut", 0, message_id="current")

        section = await last_exchange_section("user-1", exclude_message_id="current")

        assert "(il y a 10h)" in section

    async def test_a_first_conversation_adds_nothing(self, chat_db):
        assert await last_exchange_section("user-1") == ""

    async def test_a_first_message_adds_nothing(self, chat_db):
        """Only the message being answered exists: there is no earlier conversation to mention."""
        await _write(chat_db, "Bonjour", 0, message_id="current")

        assert await last_exchange_section("user-1", exclude_message_id="current") == ""

    async def test_an_unreadable_thread_costs_the_topic_not_the_line(self, chat_db):
        await _write(chat_db, "Salut", 10, context_id="gone")

        with patch("app.llm.last_exchange.context_repo") as contexts:
            contexts.get = AsyncMock(side_effect=RuntimeError("boom"))
            section = await last_exchange_section("user-1")

        assert "(il y a 10 min)" in section
        assert "sujet" not in section

    async def test_two_unanswered_messages_add_the_line(self, chat_db):
        await _write(chat_db, "Question", 90)
        await _write(chat_db, "Réponse", 89, role="assistant")
        await _write(chat_db, "Rappel 1", 60, role="assistant")
        await _write(chat_db, "Rappel 2", 30, role="assistant")

        section = await last_exchange_section("user-1")

        assert "Dernière conversation" in section
        assert "Il n'a pas répondu à tes 2 derniers messages ; le premier date d'aujourd'hui" in section
        assert section.index("Dernière conversation") < section.index("Il n'a pas répondu")

    async def test_one_unanswered_message_adds_nothing(self, chat_db):
        await _write(chat_db, "Question", 90)
        await _write(chat_db, "Réponse", 89, role="assistant")
        await _write(chat_db, "Rappel", 30, role="assistant")

        assert "Il n'a pas répondu" not in await last_exchange_section("user-1")

    async def test_a_failing_count_costs_the_line_not_the_last_exchange(self, chat_db):
        await _write(chat_db, "Salut", 10)

        with patch.object(message_repo, "find_unanswered", AsyncMock(side_effect=RuntimeError("boom"))):
            section = await last_exchange_section("user-1")

        assert "(il y a 10 min)" in section
        assert "Il n'a pas répondu" not in section

    async def test_a_database_failure_costs_the_line_not_the_answer(self):
        with patch.object(message_repo, "find_last", AsyncMock(side_effect=RuntimeError("boom"))):
            assert await last_exchange_section("user-1") == ""


def _streaming_gateway() -> StreamingGateway:
    gateway = Container().streaming_gateway
    gateway.system_prompt = system_prompt_with(
        personality=MagicMock(get_system_prompt=AsyncMock(return_value="Tu es Maggie.")),
        agent_memory=MagicMock(blocks=AsyncMock(return_value=MemoryBlocks())),
    )
    return gateway


def _llm_gateway() -> LLMGateway:
    gateway = Container().llm_gateway
    gateway.system_prompt = system_prompt_with(
        personality=MagicMock(get_system_prompt=AsyncMock(return_value="Tu es Maggie.")),
        agent_memory=MagicMock(blocks=AsyncMock(return_value=MemoryBlocks())),
    )
    return gateway


class TestSystemPrompts:
    """The paths that speak to the user each put the line in the volatile block."""

    async def test_a_streamed_answer_knows_the_last_conversation(self, chat_db):
        await _write(chat_db, "Hier soir", 600, role="assistant")
        await _write(chat_db, "Salut", 0, message_id="current")

        with (
            patch("app.prompt_sources.last_exchange_section", last_exchange_section),
            patch("app.llm.contexts.context_repo") as contexts, patch("app.llm.contexts.context_service", contexts),
            patch("app.prompt_sources.skill_index") as skills,
        ):
            contexts.find_active = AsyncMock(return_value=[])
            skills.get_skills_index.return_value = ""
            skills.skills_for_moment.return_value = ""
            skills.refresh = AsyncMock()
            blocks = await _streaming_gateway().system_prompt.build(
                "user-1", exclude_message_id="current", moment=MOMENT_CHAT
            )

        assert "Dernière conversation : " in blocks[1]["text"]
        assert "(il y a 10h)" in blocks[1]["text"]
        assert "Dernière conversation" not in blocks[0]["text"]
        assert "il est " in blocks[1]["text"]

    async def test_a_proaction_knows_it_too(self, chat_db):
        await _write(chat_db, "Hier soir", 600, role="assistant")

        with (
            patch("app.prompt_sources.last_exchange_section", last_exchange_section),
            patch("app.llm.contexts.context_repo") as contexts, patch("app.llm.contexts.context_service", contexts),
            patch("app.prompt_sources.skill_index") as skills,
        ):
            contexts.find_active = AsyncMock(return_value=[])
            skills.get_skills_index.return_value = ""
            skills.skills_for_moment.return_value = ""
            skills.refresh = AsyncMock()
            blocks = await _llm_gateway().system_prompt.build("user-1", preamble="\n\nTu es en mode proaction.")

        assert "(il y a 10h)" in blocks[1]["text"]
        assert blocks[1]["text"].endswith("Tu es en mode proaction.")

    async def test_a_proaction_knows_it_was_left_unanswered(self, chat_db):
        await _write(chat_db, "Rappel 1", 120, role="assistant")
        await _write(chat_db, "Rappel 2", 60, role="assistant")

        with (
            patch("app.prompt_sources.last_exchange_section", last_exchange_section),
            patch("app.llm.contexts.context_repo") as contexts, patch("app.llm.contexts.context_service", contexts),
            patch("app.prompt_sources.skill_index") as skills,
        ):
            contexts.find_active = AsyncMock(return_value=[])
            skills.get_skills_index.return_value = ""
            skills.skills_for_moment.return_value = ""
            skills.refresh = AsyncMock()
            blocks = await _llm_gateway().system_prompt.build("user-1", preamble="\n\nTu es en mode proaction.")

        assert "Il n'a pas répondu à tes 2 derniers messages" in blocks[1]["text"]

    async def test_the_streamed_run_excludes_the_message_it_is_answering(self):
        gateway = _streaming_gateway()
        gateway.client = MagicMock()
        gateway.system_prompt = stub_system_prompt([])
        gateway.system_prompt.build = AsyncMock(side_effect=RuntimeError("stop here"))
        gateway._resolve_context = AsyncMock(return_value=None)
        gateway.tool_router = MagicMock(get_tool_definitions=AsyncMock(return_value=[]))

        with patch("app.llm.streaming.build_history", AsyncMock(return_value=[])):
            try:
                async for _ in gateway.chat_stream("Salut", "user-1", "msg-42"):
                    pass
            except RuntimeError:
                pass

        assert gateway.system_prompt.build.await_args.kwargs["exclude_message_id"] == "msg-42"

    async def test_the_sync_chat_excludes_the_message_it_is_answering(self):
        gateway = _llm_gateway()
        gateway.client = MagicMock()
        gateway.tool_router = MagicMock(get_tool_definitions=AsyncMock(return_value=[]))
        gateway.system_prompt = stub_system_prompt([])

        with (
            patch("app.llm.gateway.run_tool_loop", AsyncMock(return_value={"response": "ok", "tool_calls": []})),
            patch("app.llm.gateway.route_message", AsyncMock(return_value=None)),
            patch("app.llm.gateway.build_history", AsyncMock(return_value=[{"role": "user", "content": "Salut"}])),
        ):
            await gateway.chat("Salut", "user-1", exclude_message_id="msg-42")

        assert gateway.system_prompt.build.await_args.kwargs["exclude_message_id"] == "msg-42"
