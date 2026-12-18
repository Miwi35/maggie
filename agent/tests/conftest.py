from collections.abc import Callable
from dataclasses import dataclass
from typing import Any
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch
from zoneinfo import ZoneInfo

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.ext.compiler import compiles

from app.api.routes import router
from app.auth import get_current_user_id


@pytest.fixture(autouse=True)
def no_last_exchange_lookup():
    """Keep the « last conversation » lookup (MAG-10) off the database in tests that only build a prompt.

    The prompt sources import the function by name, so that is where it is replaced; the tests of the
    lookup itself call `app.llm.last_exchange` directly and are not affected.
    """
    with patch("app.prompt_sources.last_exchange_section", AsyncMock(return_value="")):
        yield


@pytest.fixture(autouse=True)
def no_retry_delay():
    """A step the loop retries waits nothing when the provider gives no `retry-after` (MAG-971)."""
    with patch("app.config.settings.llm_retry_base_seconds", 0.0):
        yield


@pytest.fixture(autouse=True)
def nobody_is_technical():
    """Keep the account lookup (MAG-732) off the MCP client: unless a test says otherwise, every user is an owner."""
    with (
        patch("app.llm.client.is_technical_account", AsyncMock(return_value=False)),
        patch("app.memory.night.is_technical_account", AsyncMock(return_value=False)),
    ):
        yield


@pytest.fixture(autouse=True)
def no_duplicate_lookup(request):
    """Keep the « same message again » look-up (MAG-386) off the database in tests that mock the repository.

    Tests that run on `chat_db` keep the real rule; each gets fresh per-user locks, which bind
    to the event loop of the test that contended for them.
    """
    from app.llm import duplicates

    duplicates._locks.clear()
    if "chat_db" in request.fixturenames:
        yield
        return
    with (
        patch("app.api.chat_routes.find_duplicated_turn", AsyncMock(return_value=None)),
        patch("app.api.chat_routes.find_settled_answer", AsyncMock(return_value=None)),
    ):
        yield


@pytest.fixture(autouse=True)
def no_remembered_timezone_read():
    """A timezone read stays fresh for a minute (MAG-543): one test's read must not answer the next one's."""
    from app.domain.user import timezone as user_timezone

    user_timezone.read_at.clear()
    yield
    user_timezone.read_at.clear()


@pytest.fixture(autouse=True)
def paris_user_timezone():
    """Keep the user's timezone lookup (MAG-161) off the MCP server in tests that only build a prompt."""
    paris = AsyncMock(return_value=ZoneInfo("Europe/Paris"))
    # The working hours come with it (MAG-790): none read, so the defaults.
    no_work_hours = AsyncMock(return_value={})
    # So is the day context (MAG-811): no period read, no line.
    no_day_context = AsyncMock(return_value="")
    with (
        patch("app.llm.streaming.resolve_user_timezone", paris),
        patch("app.llm.gateway.resolve_user_timezone", paris),
        patch("app.prompt_sources.resolve_user_timezone", paris),
        patch("app.prompt_sources.resolve_work_hours", no_work_hours),
        patch("app.prompt_sources.resolve_day_context", no_day_context),
    ):
        yield


@pytest.fixture()
def client():
    """FastAPI test client with lifespan disabled to avoid MCP connection attempts."""
    test_app = FastAPI()
    test_app.include_router(router)

    with TestClient(test_app) as c:
        yield c


@pytest.fixture()
def authed_client():
    """FastAPI test client with auth dependency overridden to return 'test-user'."""
    test_app = FastAPI()
    test_app.include_router(router)
    test_app.dependency_overrides[get_current_user_id] = lambda: "test-user"

    with TestClient(test_app) as c:
        yield c


class _SyncSessionAsAsync:
    """Async-shaped facade over a sync SQLAlchemy session, so repositories run real SQL on SQLite."""

    def __init__(self, session):
        self._session = session

    def add(self, obj):
        self._session.add(obj)

    async def execute(self, stmt):
        return self._session.execute(stmt)

    async def commit(self):
        self._session.commit()

    async def refresh(self, obj):
        self._session.refresh(obj)

    async def delete(self, obj):
        self._session.delete(obj)

    async def __aenter__(self):
        return self

    async def __aexit__(self, *exc):
        self._session.close()


@dataclass
class ChatDb:
    """What a chat_db test needs: a session factory, and the Mercure publications to assert.

    `published` is what the context repository publishes; `chat_published` what the message repository does.
    """

    session: Callable[[], Any]
    published: AsyncMock
    chat_published: AsyncMock


