"""Writing a conversation thread, then telling the Mind panel through Mercure (MAG-1064).

The repository only does the SQL; what a stored thread sets off lives here.
"""

import logging
from datetime import datetime

from app.db.context_model import ContextStatus, ConversationContext
from app.db.context_repository import context_repo
from app.llm.photos import delete_photos
from app.mercure import topics
from app.mercure.publisher import MercurePublisher

logger = logging.getLogger(__name__)


class ContextService:
    """Every thread write is published on the user's contexts topic (app.mercure.topics).

    A Mercure failure is logged and never fails the write. Reads stay on `context_repo`.
    """

    def __init__(self):
        self.publisher = MercurePublisher()

    async def create(self, user_id: str, label: str) -> ConversationContext:
        ctx = await context_repo.create(user_id, label)
        await self._publish_context(ctx, "Failed to publish context to Mercure")
        return ctx

    async def update_status(
        self, context_id: str, status: ContextStatus, idle_before: datetime | None = None
    ) -> ConversationContext | None:
        """Move a thread to `status` and tell the Mind panel; `None` when it is gone or spoken in since."""
        ctx = await context_repo.update_status(context_id, status, idle_before=idle_before)
        if ctx is not None:
            await self._publish_context(ctx, "Failed to publish context update to Mercure")
        return ctx

    async def touch(self, context_id: str) -> ConversationContext | None:
        """A message was routed into the thread (MAG-12).

        Only a change of status is published — the stream that routed the message already
        told the panel about the thread, and a publication per message would be noise.
        """
        touched = await context_repo.touch(context_id)
        if touched is None:
            return None
        ctx, woke = touched
        if woke:
            await self._publish_context(ctx, "Failed to publish context wake-up to Mercure")
        return ctx

    async def set_summary(
        self, context_id: str, summary: str, covers_up_to: datetime | None = None
    ) -> ConversationContext | None:
        """Store a thread's summary (MAG-11) and publish it.

        The summary is written in the background, after the stream the user was
        watching has closed — so this publication is the only thing that puts it on an
        open Mind panel.
        """
        ctx = await context_repo.set_summary(context_id, summary, covers_up_to=covers_up_to)
        if ctx is not None:
            await self._publish_context(ctx, "Failed to publish context summary to Mercure")
        return ctx

    async def delete_with_messages(self, context_id: str, user_id: str) -> int | None:
        """Remove one of the user's threads and its messages; return how many went (MAG-342).

        `None` when the thread does not exist or is somebody else's.

        Both streams are told: the Mind panel drops the thread, and the chat drops its messages.
        A client that does not know the `deleted` flag ignores both events (no label, no content).
        """
        message_ids = await context_repo.delete_with_messages(context_id, user_id)
        if message_ids is None:
            return None
        await delete_photos(user_id, message_ids)
        try:
            await self.publisher.publish(topics.for_user(topics.CONTEXTS, user_id), {"id": context_id, "deleted": True})
            await self.publisher.publish(
                topics.for_user(topics.CHAT, user_id),
                {"deleted": True, "contextId": context_id, "messageIds": message_ids},
            )
        except Exception as e:
            logger.warning(f"Failed to publish thread deletion to Mercure: {e}")
        return len(message_ids)

    async def _publish_context(self, ctx: ConversationContext, failure: str) -> None:
        try:
            await self.publisher.publish(topics.for_user(topics.CONTEXTS, ctx.user_id), ctx.to_dict())
        except Exception as e:
            logger.warning(f"{failure}: {e}")


context_service = ContextService()
