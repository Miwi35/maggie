"""Photos in the chat (MAG-1102): up to five per message, kept 30 days in the private bucket, read through a signed URL."""

import base64
import logging
from datetime import UTC, datetime, timedelta
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch
from urllib.parse import urlparse

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import select

from app.api.routes import router
from app.auth import get_current_user_id
from app.container import container
from app.db.context_repository import context_repo
from app.db.message_repository import message_repo
from app.db.models import Message
from app.domain.conversation.contexts import context_service
from app.llm.photos import STORAGE_OFF, photo_key, purge_photos
from app.llm.replace import withdraw_turn

OWNER = "01JOWNER000000000000000000"
STRANGER = "01JSTRANGER000000000000000"
ANSWER = "Ce ticket fait 14,50 €."
JPEG = "/9j/AAAA"
PNG = "iVBORw0KGgo="


def client_as(user_id: str | None) -> TestClient:
    app = FastAPI()
    app.include_router(router)
    if user_id:
        app.dependency_overrides[get_current_user_id] = lambda: user_id
    return TestClient(app)


def photo(data: str = JPEG, media_type: str = "image/jpeg") -> dict:
    return {"media_type": media_type, "data": data}


@pytest.fixture()
def gateway():
    """The model's side of `POST /chat`: what it was asked is what the test reads."""
    fake = MagicMock()
    fake.chat = AsyncMock(return_value={"response": ANSWER, "context_id": None})
    with container.override(llm_gateway=fake):
        yield fake


def chat(body: dict, user_id: str = OWNER):
    return client_as(user_id).post("/chat", json=body)


async def stored(message_id: str) -> Message:
    message = await message_repo.get(message_id)
    assert message is not None
    return message


class TestSendingPhotos:
    async def test_a_message_with_two_photos_keeps_both_and_says_so(self, chat_db, photo_bucket, gateway):
        response = chat({"message": "C'est combien, ce ticket ?", "images": [photo(), photo(PNG, "image/png")]})

        assert response.status_code == 200
        sent = response.json()["messages"][0]
        assert sent["photos"] == [
            {"index": 0, "url": f"/agent/messages/{sent['id']}/photos/0"},
            {"index": 1, "url": f"/agent/messages/{sent['id']}/photos/1"},
        ]
        assert sent["hasImage"] is False
        assert (await stored(sent["id"])).photos == [{"type": "image/jpeg"}, {"type": "image/png"}]
        assert photo_bucket.objects[photo_key(OWNER, sent["id"], 0)].body == base64.b64decode(JPEG)
        assert photo_bucket.content_types[photo_key(OWNER, sent["id"], 1)] == "image/png"
        assert len(photo_bucket.objects) == 2
        images = gateway.chat.await_args.kwargs["images"]
        assert [image.data for image in images] == [JPEG, PNG]
        listed = {m["id"]: m for m in client_as(OWNER).get("/messages").json()}
        assert len(listed[sent["id"]]["photos"]) == 2
        assert "photos" not in listed[response.json()["messages"][1]["id"]]

    async def test_the_mercure_payload_carries_the_photos(self, chat_db, photo_bucket, gateway):
        sent = chat({"message": "Et ça ?", "images": [photo(), photo()]}).json()["messages"][0]

        payloads = [c.args[1] for c in chat_db.chat_published.await_args_list]
        published = next(p for p in payloads if p.get("id") == sent["id"])
        assert [p["index"] for p in published["photos"]] == [0, 1]

    async def test_a_message_may_be_photos_alone(self, chat_db, photo_bucket, gateway):
        response = chat({"images": [photo()]})

        assert response.status_code == 200
        assert response.json()["response"] == ANSWER
        sent = response.json()["messages"][0]
        assert sent["content"] == "" and len(sent["photos"]) == 1
        assert gateway.chat.await_args.args[0] == "[photo envoyée sans texte]"

    async def test_neither_text_nor_photo_is_422(self, chat_db, photo_bucket, gateway):
        for url in ("/chat", "/chat/stream"):
            assert client_as(OWNER).post(url, json={"message": ""}).status_code == 422
            assert client_as(OWNER).post(url, json={"message": "", "images": []}).status_code == 422
        gateway.chat.assert_not_awaited()

    async def test_six_photos_are_422(self, chat_db, photo_bucket, gateway):
        for url in ("/chat", "/chat/stream"):
            assert client_as(OWNER).post(url, json={"message": "Tiens", "images": [photo()] * 6}).status_code == 422
        assert photo_bucket.objects == {}
        gateway.chat.assert_not_awaited()

    async def test_a_bucket_that_is_down_still_answers_and_keeps_nothing(self, chat_db, photo_bucket, gateway):
        photo_bucket.down = True

        response = chat({"message": "C'est combien, ce ticket ?", "images": [photo(), photo()]})

        assert response.status_code == 200 and response.json()["response"] == ANSWER
        assert len(gateway.chat.await_args.kwargs["images"]) == 2
        sent = response.json()["messages"][0]
        assert sent["photos"] == []
        assert (await stored(sent["id"])).photos == []

    async def test_no_bucket_at_all_still_answers_and_keeps_nothing(self, chat_db, gateway):
        with patch("app.llm.photos.memory_service", SimpleNamespace(bucket=None)):
            response = chat({"message": "C'est combien ?", "images": [photo()]})

        assert response.status_code == 200
        assert response.json()["messages"][0]["photos"] == []
        assert len(gateway.chat.await_args.kwargs["images"]) == 1

    async def test_the_streamed_route_keeps_them_and_hands_them_to_the_turn(self, chat_db, photo_bucket):
        seen: dict = {}

        async def chat_stream(message, user_id, user_msg_id, **kwargs):
            seen.update(kwargs, message=message, message_id=user_msg_id)
            yield {"type": "RUN_STARTED", "runId": "run-1"}

        streaming = MagicMock()
        streaming.chat_stream = chat_stream
        with container.override(streaming_gateway=streaming):
            with client_as(OWNER).stream("POST", "/chat/stream", json={"images": [photo()]}) as response:
                assert response.status_code == 200
                response.read()
            from app.llm.turns import turn_runner

            await turn_runner.idle()

        assert seen["message"] == "[photo envoyée sans texte]"
        assert [image.data for image in seen["images"]] == [JPEG]
        assert (await stored(seen["message_id"])).photos == [{"type": "image/jpeg"}]
        assert photo_key(OWNER, seen["message_id"], 0) in photo_bucket.objects

    async def test_the_log_never_holds_the_bytes(self, chat_db, photo_bucket, gateway, caplog):
        secret = base64.b64encode(b"\xff\xd8\xff" + b"ticket-de-caisse" * 4).decode()
        photo_bucket.down = True

        with caplog.at_level(logging.DEBUG):
            chat({"message": "C'est combien ?", "images": [photo(secret)]})

        assert "image/jpeg" in caplog.text
        assert secret not in caplog.text and secret[:16] not in caplog.text