@compiles(JSONB, "sqlite")
def _jsonb_as_json(type_, compiler, **kw):  # pragma: no cover — DDL only
    """Render a Postgres `JSONB` column as `JSON` when the dialect is SQLite.

    `tool_calls_log` is `JSONB` and SQLite has no such type, so the DDL compiler refuses
    to render it and `CREATE TABLE` raises. This is purely about the DDL: `JSONB` derives
    from SQLAlchemy's own `JSON`, so values are serialised through the dialect either
    way, and the repositories under test run exactly the queries they run in production.

    Registered at module scope on purpose — it is process-global state, and a fixture
    body would hide that while never undoing it.
    """
    return "JSON"


@pytest.fixture()
def chat_db():
    """In-memory database behind the context and message repositories (real queries, no mocks)."""
    from sqlalchemy import create_engine
    from sqlalchemy.orm import sessionmaker
    from sqlalchemy.pool import StaticPool

    from app.db.context_model import ConversationContext
    from app.db.models import Message

    engine = create_engine("sqlite://", poolclass=StaticPool, connect_args={"check_same_thread": False})
    ConversationContext.__table__.create(engine)
    Message.__table__.create(engine)
    factory = sessionmaker(engine, expire_on_commit=False)

    def open_session():
        return _SyncSessionAsAsync(factory())

    published = AsyncMock()
    chat_published = AsyncMock()
    with (
        patch("app.db.context_repository.agent_session", open_session),
        patch("app.db.message_repository.agent_session", open_session),
        patch("app.domain.conversation.contexts.context_service.publisher.publish", new=published),
        patch("app.domain.conversation.service.message_service.publisher.publish", new=chat_published),
    ):
        yield ChatDb(session=open_session, published=published, chat_published=chat_published)
    engine.dispose()


@dataclass
class PendingDb:
    """What a pending_db test needs: the session factory, and the Mercure publication to assert."""

    session: Callable[[], Any]
    published: AsyncMock


@pytest.fixture()
def pending_db():
    """In-memory database behind the pending action repository (real queries, no mocks)."""
    from sqlalchemy import create_engine
    from sqlalchemy.orm import sessionmaker
    from sqlalchemy.pool import StaticPool

    from app.db.pending_action_model import PendingAction
    from app.domain.approvals.pending import pending_action_service

    engine = create_engine("sqlite://", poolclass=StaticPool, connect_args={"check_same_thread": False})
    PendingAction.__table__.create(engine)
    factory = sessionmaker(engine, expire_on_commit=False)

    def open_session():
        return _SyncSessionAsAsync(factory())

    published = AsyncMock()
    with (
        patch("app.db.pending_action_repository.agent_session", open_session),
        patch.object(pending_action_service.publisher, "publish", new=published),
    ):
        yield PendingDb(session=open_session, published=published)
    engine.dispose()


@pytest.fixture()
def work_db():
    """In-memory database behind the work repository (real queries), the Mercure publication mocked (MAG-1081)."""
    from sqlalchemy import create_engine
    from sqlalchemy.orm import sessionmaker
    from sqlalchemy.pool import StaticPool

    from app.db.work_model import Work
    from app.domain.work.service import work_service

    engine = create_engine("sqlite://", poolclass=StaticPool, connect_args={"check_same_thread": False})
    Work.__table__.create(engine)
    factory = sessionmaker(engine, expire_on_commit=False)

    def open_session():
        return _SyncSessionAsAsync(factory())

    published = AsyncMock()
    with (
        patch("app.db.work_repository.agent_session", open_session),
        patch.object(work_service.publisher, "publish", new=published),
        patch("app.domain.work.service.proactions_api.schedule", AsyncMock(return_value=SimpleNamespace(id="p-1"))),
        patch("app.domain.work.service.proactions_api.cancel", AsyncMock()),
    ):
        yield PendingDb(session=open_session, published=published)
    engine.dispose()


