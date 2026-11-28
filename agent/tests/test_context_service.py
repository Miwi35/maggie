"""What writing a thread sets off — Mercure on the contexts topic — lives in the service (MAG-1064)."""

from app.db.context_model import ContextStatus
from app.db.context_repository import context_repo
from app.domain.conversation.contexts import context_service


class TestCreate:
    async def test_create_publishes_the_context(self, chat_db):
        ctx = await context_service.create("user-1", "Courses")

        chat_db.published.assert_awaited_once()
        topic, payload = chat_db.published.await_args.args
        assert topic == "/contexts/user-1"
        assert payload == ctx.to_dict()

    async def test_the_repository_alone_publishes_nothing(self, chat_db):
        await context_repo.create("user-1", "Courses")

        chat_db.published.assert_not_awaited()


class TestTouch:
    async def test_touch_publishes_only_a_change_of_status(self, chat_db):
        ctx = await context_service.create("user-1", "Courses")
        chat_db.published.reset_mock()

        await context_service.touch(str(ctx.id))
        chat_db.published.assert_not_awaited()

        await context_service.update_status(str(ctx.id), ContextStatus.DORMANT)
        chat_db.published.reset_mock()
        woken = await context_service.touch(str(ctx.id))

        assert woken.status == ContextStatus.ACTIVE
        chat_db.published.assert_awaited_once()
        assert chat_db.published.await_args.args[1]["status"] == "active"

    async def test_touch_of_an_unknown_context_publishes_nothing(self, chat_db):
        assert await context_service.touch("nope") is None
        chat_db.published.assert_not_awaited()


class TestUpdates:
    async def test_set_summary_publishes_the_updated_context(self, chat_db):
        ctx = await context_service.create("user-1", "Courses")
        chat_db.published.reset_mock()

        await context_service.set_summary(str(ctx.id), "Un résumé.")

        topic, payload = chat_db.published.await_args.args
        assert topic == "/contexts/user-1"
        assert payload["summary"] == "Un résumé."

    async def test_update_status_publishes_the_updated_context(self, chat_db):
        ctx = await context_service.create("user-1", "Courses")
        chat_db.published.reset_mock()

        await context_service.update_status(str(ctx.id), ContextStatus.CLOSED)

        topic, payload = chat_db.published.await_args.args
        assert topic == "/contexts/user-1"
        assert payload["status"] == "closed"

    async def test_an_update_of_an_unknown_context_publishes_nothing(self, chat_db):
        assert await context_service.set_summary("nope", "x") is None
        assert await context_service.update_status("nope", ContextStatus.CLOSED) is None
        chat_db.published.assert_not_awaited()


class TestDelete:
    async def test_delete_publishes_the_context_and_its_messages_deleted(self, chat_db):
        from app.db.message_repository import message_repo

        ctx = await context_service.create("user-1", "Courses")
        msg = await message_repo.create("user-1", "user", "Salut", str(ctx.id))
        chat_db.published.reset_mock()

        assert await context_service.delete_with_messages(str(ctx.id), "user-1") == 1

        published = [call.args for call in chat_db.published.await_args_list]
        assert published == [
            ("/contexts/user-1", {"id": str(ctx.id), "deleted": True}),
            ("/chat/user-1", {"deleted": True, "contextId": str(ctx.id), "messageIds": [msg.id]}),
        ]

    async def test_delete_of_another_users_thread_publishes_nothing(self, chat_db):
        ctx = await context_service.create("user-1", "Courses")
        chat_db.published.reset_mock()

        assert await context_service.delete_with_messages(str(ctx.id), "user-2") is None
        chat_db.published.assert_not_awaited()


class TestMercureDown:
    async def test_a_mercure_failure_never_fails_the_write(self, chat_db):
        chat_db.published.side_effect = RuntimeError("hub down")

        ctx = await context_service.create("user-1", "Courses")
        await context_service.touch(str(ctx.id))
        await context_service.update_status(str(ctx.id), ContextStatus.DORMANT)
        await context_service.set_summary(str(ctx.id), "Un résumé.")
        assert await context_service.delete_with_messages(str(ctx.id), "user-1") == 0

        assert await context_repo.get(str(ctx.id)) is None