class TestThePhotoRoute:
    async def send(self) -> str:
        return chat({"message": "Regarde", "images": [photo()]}).json()["messages"][0]["id"]

    async def test_the_owner_gets_a_signed_url_that_reads_the_photo(self, chat_db, photo_bucket, gateway):
        message_id = await self.send()

        response = client_as(OWNER).get(f"/messages/{message_id}/photos/0")

        assert response.status_code == 200
        body = response.json()
        assert body["index"] == 0
        assert datetime.fromisoformat(body["expiresAt"]) > datetime.now(UTC)
        url = urlparse(body["url"])
        read = client_as(None).get(url.path.removeprefix("/agent") + "?" + url.query)
        assert read.status_code == 200
        assert read.headers["content-type"] == "image/jpeg"
        assert read.content == base64.b64decode(JPEG)

    async def test_another_users_token_gets_403(self, chat_db, photo_bucket, gateway):
        message_id = await self.send()

        assert client_as(STRANGER).get(f"/messages/{message_id}/photos/0").status_code == 403

    def test_without_a_token_401_or_403(self):
        assert client_as(None).get("/messages/any/photos/0").status_code in (401, 403)

    async def test_an_unknown_index_or_a_purged_photo_is_404(self, chat_db, photo_bucket, gateway):
        message_id = await self.send()
        plain = await message_repo.create(OWNER, "user", "Juste du texte")

        assert client_as(OWNER).get(f"/messages/{message_id}/photos/1").status_code == 404
        assert client_as(OWNER).get(f"/messages/{message_id}/photos/-1").status_code == 404
        assert client_as(OWNER).get(f"/messages/{plain.id}/photos/0").status_code == 404
        assert client_as(OWNER).get("/messages/inconnu/photos/0").status_code == 404
        await purge_photos(datetime.now(UTC) + timedelta(days=31))
        assert client_as(OWNER).get(f"/messages/{message_id}/photos/0").status_code == 404

    async def test_a_bucket_switched_off_since_is_a_503(self, chat_db, photo_bucket, gateway):
        message_id = await self.send()

        with patch("app.llm.photos.memory_service", SimpleNamespace(bucket=None)):
            response = client_as(OWNER).get(f"/messages/{message_id}/photos/0")

        assert response.status_code == 503 and response.json()["detail"] == STORAGE_OFF

    async def test_the_fake_bucket_serves_photos_but_no_memory_file(self, photo_bucket):
        photo_bucket.seed(f"{OWNER}/Mémoire/a.md", "fiche")

        signed = await photo_bucket.signed_url(f"{OWNER}/Mémoire/a.md", 60)

        assert client_as(None).get(signed.removeprefix("/agent")).status_code == 404