@pytest.fixture()
def agent_db(tmp_path):
    """In-memory database behind the memory, instruction, skill and rule version repositories (real queries, no mocks).
    The skills' files go to a folder of the test, with no bucket."""
    from sqlalchemy import create_engine
    from sqlalchemy.orm import sessionmaker
    from sqlalchemy.pool import StaticPool

    from app.db.instruction_model import Instruction
    from app.db.memory_index_model import MemoryOutbox
    from app.db.memory_model import Memory
    from app.db.rule_version_model import RuleVersion
    from app.db.skill_model import Skill
    from app.db.turn_review_model import TurnReview
    from app.skills.store import skill_files

    engine = create_engine("sqlite://", poolclass=StaticPool, connect_args={"check_same_thread": False})
    Memory.__table__.create(engine)
    Instruction.__table__.create(engine)
    Skill.__table__.create(engine)
    MemoryOutbox.__table__.create(engine)
    RuleVersion.__table__.create(engine)
    TurnReview.__table__.create(engine)
    factory = sessionmaker(engine, expire_on_commit=False)

    def open_session():
        return _SyncSessionAsAsync(factory())

    with (
        patch("app.db.memory_repository.agent_session", open_session),
        patch("app.db.rule_version_repository.agent_session", open_session),
        patch("app.db.instruction_repository.agent_session", open_session),
        patch("app.db.skill_repository.agent_session", open_session),
        patch("app.db.memory_index_repository.agent_session", open_session),
        patch.object(skill_files, "root", tmp_path / "skills-root"),
        patch.object(skill_files, "bucket", None),
        patch("app.domain.instructions.service.instruction_service.publisher.publish", new=AsyncMock()),
    ):
        yield factory
    engine.dispose()


@pytest.fixture(autouse=True)
def no_journal_write(request):
    """Keep the journal (MAG-688) off the database in tests that run a planning, a proaction or a chat turn for something else.

    Tests that run on `journal_db` keep the real repository.
    """
    if "journal_db" in request.fixturenames:
        yield
        return
    from app.db.journal_model import JournalRun

    with (
        patch("app.db.journal_repository.journal_repo.record_planning", AsyncMock(return_value=JournalRun(id="j"))),
        patch("app.db.journal_repository.journal_repo.record_proaction", AsyncMock(return_value=JournalRun(id="j"))),
        # Every streamed chat turn is kept too (MAG-995).
        patch("app.db.journal_repository.journal_repo.record_chat", AsyncMock(return_value=JournalRun(id="j"))),
        # And every night pass of the memory (MAG-1084).
        patch("app.db.journal_repository.journal_repo.record_night", AsyncMock(return_value=JournalRun(id="j"))),
    ):
        yield


@pytest.fixture(autouse=True)
def no_rule_versions_read(request):
    """Keep the read of the rule versions a turn runs with (MAG-1080) off the database in tests that run a turn.

    Tests that run on `agent_db` keep the real read.
    """
    if "agent_db" in request.fixturenames:
        yield
        return
    with patch("app.domain.rules.versions.active_versions", AsyncMock(return_value=None)):
        yield


@pytest.fixture(autouse=True)
def no_provider_state_write(request):
    """Keep the provider status (MAG-727) off the database in tests that call the model for something else."""
    if "provider_db" in request.fixturenames:
        yield
        return
    with (
        patch("app.db.provider_state_repository.provider_state_repo.mark_down", AsyncMock()),
        patch("app.db.provider_state_repository.provider_state_repo.mark_ok", AsyncMock()),
    ):
        yield


@pytest.fixture()
def provider_db():
    """In-memory database behind the provider status repository (real queries, no mocks)."""
    from sqlalchemy import create_engine
    from sqlalchemy.orm import sessionmaker
    from sqlalchemy.pool import StaticPool

    from app.db.provider_state_model import ProviderState

    engine = create_engine("sqlite://", poolclass=StaticPool, connect_args={"check_same_thread": False})
    ProviderState.__table__.create(engine)
    factory = sessionmaker(engine, expire_on_commit=False)

    def open_session():
        return _SyncSessionAsAsync(factory())

    with patch("app.db.provider_state_repository.agent_session", open_session):
        yield factory
    engine.dispose()


@pytest.fixture()
def journal_db():
    """In-memory database behind the journal repository (real queries, no mocks)."""
    from sqlalchemy import create_engine
    from sqlalchemy.orm import sessionmaker
    from sqlalchemy.pool import StaticPool

    from app.db.journal_model import JournalRun

    engine = create_engine("sqlite://", poolclass=StaticPool, connect_args={"check_same_thread": False})
    JournalRun.__table__.create(engine)
    factory = sessionmaker(engine, expire_on_commit=False)

    def open_session():
        return _SyncSessionAsAsync(factory())

    with patch("app.db.journal_repository.agent_session", open_session):
        yield factory
    engine.dispose()


@pytest.fixture()
def photo_bucket():
    """The in-memory bucket behind the chat's photos (MAG-1102) and the route that serves its signed URLs."""
    from app.memory.bucket import FakeBucket

    fake = FakeBucket()
    with (
        patch("app.llm.photos.memory_service", SimpleNamespace(bucket=fake)),
        patch("app.api.voice_routes.memory_service", SimpleNamespace(bucket=fake)),
    ):
        yield fake
