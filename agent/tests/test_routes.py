import json
from datetime import UTC, datetime, timedelta
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from app.container import container
from tests.prompt_helpers import stub_system_prompt
from app.db.models import Message
from app.llm.streaming import answer_message_id
from app.db.pending_action_model import PendingAction, PendingActionStatus

SCREENSHOT = "/9j/4AAQSkZJRgABAQ=="


class TestRoutes:
    def test_health_endpoint(self, client):
        """GET /health returns status ok and service name."""
        response = client.get("/health")

        assert response.status_code == 200

        data = response.json()
        assert data["status"] == "ok"
        assert data["service"] == "maggie-agent-hub"

    def test_chat_endpoint_requires_auth(self, client):
        """POST /chat without auth returns 401."""
        response = client.post("/chat", json={"message": "Hello"})
        assert response.status_code in (401, 403)

    @patch("app.api.chat_routes.message_service")
    @patch.object(container, "llm_gateway")
    def test_chat_endpoint_without_api_key(self, mock_gateway, mock_msg_repo, authed_client):
        """POST /chat without ANTHROPIC_API_KEY returns a not-configured message."""
        mock_gateway.client = None

        async def mock_chat(message, user_id, *, exclude_message_id=None, **_kwargs):
            assert exclude_message_id == "test"
            return {"response": "AI service is not configured.", "tool_calls": []}

        mock_gateway.chat = mock_chat

        fake_msg = Message(id="test", user_id="test-user", role="user", content="Hello")
        mock_msg_repo.create = AsyncMock(return_value=fake_msg)

        response = authed_client.post(
            "/chat",
            json={"message": "Hello"},
        )

        assert response.status_code == 200

        data = response.json()
        assert "not configured" in data["response"].lower()
        assert data["tool_calls"] == []

    @patch("app.api.chat_routes.context_summarizer")
    @patch("app.api.chat_routes.message_service")
    @patch.object(container, "llm_gateway")
    def test_chat_stores_the_answer_in_the_routed_thread(
        self, mock_gateway, mock_msg_repo, mock_summarizer, authed_client
    ):
        """Before MAG-13 both halves of this exchange lived outside every thread."""
        mock_gateway.chat = AsyncMock(
            return_value={"response": "C'est noté.", "tool_calls": [], "context_id": "ctx-1"}
        )
        stored = Message(id="msg-1", user_id="test-user", role="user", content="Hello")
        mock_msg_repo.create = AsyncMock(return_value=stored)
        mock_summarizer.maybe_summarize = AsyncMock(return_value=None)

        response = authed_client.post("/chat", json={"message": "Il me faut de la farine"})

        assert response.status_code == 200
        mock_msg_repo.create.assert_awaited_with(
            user_id="test-user",
            role="assistant",
            content="C'est noté.",
            context_id="ctx-1",
            blocks=None,
            ui_blocks=None,
            message_id=answer_message_id("msg-1"),
        )
        # And the thread is re-summarized, so the reply to it is routed against a summary
        # that knows about this exchange — what `POST /agent/proaction` already does.
        mock_summarizer.maybe_summarize.assert_awaited_once_with("ctx-1")

    @patch("app.api.chat_routes.context_summarizer")
    @patch("app.api.chat_routes.message_service")
    @patch.object(container, "llm_gateway")
    def test_chat_answer_is_stored_under_the_answer_id_of_the_message(
        self, mock_gateway, mock_msg_repo, mock_summarizer, authed_client
    ):
        """A work opened by this turn points at `answer_message_id(message)` (MAG-1100)."""
        mock_gateway.chat = AsyncMock(return_value={"response": "Je m'en occupe.", "tool_calls": []})
        mock_msg_repo.create = AsyncMock(
            return_value=Message(id="msg-42", user_id="test-user", role="user", content="Surveille")
        )
        mock_summarizer.maybe_summarize = AsyncMock(return_value=None)

        assert authed_client.post("/chat", json={"message": "Surveille"}).status_code == 200

        assistant_call = mock_msg_repo.create.await_args_list[-1]
        assert assistant_call.kwargs["role"] == "assistant"
        assert assistant_call.kwargs["message_id"] == answer_message_id("msg-42")

    @patch("app.api.chat_routes.context_summarizer")
    @patch("app.api.chat_routes.message_service")
    @patch.object(container, "llm_gateway")
    def test_chat_without_a_thread_summarizes_nothing(
        self, mock_gateway, mock_msg_repo, mock_summarizer, authed_client
    ):
        mock_gateway.chat = AsyncMock(return_value={"response": "C'est noté.", "tool_calls": []})
        stored = Message(id="msg-1", user_id="test-user", role="user", content="Hello")
        mock_msg_repo.create = AsyncMock(return_value=stored)
        mock_summarizer.maybe_summarize = AsyncMock()

        assert authed_client.post("/chat", json={"message": "Bonjour"}).status_code == 200

        mock_msg_repo.create.assert_awaited_with(
            user_id="test-user",
            role="assistant",
            content="C'est noté.",
            context_id=None,
            blocks=None,
            ui_blocks=None,
            message_id=answer_message_id("msg-1"),
        )
        mock_summarizer.maybe_summarize.assert_not_awaited()

    @patch("app.api.chat_routes.context_summarizer")
    @patch("app.api.chat_routes.message_service")
    @patch.object(container, "llm_gateway")
    def test_a_turn_the_model_never_answered_is_not_summarized(
        self, mock_gateway, mock_msg_repo, mock_summarizer, authed_client
    ):
        """The summary would be a second doomed call, with the user still waiting on this one."""
        mock_gateway.chat = AsyncMock(
            return_value={
                "response": "Pardon, je n'y arrive pas pour l'instant. Je réessaie dans un instant.",
                "tool_calls": [],
                "context_id": "ctx-1",
                "error": True,
            }
        )
        stored = Message(id="msg-1", user_id="test-user", role="user", content="Hello")
        mock_msg_repo.create = AsyncMock(return_value=stored)
        mock_summarizer.maybe_summarize = AsyncMock()

        assert authed_client.post("/chat", json={"message": "Bonjour"}).status_code == 200

        # Still stored in the thread — the question is already tagged, and an answer left
        # out would be an orphan the next summary reads as half an exchange.
        mock_msg_repo.create.assert_awaited_with(
            user_id="test-user",
            role="assistant",
            content="Pardon, je n'y arrive pas pour l'instant. Je réessaie dans un instant.",
            context_id="ctx-1",
            blocks=None,
            ui_blocks=None,
            message_id=answer_message_id("msg-1"),
        )
        mock_summarizer.maybe_summarize.assert_not_awaited()

    def test_an_empty_message_is_refused(self, authed_client):
        """A 422 naming the field beats « Désolé, une erreur est survenue » (MAG-13).

        An empty message has nothing to route and nothing to answer, and the model refuses
        a conversation whose only turn is an empty string — so neither chat route should
        reach it.
        """
        assert authed_client.post("/chat", json={"message": ""}).status_code == 422
        assert authed_client.post("/chat/stream", json={"message": ""}).status_code == 422

    @patch("app.api.chat_routes.context_summarizer")
    @patch("app.api.chat_routes.message_service")
    @patch.object(container, "llm_gateway")
    def test_the_screen_context_is_not_stored_in_the_question(
        self, mock_gateway, mock_msg_repo, mock_summarizer, authed_client
    ):
        """Recette refused the opposite: the shop page came back as the user's own bubble.

        The stored message is what `GET /messages`, the Mercure echo and the web chat all
        read, so the block has to stay out of it — and reach the model another way.
        """
        mock_gateway.chat = AsyncMock(return_value={"response": "C'est un concert.", "tool_calls": []})
        mock_msg_repo.create = AsyncMock(
            return_value=Message(id="msg-1", user_id="test-user", role="user", content="x")
        )
        mock_summarizer.maybe_summarize = AsyncMock()
        block = "[Contexte de l'écran]\nPage : https://dice.fm/event/x?utm_source=spam"

        response = authed_client.post(
            "/chat",
            json={"message": "De quoi parle cette page ?", "screen_context": block},
        )

        assert response.status_code == 200
        mock_msg_repo.create.assert_any_await(
            user_id="test-user", role="user", content="De quoi parle cette page ?", has_image=False
        )
        assert mock_gateway.chat.await_args.kwargs["screen_context"] == block
        assert mock_gateway.chat.await_args.args[0] == "De quoi parle cette page ?"

    @patch("app.api.chat_routes.context_summarizer")
    @patch("app.api.chat_routes.message_service")
    @patch.object(container, "llm_gateway")
    def test_a_code_alone_never_reaches_the_model_nor_the_stored_message(
        self, mock_gateway, mock_msg_repo, mock_summarizer, authed_client, caplog
    ):
        mock_gateway.chat = AsyncMock(return_value={"response": "Je ne prends pas les codes.", "tool_calls": []})
        mock_msg_repo.create = AsyncMock(
            return_value=Message(id="msg-1", user_id="test-user", role="user", content="x")
        )
        mock_summarizer.maybe_summarize = AsyncMock()

        with caplog.at_level("INFO"):
            response = authed_client.post("/chat", json={"message": "4821"})

        assert response.status_code == 200
        mock_msg_repo.create.assert_any_await(user_id="test-user", role="user", content="[masqué]", has_image=False)
        assert mock_gateway.chat.await_args.args[0] == "[masqué]"
        assert mock_gateway.chat.await_args.kwargs["screen_context"].startswith("[Message retenu]")
        assert "4821" not in repr(mock_gateway.chat.await_args)
        assert "4821" not in repr(mock_msg_repo.create.await_args_list)
        assert "4821" not in caplog.text

    @patch("app.api.chat_routes.context_summarizer")
    @patch("app.api.chat_routes.message_service")
    @patch.object(container, "llm_gateway")
    def test_a_reply_reaches_the_model_with_its_message_and_is_stored_as_said(
        self, mock_gateway, mock_msg_repo, mock_summarizer, authed_client
    ):
        """MAG-683: « c'est fait » dictated in the car answers one reminder, and only the words are kept."""
        mock_gateway.chat = AsyncMock(return_value={"response": "C'est noté.", "tool_calls": []})
        mock_msg_repo.create = AsyncMock(
            return_value=Message(id="msg-1", user_id="test-user", role="user", content="x")
        )
        mock_summarizer.maybe_summarize = AsyncMock()

        response = authed_client.post(
            "/chat",
            json={
                "message": "c'est fait",
                "in_reply_to": {"id": "n-1", "type": "task_reminder", "title": "Appeler le garage", "reminder_id": "r-9"},
            },
        )

        assert response.status_code == 200
        mock_msg_repo.create.assert_any_await(user_id="test-user", role="user", content="c'est fait", has_image=False)
        screen = mock_gateway.chat.await_args.kwargs["screen_context"]
        assert "[Réponse à un message de Maggie]" in screen
        assert "Appeler le garage" in screen
        assert "reminderId : r-9" in screen

    @patch("app.api.chat_routes.context_summarizer")
    @patch("app.api.chat_routes.message_service")
    @patch("app.llm.message_reply.classify_approval_reply", new_callable=AsyncMock, return_value="approve")
    @patch.object(container, "llm_gateway")
    def test_a_reply_to_a_validation_lets_the_model_decide_that_one_validation(
        self, mock_gateway, _classify, mock_msg_repo, mock_summarizer, authed_client
    ):
        mock_gateway.chat = AsyncMock(return_value={"response": "Fait.", "tool_calls": []})
        mock_msg_repo.create = AsyncMock(
            return_value=Message(id="msg-1", user_id="test-user", role="user", content="x")
        )
        mock_summarizer.maybe_summarize = AsyncMock()

        authed_client.post(
            "/chat",
            json={"message": "oui vas-y", "in_reply_to": {"id": "n-2", "type": "approval", "approval_id": "ap-7"}},
        )

        from app.llm.message_reply import _take_grant

        assert _take_grant("test-user", "ap-7") == "approve"
        assert _take_grant("test-user", "ap-8") is None

    @patch("app.api.chat_routes.context_summarizer")
    @patch("app.api.chat_routes.message_service")
    @patch("app.llm.message_reply.classify_approval_reply", new_callable=AsyncMock, return_value="other")
    @patch.object(container, "llm_gateway")
    def test_a_reply_with_a_condition_grants_no_decision(
        self, mock_gateway, _classify, mock_msg_repo, mock_summarizer, authed_client
    ):
        mock_gateway.chat = AsyncMock(return_value={"response": "Rien fait.", "tool_calls": []})
        mock_msg_repo.create = AsyncMock(
            return_value=Message(id="msg-1", user_id="test-user", role="user", content="x")
        )
        mock_summarizer.maybe_summarize = AsyncMock()

        authed_client.post(
            "/chat",
            json={"message": "oui mais à 15 h", "in_reply_to": {"id": "n-2", "type": "approval", "approval_id": "ap-9"}},
        )

        from app.llm.message_reply import _take_grant

        assert _take_grant("test-user", "ap-9") == "other"

    def test_a_reply_without_the_id_of_its_message_is_refused(self, authed_client):
        response = authed_client.post("/chat", json={"message": "oui", "in_reply_to": {"id": "", "title": "x"}})

        assert response.status_code == 422

    @patch("app.api.chat_routes.context_summarizer")
    @patch("app.api.chat_routes.message_service")
    @patch.object(container, "llm_gateway")
    def test_a_client_glueing_the_block_to_the_message_still_stores_the_question(
        self, mock_gateway, mock_msg_repo, mock_summarizer, authed_client
    ):
        """The installed app sends one string, and its copy must not dirty the history."""
        mock_gateway.chat = AsyncMock(return_value={"response": "Ok.", "tool_calls": []})
        mock_msg_repo.create = AsyncMock(
            return_value=Message(id="msg-1", user_id="test-user", role="user", content="x")
        )
        mock_summarizer.maybe_summarize = AsyncMock()
        block = "[Contexte de l'écran]\nApplication : Chrome (com.android.chrome)"

        assert (
            authed_client.post("/chat", json={"message": f"{block}\n\najoute ça à mon agenda"}).status_code
            == 200
        )

        mock_msg_repo.create.assert_any_await(user_id="test-user", role="user", content="ajoute ça à mon agenda", has_image=False)
        assert mock_gateway.chat.await_args.kwargs["screen_context"] == block

    @patch("app.api.chat_routes.message_service")
    @patch.object(container, "streaming_gateway")
    def test_the_streamed_route_stores_the_question_alone_too(
        self, mock_streaming, mock_msg_repo, authed_client
    ):
        """The overlay streams, so this is the route the refused bubble came from."""

        async def no_events(*_args, **_kwargs):
            if False:
                yield {}

        mock_streaming.chat_stream = MagicMock(side_effect=no_events)
        mock_msg_repo.create = AsyncMock(
            return_value=Message(id="msg-1", user_id="test-user", role="user", content="x")
        )
        block = "[Contexte de l'écran]\nPage : https://dice.fm/event/x?utm_source=spam"

        with authed_client.stream(
            "POST", "/chat/stream", json={"message": "c'est quoi ce produit ?", "screen_context": block}
        ) as response:
            assert response.status_code == 200
            response.read()

        # Published as it is stored, so the Mercure echo the other clients draw is clean too.
        stored = mock_msg_repo.create.await_args.kwargs
        assert (stored["role"], stored["content"]) == ("user", "c'est quoi ce produit ?")
        assert stored["has_image"] is False
        assert mock_streaming.chat_stream.call_args.kwargs["screen_context"] == block

    @pytest.mark.parametrize("spoken", [False, True])
    @patch("app.api.chat_routes.message_service")
    @patch.object(container, "streaming_gateway")
    def test_the_streamed_route_holds_a_labelled_code_spoken_or_written(
        self, mock_streaming, mock_msg_repo, spoken, authed_client
    ):
        async def no_events(*_args, **_kwargs):
            if False:
                yield {}

        mock_streaming.chat_stream = MagicMock(side_effect=no_events)
        mock_msg_repo.create = AsyncMock(
            return_value=Message(id="msg-1", user_id="test-user", role="user", content="x")
        )

        with authed_client.stream(
            "POST", "/chat/stream", json={"message": "mon code est 4821", "spoken": spoken}
        ) as response:
            assert response.status_code == 200
            response.read()

        assert mock_msg_repo.create.await_args.kwargs["content"] == "mon code est [masqué]"
        kwargs = mock_streaming.chat_stream.call_args.kwargs
        assert kwargs["screen_context"].startswith("[Message retenu]")
        assert "4821" not in repr(mock_streaming.chat_stream.call_args)

    @patch("app.api.chat_routes.context_summarizer")
    @patch("app.api.chat_routes.message_service")
    @patch.object(container, "llm_gateway")
    def test_a_screenshot_reaches_the_model_and_is_not_stored(
        self, mock_gateway, mock_msg_repo, mock_summarizer, authed_client
    ):
        """The picture lives for the turn (MAG-214): the stored row only says one was there."""
        mock_gateway.chat = AsyncMock(return_value={"response": "Une cafetière.", "tool_calls": []})
        stored = Message(id="msg-1", user_id="test-user", role="user", content="c'est quoi ?", has_image=True)
        mock_msg_repo.create = AsyncMock(return_value=stored)
        mock_summarizer.maybe_summarize = AsyncMock()

        response = authed_client.post(
            "/chat", json={"message": "c'est quoi ?", "image": {"media_type": "image/jpeg", "data": SCREENSHOT}}
        )

        assert response.status_code == 200
        mock_msg_repo.create.assert_any_await(user_id="test-user", role="user", content="c'est quoi ?", has_image=True)
        image = mock_gateway.chat.await_args.kwargs["image"]
        assert (image.media_type, image.data) == ("image/jpeg", SCREENSHOT)
        assert response.json()["messages"][0]["hasImage"] is True

    @patch("app.api.chat_routes.message_service")
    @patch.object(container, "streaming_gateway")
    def test_the_streamed_route_takes_the_screenshot_too(self, mock_streaming, mock_msg_repo, authed_client):
        async def no_events(*_args, **_kwargs):
            if False:
                yield {}

        mock_streaming.chat_stream = MagicMock(side_effect=no_events)
        mock_msg_repo.create = AsyncMock(
            return_value=Message(id="msg-1", user_id="test-user", role="user", content="x")
        )
        body = {"message": "c'est quoi ?", "image": {"media_type": "image/png", "data": SCREENSHOT}}

        with authed_client.stream("POST", "/chat/stream", json=body) as response:
            assert response.status_code == 200
            response.read()

        stored = mock_msg_repo.create.await_args.kwargs
        assert (stored["content"], stored["has_image"]) == ("c'est quoi ?", True)
        assert mock_streaming.chat_stream.call_args.kwargs["image"].media_type == "image/png"

    @patch("app.api.chat_routes.message_service")
    def test_a_bad_screenshot_is_refused_before_anything_is_stored(self, mock_msg_repo, authed_client):
        mock_msg_repo.create = AsyncMock()
        bad = [
            {"media_type": "image/gif", "data": SCREENSHOT},
            {"media_type": "image/jpeg", "data": "pas du base64 !"},
            {"media_type": "image/jpeg", "data": ""},
        ]

        for image in bad:
            for url in ("/chat", "/chat/stream"):
                assert authed_client.post(url, json={"message": "c'est quoi ?", "image": image}).status_code == 422

        mock_msg_repo.create.assert_not_awaited()

    def test_a_screenshot_needs_a_signed_in_user(self, client):
        body = {"message": "c'est quoi ?", "image": {"media_type": "image/jpeg", "data": SCREENSHOT}}

        assert client.post("/chat/stream", json=body).status_code in (401, 403)

    def test_proactions_endpoint_requires_auth(self, client):
        """GET /proactions without auth returns 401."""
        response = client.get("/proactions")
        assert response.status_code in (401, 403)

    def test_messages_endpoint_requires_auth(self, client):
        """GET /messages without auth returns 401."""
        response = client.get("/messages")
        assert response.status_code in (401, 403)

    @patch("app.api.message_routes.message_repo")
    def test_messages_with_before_param(self, mock_msg_repo, authed_client):
        """GET /messages?before=<id> calls find_before and returns messages."""
        fake_msg = Message(id="msg-1", user_id="test-user", role="user", content="Older message")
        mock_msg_repo.find_before = AsyncMock(return_value=[fake_msg])

        response = authed_client.get("/messages", params={"before": "msg-2"})

        assert response.status_code == 200
        data = response.json()
        assert len(data) == 1
        assert data[0]["id"] == "msg-1"
        mock_msg_repo.find_before.assert_called_once_with("test-user", before_id="msg-2", limit=20)

    @patch("app.api.message_routes.message_repo")
    def test_messages_with_limit_param(self, mock_msg_repo, authed_client):
        """GET /messages?limit=5 passes custom limit."""
        mock_msg_repo.find_recent = AsyncMock(return_value=[])

        response = authed_client.get("/messages", params={"limit": 5})

        assert response.status_code == 200
        mock_msg_repo.find_recent.assert_called_once_with("test-user", limit=5)

    def test_messages_search_requires_auth(self, client):
        """GET /messages/search without auth returns 401."""
        response = client.get("/messages/search", params={"q": "hello"})
        assert response.status_code in (401, 403)

    @patch("app.api.message_routes.message_repo")
    def test_messages_search(self, mock_msg_repo, authed_client):
        """GET /messages/search?q=hello returns matching messages."""
        fake_msg = Message(id="msg-1", user_id="test-user", role="assistant", content="Hello there!")
        mock_msg_repo.search = AsyncMock(return_value=[fake_msg])

        response = authed_client.get("/messages/search", params={"q": "hello"})

        assert response.status_code == 200
        data = response.json()
        assert len(data) == 1
        assert data[0]["content"] == "Hello there!"
        mock_msg_repo.search.assert_called_once_with("test-user", "hello", limit=20)

    def test_messages_search_without_query_returns_422(self, authed_client):
        """GET /messages/search without q param returns 422."""
        response = authed_client.get("/messages/search")
        assert response.status_code == 422

    def test_messages_context_requires_auth(self, client):
        """GET /messages/context without auth returns 401."""
        response = client.get("/messages/context", params={"around": "msg-1"})
        assert response.status_code in (401, 403)

    @patch("app.api.message_routes.message_repo")
    def test_messages_context(self, mock_msg_repo, authed_client):
        """GET /messages/context?around=<id> returns messages with targetIndex."""
        fake_msgs = [
            Message(id="msg-0", user_id="test-user", role="user", content="Before"),
            Message(id="msg-1", user_id="test-user", role="assistant", content="Target"),
            Message(id="msg-2", user_id="test-user", role="user", content="After"),
        ]
        mock_msg_repo.find_around = AsyncMock(return_value={"messages": fake_msgs, "targetIndex": 1})

        response = authed_client.get("/messages/context", params={"around": "msg-1"})

        assert response.status_code == 200
        data = response.json()
        assert len(data["messages"]) == 3
        assert data["targetIndex"] == 1
        assert data["messages"][1]["id"] == "msg-1"

    def test_messages_context_without_around_returns_422(self, authed_client):
        """GET /messages/context without around param returns 422."""
        response = authed_client.get("/messages/context")
        assert response.status_code == 422


