import uuid
from datetime import UTC, datetime

from sqlalchemy import Boolean, Column, DateTime, Index, String, Text, false
from sqlalchemy.dialects.postgresql import JSONB

from app.db.base import AgentBase

# The state of the turn answering a user's message (MAG-344). Empty on everything else: an
# assistant message, a message answered, one stored before the column existed.
TURN_RUNNING = "running"
TURN_EXPIRED = "expired"
# What an interrupted answer holds when the user cut in before a single word of it was said or
# shown: a message row cannot be empty on the clients' side, and this is what its bubble reads.
NOTHING_SAID = "…"
# The role of the line that keeps the user's answer to a request of Maggie's in the thread
# (MAG-336): neither the user's message nor hers, an information line every client shows apart.
DECISION_ROLE = "decision"

FEEDBACK_UP = "up"
FEEDBACK_DOWN = "down"

AUDIO_TYPE = "audio/mpeg"

# The screens a message of Maggie's may name (MAG-709): its notification opens there instead of the thread.
SCREEN_DIGEST = "digest"
MESSAGE_SCREENS = (SCREEN_DIGEST,)


class Message(AgentBase):
    """Chat message — owned by the agent, stored in the agent database."""

    __tablename__ = "agent_message"
    __table_args__ = (
        Index("idx_agent_message_user_created", "user_id", "created_at"),
        Index("idx_agent_message_client_key", "user_id", "client_key", unique=True),
    )

    id = Column(String(26), primary_key=True, default=lambda: str(uuid.uuid4().hex[:26]))
    user_id = Column(String(36), nullable=False)
    role = Column(String(20), nullable=False)  # user, assistant, decision
    content = Column(Text, nullable=False)
    # What the turn did before it said that: its `tool_use` / `tool_result` rounds, in the
    # shape the API takes them (MAG-211, `app.llm.tool_blocks`). `content` stays the whole
    # message as far as every reader is concerned — this column is for the next model call
    # alone, which is why it is absent from `to_dict()` below.
    blocks = Column(JSONB, nullable=True)
    context_id = Column(String(32), nullable=True)
    # A picture came with the message (MAG-214). The flag, never the picture: it lived for
    # the turn and is gone, and this is how a reader of the history knows it was there.
    has_image = Column(Boolean, nullable=False, default=False, server_default=false())
    created_at = Column(DateTime(timezone=True), nullable=False, default=lambda: datetime.now(UTC))
    # The client's idempotency key: the same key from the same user is the same message.
    client_key = Column(String(64), nullable=True)
    # `running` while a turn answers this message, `expired` once it was left too long
    # unanswered to be answered at all. The lease says which process is on it: a running
    # turn whose lease has lapsed belongs to a process that is gone.
    turn_status = Column(String(16), nullable=True)
    turn_lease_until = Column(DateTime(timezone=True), nullable=True)
    # The screen the assistant was summoned from, kept only while the turn runs: a turn taken
    # up again after a restart needs it, and the message itself must stay clean (MAG-30).
    turn_screen_context = Column(Text, nullable=True)
    # The tool calls of the running turn, to take it up again without redoing an action (MAG-872).
    # Never published.
    turn_blocks = Column(JSONB(none_as_null=True), nullable=True)
    # An answer the user cut short (MAG-223): `content` is then only what was said or shown.
    interrupted = Column(Boolean, nullable=False, default=False, server_default=false())
    # On a `decision` line only: what was answered (`approved`, `denied`, `expired`), the action's
    # summary, the channel it was answered on, and the action itself (MAG-336).
    decision = Column(JSONB, nullable=True)
    # The owner's thumb on one of Maggie's answers (MAG-23): `up` or `down`, with an optional
    # word on why. Read by the style synthesis, which turns them into *proposed* directives.
    feedback = Column(String(8), nullable=True)
    feedback_comment = Column(Text, nullable=True)
    feedback_at = Column(DateTime(timezone=True), nullable=True)
    # A message of the owner's sent while a turn ran, and read by that turn (MAG-1085): the id of the message the
    # turn answers. Null on every other message, and once a message left unread gets its own turn.
    joined_turn_id = Column(String(26), nullable=True)
    # A voice message of Maggie's (MAG-685): `type`, `durationMs`, `size` and `transcript` of the
    # MP3 kept in the bucket under `audio/<userId>/<id>.mp3`. Null on every other message, and
    # again once the retention purge has taken the audio away: the transcript stays as `content`.
    # `none_as_null`: None is SQL NULL, not JSON `null`, so « has no audio » is `IS NULL`.
    audio = Column(JSONB(none_as_null=True), nullable=True)
    # The photos the owner sent with the message (MAG-1102): one `{"type": media_type}` per photo kept in the
    # bucket under `photos/<userId>/<id>/<index>.jpg`. `[]` once they are gone (purged, or never kept: a bucket
    # that was off), null on a message that never had one — the two read differently to the clients and the model.
    photos = Column(JSONB(none_as_null=True), nullable=True)
    # What the message shows besides its text (MAG-717): a question with boxes to tick, the card of a task
    # it created. Published as `blocks` in `to_dict()`; the tool rounds above are another column.
    ui_blocks = Column(JSONB(none_as_null=True), nullable=True)
    # The screen the message belongs on (MAG-709): `digest` for the morning digest, chosen by the model
    # as the skill says. Null on every other message: its notification opens the thread.
    screen = Column(String(16), nullable=True)

    def audio_attachment(self) -> dict | None:
        """The attachment the clients read: what is stored, and where to ask for a signed URL to play it."""
        if not self.audio:
            return None
        return {
            "type": self.audio.get("type", AUDIO_TYPE),
            "durationMs": int(self.audio.get("durationMs", 0)),
            "size": int(self.audio.get("size", 0)),
            "url": f"/agent/messages/{self.id}/audio",
            "transcript": self.audio.get("transcript", self.content),
        }

    def photo_attachments(self) -> list[dict] | None:
        """What the clients read of the photos: where to ask for each one's signed URL; `None` when it never had any."""
        if self.photos is None:
            return None
        return [
            {"index": index, "url": f"/agent/messages/{self.id}/photos/{index}"} for index in range(len(self.photos))
        ]

    def to_dict(self) -> dict:
        """What a client is shown — `GET /agent/messages`, the Mind panel, the phone.

        The tool blocks are deliberately not in it: a message reads as its text on every
        screen, and adding them would change a payload three clients parse for nothing
        they could display.
        """
        payload = {
            "id": self.id,
            "role": self.role,
            "content": self.content,
            "contextId": self.context_id,
            "hasImage": bool(self.has_image),
            "createdAt": self.created_at.isoformat() if self.created_at else "",
            "interrupted": bool(self.interrupted),
            "feedback": self.feedback,
            "feedbackComment": self.feedback_comment,
        }
        if self.decision:
            payload["decision"] = self.decision
        if attachment := self.audio_attachment():
            payload["audio"] = attachment
        if (photos := self.photo_attachments()) is not None:
            payload["photos"] = photos
        if self.screen:
            payload["screen"] = self.screen
        if self.ui_blocks:
            payload["blocks"] = self.ui_blocks
        if self.joined_turn_id:
            payload["joinedTurnId"] = self.joined_turn_id
        return payload
