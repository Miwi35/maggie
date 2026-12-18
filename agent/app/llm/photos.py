"""The photos a chat message carries (MAG-1102): kept in the private bucket, shown to the model again, purged.

Up to [MAX_PHOTOS] per message, under `photos/<userId>/<messageId>/<index>.jpg`. The message keeps their
types in `photos`, one entry per photo kept: `[]` once they are gone (purged, or a bucket that would not
take them), absent on a message that never had one. The clients read them through a short signed URL
(`GET /agent/messages/{id}/photos/{index}`), never a public one, like the voice messages' audio.

A bucket that is off or down never costs the user the answer: the photos are seen on the turn that
brought them, and simply not kept. Nor are they ever logged: a type and a size, at most.
"""

import asyncio
import base64
import logging
from datetime import UTC, datetime, timedelta

from app.config import settings
from app.db.message_repository import message_repo
from app.db.models import Message
from app.llm.image import ChatImage
from app.memory.bucket import Bucket, BucketError, BucketUnavailable
from app.memory.service import memory_service

logger = logging.getLogger(__name__)

PHOTO_PREFIX = "photos/"

# What the clients are told when a photo cannot be read. French, like the voice messages'.
STORAGE_OFF = "Les photos sont indisponibles : le stockage de la mémoire n'est pas configuré."
STORAGE_DOWN = "La photo ne peut pas être lue : le stockage ne répond pas."


class PhotoError(Exception):
    """The photo cannot be read; the message is what the client is told."""


def photo_key(user_id: str, message_id: str, index: int) -> str:
    return f"{PHOTO_PREFIX}{user_id}/{message_id}/{index}.jpg"


def _bucket() -> Bucket | None:
    return memory_service.bucket


async def keep_photos(user_id: str, message_id: str, images: list[ChatImage]) -> list[dict]:
    """Put the photos in the bucket; their types, one per photo, or `[]` when the bucket is off or refuses them."""
    if not images:
        return []
    bucket = _bucket()
    if bucket is None:
        logger.warning("Photos of %s not kept: no bucket configured", message_id)
        return []
    # Every put is let finish, so the clean-up below cannot run before one of them lands.
    results = await asyncio.gather(
        *(
            bucket.put(
                photo_key(user_id, message_id, index),
                base64.b64decode(image.data),
                content_type=image.media_type,
            )
            for index, image in enumerate(images)
        ),
        return_exceptions=True,
    )
    failed = next((result for result in results if isinstance(result, BaseException)), None)
    if failed is not None:
        if not isinstance(failed, BucketError):
            raise failed
        logger.warning("Photos of %s not kept: the bucket refused them (%s)", message_id, failed)
        # Half kept is not kept: the message says it has none, so nothing it does not name stays behind.
        await delete_photos(user_id, [message_id])
        return []
    return [{"type": image.media_type} for image in images]


async def load_photos(photos: list[tuple[Message, int]]) -> dict[tuple[str, int], ChatImage]:
    """Read the photos named, by `(message id, index)`; one that cannot be read is simply absent."""
    bucket = _bucket()
    if bucket is None or not photos:
        return {}

    async def read(message: Message, index: int) -> tuple[tuple[str, int], ChatImage] | None:
        kept = message.photos or []
        media_type = kept[index].get("type", "image/jpeg") if index < len(kept) else "image/jpeg"
        try:
            obj = await bucket.get(photo_key(message.user_id, message.id, index))
            image = ChatImage(media_type=media_type, data=base64.b64encode(obj.body).decode("ascii"))
        except (BucketError, ValueError) as e:
            logger.warning("Photo %d of %s could not be read back: %s", index, message.id, type(e).__name__)
            return None
        return (str(message.id), index), image

    read_back = await asyncio.gather(*(read(message, index) for message, index in photos))
    return dict(found for found in read_back if found is not None)


async def signed_photo_url(message: Message, index: int) -> tuple[str, datetime]:
    """A short-lived URL to see one of the message's photos, and when it stops; `PhotoError` without a bucket."""
    bucket = _bucket()
    if bucket is None:
        raise PhotoError(STORAGE_OFF)
    ttl = settings.voice_message_url_ttl_seconds
    try:
        url = await bucket.signed_url(photo_key(message.user_id, message.id, index), ttl)
    except BucketUnavailable as e:
        raise PhotoError(STORAGE_DOWN) from e
    return url, datetime.now(UTC) + timedelta(seconds=ttl)


async def delete_photos(user_id: str, message_ids: list[str]) -> int:
    """Remove the photos of these messages from the bucket; a failure is logged, the purge takes them later."""
    bucket = _bucket()
    if bucket is None or not message_ids:
        return 0
    prefixes = tuple(f"{PHOTO_PREFIX}{user_id}/{message_id}/" for message_id in message_ids)
    deleted = 0
    try:
        for obj in await bucket.list_objects(f"{PHOTO_PREFIX}{user_id}/"):
            if obj.key.startswith(prefixes):
                await bucket.delete(obj.key)
                deleted += 1
    except BucketError as e:
        logger.warning("Photos of %d message(s) of %s not deleted, left to the purge: %s", len(message_ids), user_id, e)
    return deleted


async def purge_photos(now: datetime | None = None) -> dict[str, int]:
    """Remove the photos older than the retention, from the bucket and from the messages that named them.

    Read from the bucket rather than the table, so a photo whose message was deleted goes too.
    """
    bucket = _bucket()
    if bucket is None:
        return {"objects": 0, "messages": 0}
    before = (now or datetime.now(UTC)) - timedelta(days=settings.voice_message_retention_days)
    messages = await message_repo.drop_photos_before(before)
    objects = 0
    for obj in await bucket.list_objects(PHOTO_PREFIX):
        if obj.last_modified < before:
            await bucket.delete(obj.key)
            objects += 1
    if objects or messages:
        logger.info("Photos purged: %d files, %d messages", objects, messages)
    return {"objects": objects, "messages": messages}