class TestRetentionAndDeletion:
    async def test_photos_older_than_the_retention_are_purged_and_the_text_stays(
        self, chat_db, photo_bucket, gateway, monkeypatch
    ):
        monkeypatch.setattr("app.llm.photos.settings.voice_message_retention_days", 30)
        old = chat({"message": "Vieux ticket", "images": [photo()]}).json()["messages"][0]["id"]
        recent = chat({"message": "Ticket récent", "images": [photo()]}).json()["messages"][0]["id"]
        now = datetime.now(UTC)
        async with chat_db.session() as session:
            await session.execute(
                Message.__table__.update().where(Message.__table__.c.id == old).values(created_at=now - timedelta(days=31))
            )
            await session.commit()
        old_key, recent_key = photo_key(OWNER, old, 0), photo_key(OWNER, recent, 0)
        photo_bucket.seed(old_key, photo_bucket.objects[old_key].body, at=now - timedelta(days=31))
        orphan = photo_key(OWNER, "supprime", 0)
        photo_bucket.seed(orphan, b"x", at=now - timedelta(days=40))
        photo_bucket.seed(f"{OWNER}/Mémoire/a.md", "fiche", at=now - timedelta(days=400))

        assert await purge_photos(now) == {"objects": 2, "messages": 1}
        # A second pass finds nothing more: an emptied message is not counted again.
        assert await purge_photos(now) == {"objects": 0, "messages": 0}

        assert old_key not in photo_bucket.objects and orphan not in photo_bucket.objects
        assert recent_key in photo_bucket.objects and f"{OWNER}/Mémoire/a.md" in photo_bucket.objects
        listed = {m["id"]: m for m in client_as(OWNER).get("/messages").json()}
        assert listed[old]["photos"] == [] and listed[old]["content"] == "Vieux ticket"
        assert len(listed[recent]["photos"]) == 1

    async def test_no_bucket_nothing_to_purge(self):
        with patch("app.llm.photos.memory_service", SimpleNamespace(bucket=None)):
            assert await purge_photos() == {"objects": 0, "messages": 0}

    async def test_deleting_the_message_deletes_its_photos(self, chat_db, photo_bucket, gateway):
        kept = chat({"message": "Garde-la", "images": [photo()]}).json()["messages"][0]["id"]
        gone = chat({"message": "Tiens", "images": [photo(), photo()]}).json()["messages"][0]["id"]

        assert client_as(OWNER).delete(f"/messages/{gone}").status_code == 204

        assert set(photo_bucket.objects) == {photo_key(OWNER, kept, 0)}

    async def test_correcting_the_message_deletes_its_photos(self, chat_db, photo_bucket, gateway):
        sent = chat({"message": "Tiens", "images": [photo()]}).json()["messages"][0]["id"]

        await withdraw_turn(OWNER, sent)

        assert photo_bucket.objects == {}

    async def test_deleting_the_thread_deletes_its_photos(self, chat_db, photo_bucket, gateway):
        thread = await context_repo.create(OWNER, "Courses")
        sent = chat({"message": "Tiens", "images": [photo()]}).json()["messages"][0]["id"]
        async with chat_db.session() as session:
            row = (await session.execute(select(Message).where(Message.id == sent))).scalar_one()
            row.context_id = thread.id
            await session.commit()

        assert await context_service.delete_with_messages(thread.id, OWNER) == 1

        assert photo_bucket.objects == {}

    async def test_a_bucket_that_is_down_does_not_stop_a_deletion(self, chat_db, photo_bucket, gateway):
        sent = chat({"message": "Tiens", "images": [photo()]}).json()["messages"][0]["id"]
        photo_bucket.down = True

        assert client_as(OWNER).delete(f"/messages/{sent}").status_code == 204
        assert await message_repo.get(sent) is None