def held_action(**overrides) -> PendingAction:
    """A pending action of `test-user`, with the fields the tests vary."""
    fields = {
        "id": "act-1",
        "user_id": "test-user",
        "tool_name": "delete_event",
        "arguments": {"eventId": "evt-1"},
        "source": "chat",
        "context_id": "ctx-1",
        "status": PendingActionStatus.PENDING,
        "created_at": datetime.now(UTC),
        "expires_at": datetime.now(UTC) + timedelta(hours=23),
    }
    fields.update(overrides)
    return PendingAction(**fields)


def answered(action: PendingAction, status: PendingActionStatus, result: str | None = None) -> PendingAction:
    """The same action as the repository hands it back once the answer is written."""
    return held_action(
        id=action.id,
        arguments=action.arguments,
        status=status,
        result=result,
        decided_at=datetime.now(UTC),
        expires_at=action.expires_at,
    )


class TestApprovals:

    @pytest.fixture(autouse=True)
    def writes_through_the_patched_repo(self):
        """`PendingActionService` writes through the repository the tests patch on the approval service."""
        from app.domain.approvals import pending, service

        class Forward:
            def __getattr__(self, name):
                return getattr(service.pending_action_repo, name)

        with (
            patch.object(pending, "pending_action_repo", Forward()),
            patch.object(pending.pending_action_service.publisher, "publish", new=AsyncMock()),
        ):
            yield
    @pytest.fixture(autouse=True)
    def fresh_approvals(self):
        container.__dict__.pop("approvals", None)
        yield
        container.__dict__.pop("approvals", None)

    @pytest.fixture(autouse=True)
    def recorded(self):
        with patch("app.domain.approvals.service.record_decision", AsyncMock()) as record:
            yield record

    def test_list_requires_auth(self, client):
        assert client.get("/approvals").status_code in (401, 403)

    def test_approve_requires_auth(self, client):
        assert client.post("/approvals/act-1/approve").status_code in (401, 403)

    def test_deny_requires_auth(self, client):
        assert client.post("/approvals/act-1/deny").status_code in (401, 403)

    @patch("app.api.approval_routes.pending_action_repo")
    def test_list_returns_the_users_pending_actions(self, mock_repo, authed_client):
        mock_repo.find_pending = AsyncMock(return_value=[held_action(), held_action(id="act-2")])

        response = authed_client.get("/approvals", params={"status": "pending"})

        assert response.status_code == 200
        assert [a["id"] for a in response.json()] == ["act-1", "act-2"]
        assert response.json()[0]["toolName"] == "delete_event"
        mock_repo.find_pending.assert_awaited_once_with("test-user")

    @patch("app.api.approval_routes.pending_action_repo")
    def test_list_serves_the_readable_summary_and_falls_back_to_the_action_label(self, mock_repo, authed_client):
        mock_repo.find_pending = AsyncMock(
            return_value=[
                held_action(summary="Supprimer l'événement « Test validation » — le 8 octobre à 10:00"),
                held_action(id="act-2", arguments={"id": "01KNZ8J6AGQ0K5D3WXYZ123456"}),
            ]
        )

        body = authed_client.get("/approvals", params={"status": "pending"}).json()

        assert body[0]["summary"] == "Supprimer l'événement « Test validation » — le 8 octobre à 10:00"
        assert body[1]["summary"] == "Supprimer l'événement"
        assert "01KNZ8J6AGQ0K5D3WXYZ123456" not in body[1]["summary"]

    def test_decided_list_requires_auth(self, client):
        assert client.get("/approvals", params={"status": "decided", "since": "2026-10-29T00:00:00Z"}).status_code in (
            401,
            403,
        )

    def test_decided_list_refuses_an_invalid_or_missing_date(self, authed_client):
        for params in ({"status": "decided", "since": "yesterday"}, {"status": "decided"}):
            assert authed_client.get("/approvals", params=params).status_code == 400

    @patch("app.api.approval_routes.pending_action_repo")
    def test_decided_list_serves_the_users_recent_decisions(self, mock_repo, authed_client):
        mock_repo.find_decided = AsyncMock(return_value=[held_action(id="act-9")])

        response = authed_client.get("/approvals", params={"status": "decided", "since": "2026-10-28T10:00:00Z"})

        assert response.status_code == 200
        assert [a["id"] for a in response.json()] == ["act-9"]
        user, since = mock_repo.find_decided.await_args.args
        assert user == "test-user"
        assert since.isoformat() == "2026-10-28T10:00:00+00:00"

    def test_list_refuses_a_status_it_does_not_serve(self, authed_client):
        assert authed_client.get("/approvals", params={"status": "approved"}).status_code == 422

    @patch.object(container, "llm_gateway")
    @patch("app.domain.approvals.service.pending_action_repo")
    def test_approve_another_users_action_is_a_404(self, mock_repo, mock_gateway, authed_client):
        mock_repo.get_for_user = AsyncMock(return_value=None)
        mock_gateway.tool_router.call_tool = AsyncMock()

        response = authed_client.post("/approvals/act-1/approve")

        assert response.status_code == 404
        mock_repo.get_for_user.assert_awaited_once_with("test-user", "act-1")
        mock_gateway.tool_router.call_tool.assert_not_awaited()

    @patch("app.domain.approvals.service.pending_action_repo")
    def test_deny_another_users_action_is_a_404(self, mock_repo, authed_client):
        mock_repo.get_for_user = AsyncMock(return_value=None)
        mock_repo.decide = AsyncMock()

        assert authed_client.post("/approvals/act-1/deny").status_code == 404
        mock_repo.decide.assert_not_awaited()

    @patch.object(container, "llm_gateway")
    @patch("app.domain.approvals.service.pending_action_repo")
    def test_approve_an_already_decided_action_is_a_409(self, mock_repo, mock_gateway, authed_client):
        mock_repo.get_for_user = AsyncMock(return_value=held_action(status=PendingActionStatus.DENIED))
        mock_gateway.tool_router.call_tool = AsyncMock()

        response = authed_client.post("/approvals/act-1/approve")

        assert response.status_code == 409
        mock_gateway.tool_router.call_tool.assert_not_awaited()

    @patch("app.domain.approvals.service.pending_action_repo")
    def test_deny_an_already_decided_action_is_a_409(self, mock_repo, authed_client):
        mock_repo.get_for_user = AsyncMock(return_value=held_action(status=PendingActionStatus.APPROVED))

        assert authed_client.post("/approvals/act-1/deny").status_code == 409

    @patch.object(container, "llm_gateway")
    @patch("app.domain.approvals.service.pending_action_repo")
    def test_approve_an_action_claimed_meanwhile_is_a_409_and_runs_nothing(self, mock_repo, mock_gateway, authed_client):
        """Two tabs clicking Autoriser: the one that loses the claim must not run the call."""
        mock_repo.get_for_user = AsyncMock(return_value=held_action())
        mock_repo.decide = AsyncMock(return_value=None)
        mock_gateway.tool_router.call_tool = AsyncMock()

        assert authed_client.post("/approvals/act-1/approve").status_code == 409
        mock_gateway.tool_router.call_tool.assert_not_awaited()

    @patch.object(container, "llm_gateway")
    @patch("app.domain.approvals.service.pending_action_repo")
    def test_approve_an_expired_action_is_a_410(self, mock_repo, mock_gateway, authed_client):
        overdue = held_action(expires_at=datetime.now(UTC) - timedelta(minutes=1))
        mock_repo.get_for_user = AsyncMock(return_value=overdue)
        mock_repo.decide = AsyncMock()
        mock_gateway.tool_router.call_tool = AsyncMock()

        response = authed_client.post("/approvals/act-1/approve")

        assert response.status_code == 410
        mock_repo.decide.assert_not_awaited()
        mock_gateway.tool_router.call_tool.assert_not_awaited()

    @patch.object(container, "llm_gateway")
    @patch("app.domain.approvals.service.pending_action_repo")
    def test_approve_an_action_the_scheduler_expired_is_a_410(self, mock_repo, mock_gateway, authed_client):
        mock_repo.get_for_user = AsyncMock(return_value=held_action(status=PendingActionStatus.EXPIRED))
        mock_gateway.tool_router.call_tool = AsyncMock()

        assert authed_client.post("/approvals/act-1/approve").status_code == 410
        mock_gateway.tool_router.call_tool.assert_not_awaited()

    @patch("app.domain.approvals.service.pending_action_repo")
    def test_deny_an_expired_action_is_a_410(self, mock_repo, authed_client):
        overdue = held_action(expires_at=datetime.now(UTC) - timedelta(minutes=1))
        mock_repo.get_for_user = AsyncMock(return_value=overdue)

        assert authed_client.post("/approvals/act-1/deny").status_code == 410

    @patch("app.domain.approvals.service.context_summarizer")
    @patch("app.domain.approvals.service.message_service")
    @patch("app.domain.approvals.service.run_tool_loop")
    @patch.object(container, "llm_gateway")
    @patch("app.domain.approvals.service.pending_action_repo")
    def test_approve_runs_the_frozen_arguments_records_the_outcome_and_announces_it(
        self, mock_repo, mock_gateway, mock_loop, mock_msg_repo, mock_summarizer, authed_client
    ):
        pending = held_action()
        approved = answered(pending, PendingActionStatus.APPROVED)
        settled = answered(pending, PendingActionStatus.APPROVED, '{"deleted": true}')
        mock_repo.get_for_user = AsyncMock(return_value=pending)
        mock_repo.decide = AsyncMock(return_value=approved)
        mock_repo.settle = AsyncMock(return_value=settled)
        mock_gateway.client = MagicMock()
        mock_gateway.tool_router.call_tool = AsyncMock(return_value='{"deleted": true}')
        mock_loop.return_value = {"response": "J'ai supprimé l'événement.", "tool_calls": []}
        mock_msg_repo.create = AsyncMock()
        mock_summarizer.maybe_summarize = AsyncMock()

        with patch.object(container, "system_prompt", stub_system_prompt([{"type": "text", "text": "system"}])):
            response = authed_client.post("/approvals/act-1/approve")

        assert response.status_code == 200
        assert response.json()["status"] == "approved"
        assert response.json()["result"] == '{"deleted": true}'
        mock_gateway.tool_router.call_tool.assert_awaited_once_with(
            "delete_event", {"eventId": "evt-1"}, "test-user", source="approval"
        )
        # Claimed before the call runs, outcome written after it.
        mock_repo.decide.assert_awaited_once_with("act-1", PendingActionStatus.APPROVED, None)
        mock_repo.settle.assert_awaited_once_with("act-1", PendingActionStatus.APPROVED, '{"deleted": true}')

        # The announcement: no tools, the validated call and its result in the prompt.
        mock_loop.assert_awaited_once()
        loop_args, loop_kwargs = mock_loop.call_args
        assert loop_args[2] is None
        prompt = loop_args[1][0]["content"]
        assert "L'utilisateur a validé delete_event" in prompt
        assert "evt-1" in prompt
        assert '{"deleted": true}' in prompt
        assert loop_kwargs["source"] == "approval"
        # Stored in the thread the action was asked in; message_repo publishes it on the chat topic.
        mock_msg_repo.create.assert_awaited_once_with(
            user_id="test-user", role="assistant", content="J'ai supprimé l'événement.", context_id="ctx-1"
        )
        mock_summarizer.maybe_summarize.assert_awaited_once_with("ctx-1")

    @patch("app.domain.approvals.service.message_service")
    @patch("app.domain.approvals.service.run_tool_loop")
    @patch.object(container, "llm_gateway")
    @patch("app.domain.approvals.service.pending_action_repo")
    def test_approve_marks_the_action_failed_when_the_tool_returns_an_error(
        self, mock_repo, mock_gateway, mock_loop, mock_msg_repo, authed_client
    ):
        error = json.dumps({"error": "Event not found"})
        pending = held_action(context_id=None)
        mock_repo.get_for_user = AsyncMock(return_value=pending)
        mock_repo.decide = AsyncMock(return_value=answered(pending, PendingActionStatus.APPROVED))
        mock_repo.settle = AsyncMock(return_value=answered(pending, PendingActionStatus.FAILED, error))
        mock_gateway.client = MagicMock()
        mock_gateway.tool_router.call_tool = AsyncMock(return_value=error)
        mock_loop.return_value = {"response": "Je n'ai pas pu le supprimer.", "tool_calls": []}
        mock_msg_repo.create = AsyncMock()

        with patch.object(container, "system_prompt", stub_system_prompt([])):
            response = authed_client.post("/approvals/act-1/approve")

        assert response.status_code == 200
        assert response.json()["status"] == "failed"
        mock_repo.settle.assert_awaited_once_with("act-1", PendingActionStatus.FAILED, error)
        # The failure is announced too: the user clicked and is owed an answer.
        mock_msg_repo.create.assert_awaited_once()

    @patch("app.domain.approvals.service.message_service")
    @patch("app.domain.approvals.service.run_tool_loop")
    @patch.object(container, "llm_gateway")
    @patch("app.domain.approvals.service.pending_action_repo")
    def test_approve_marks_the_action_failed_when_the_call_raises(
        self, mock_repo, mock_gateway, mock_loop, mock_msg_repo, authed_client
    ):
        pending = held_action()
        mock_repo.get_for_user = AsyncMock(return_value=pending)
        mock_repo.decide = AsyncMock(return_value=answered(pending, PendingActionStatus.APPROVED))
        mock_repo.settle = AsyncMock(return_value=answered(pending, PendingActionStatus.FAILED, "x"))
        mock_gateway.client = None
        mock_gateway.tool_router.call_tool = AsyncMock(side_effect=RuntimeError("boom"))

        response = authed_client.post("/approvals/act-1/approve")

        assert response.status_code == 200
        status = mock_repo.settle.await_args.args[1]
        assert status == PendingActionStatus.FAILED
        assert "boom" in mock_repo.settle.await_args.args[2]

    @patch("app.domain.approvals.service.message_service")
    @patch("app.domain.approvals.service.run_tool_loop")
    @patch.object(container, "llm_gateway")
    @patch("app.domain.approvals.service.pending_action_repo")
    def test_a_failing_announcement_does_not_fail_the_approval(
        self, mock_repo, mock_gateway, mock_loop, mock_msg_repo, authed_client
    ):
        pending = held_action()
        mock_repo.get_for_user = AsyncMock(return_value=pending)
        mock_repo.decide = AsyncMock(return_value=answered(pending, PendingActionStatus.APPROVED))
        mock_repo.settle = AsyncMock(return_value=answered(pending, PendingActionStatus.APPROVED, "{}"))
        mock_gateway.client = MagicMock()
        mock_gateway.tool_router.call_tool = AsyncMock(return_value="{}")
        mock_loop.side_effect = RuntimeError("API down")
        mock_msg_repo.create = AsyncMock()

        with patch.object(container, "system_prompt", stub_system_prompt([])):
            response = authed_client.post("/approvals/act-1/approve")
        assert response.status_code == 200
        mock_msg_repo.create.assert_not_awaited()

    @patch("app.domain.approvals.service.run_tool_loop")
    @patch.object(container, "llm_gateway")
    @patch("app.domain.approvals.service.pending_action_repo")
    def test_deny_records_the_refusal_without_running_anything(
        self, mock_repo, mock_gateway, mock_loop, authed_client
    ):
        pending = held_action()
        mock_repo.get_for_user = AsyncMock(return_value=pending)
        mock_repo.decide = AsyncMock(return_value=answered(pending, PendingActionStatus.DENIED))
        mock_gateway.tool_router.call_tool = AsyncMock()
        mock_loop.return_value = {"response": "x", "tool_calls": []}

        response = authed_client.post("/approvals/act-1/deny")

        assert response.status_code == 200
        assert response.json()["status"] == "denied"
        mock_repo.decide.assert_awaited_once_with("act-1", PendingActionStatus.DENIED, None)
        mock_gateway.tool_router.call_tool.assert_not_awaited()
        mock_loop.assert_not_awaited()

    @patch.object(container, "llm_gateway")
    @patch("app.domain.approvals.service.pending_action_repo")
    def test_approve_leaves_the_answer_in_the_thread_once_the_claim_is_won(
        self, mock_repo, mock_gateway, recorded, authed_client
    ):
        pending = held_action()
        approved = answered(pending, PendingActionStatus.APPROVED)
        mock_repo.get_for_user = AsyncMock(return_value=pending)
        mock_repo.decide = AsyncMock(return_value=approved)
        mock_repo.settle = AsyncMock(return_value=approved)
        mock_gateway.client = None
        mock_gateway.tool_router.call_tool = AsyncMock(return_value="{}")

        assert authed_client.post("/approvals/act-1/approve").status_code == 200

        recorded.assert_awaited_once_with(approved, "chat")

    @patch.object(container, "llm_gateway")
    @patch("app.domain.approvals.service.pending_action_repo")
    def test_the_channel_the_user_answered_on_is_kept(self, mock_repo, mock_gateway, recorded, authed_client):
        pending = held_action()
        approved = answered(pending, PendingActionStatus.APPROVED)
        mock_repo.get_for_user = AsyncMock(return_value=pending)
        mock_repo.decide = AsyncMock(return_value=approved)
        mock_repo.settle = AsyncMock(return_value=approved)
        mock_gateway.client = None
        mock_gateway.tool_router.call_tool = AsyncMock(return_value="{}")

        authed_client.post("/approvals/act-1/approve", params={"channel": "voice"})

        recorded.assert_awaited_once_with(approved, "voice")

    @patch.object(container, "llm_gateway")
    @patch("app.domain.approvals.service.pending_action_repo")
    def test_a_lost_claim_leaves_no_line(self, mock_repo, mock_gateway, recorded, authed_client):
        mock_repo.get_for_user = AsyncMock(return_value=held_action())
        mock_repo.decide = AsyncMock(return_value=None)

        assert authed_client.post("/approvals/act-1/approve").status_code == 409
        recorded.assert_not_awaited()

    @patch("app.domain.approvals.service.pending_action_repo")
    def test_an_unknown_channel_is_a_400_and_decides_nothing(self, mock_repo, recorded, authed_client):
        mock_repo.get_for_user = AsyncMock(return_value=held_action())
        mock_repo.decide = AsyncMock()

        assert authed_client.post("/approvals/act-1/approve", params={"channel": "fax"}).status_code == 400
        assert authed_client.post("/approvals/act-1/deny", params={"channel": "fax"}).status_code == 400
        mock_repo.decide.assert_not_awaited()
        recorded.assert_not_awaited()

    @patch("app.domain.approvals.service.pending_action_repo")
    def test_deny_leaves_the_refusal_in_the_thread(self, mock_repo, recorded, authed_client):
        pending = held_action()
        denied = answered(pending, PendingActionStatus.DENIED)
        mock_repo.get_for_user = AsyncMock(return_value=pending)
        mock_repo.decide = AsyncMock(return_value=denied)

        assert authed_client.post("/approvals/act-1/deny", params={"channel": "notification"}).status_code == 200

        recorded.assert_awaited_once_with(denied, "notification")

    @patch("app.domain.approvals.service.pending_action_repo")
    def test_a_refusal_lost_to_a_concurrent_answer_leaves_no_line(self, mock_repo, recorded, authed_client):
        mock_repo.get_for_user = AsyncMock(return_value=held_action())
        mock_repo.decide = AsyncMock(return_value=None)

        assert authed_client.post("/approvals/act-1/deny").status_code == 409
        recorded.assert_not_awaited()
