import enum
import uuid
from datetime import UTC, datetime

from sqlalchemy import Column, DateTime, Enum, Index, String, Text
from sqlalchemy.dialects.postgresql import JSONB

from app.db.base import AgentBase


class WorkStatus(enum.StrEnum):
    RUNNING = "running"
    WAITING = "waiting"
    DONE = "done"
    STOPPED = "stopped"
    FAILED = "failed"


ACTIVE = (WorkStatus.RUNNING, WorkStatus.WAITING)
FINISHED = (WorkStatus.DONE, WorkStatus.STOPPED, WorkStatus.FAILED)


def _iso(value: datetime | None) -> str | None:
    return value.isoformat() if value else None


class Work(AgentBase):
    """A complex request Maggie took on and runs in the background (MAG-1081).

    The chat turn that opened it ends on « je m'en occupe »; the run keeps `now` and `steps` up to date,
    and its final text is the report posted in the thread.
    """

    __tablename__ = "agent_work"
    __table_args__ = (Index("idx_agent_work_user_status", "user_id", "status"),)

    id = Column(String(26), primary_key=True, default=lambda: str(uuid.uuid4().hex[:26]))
    user_id = Column(String(36), nullable=False)
    title = Column(String(200), nullable=False)
    request = Column(Text, nullable=False)
    status = Column(
        Enum(WorkStatus, native_enum=False, length=20),
        nullable=False,
        default=WorkStatus.RUNNING,
    )
    # The sentence Maggie writes on what she is doing: « Je compare les trois magasins ».
    now = Column(Text, nullable=True)
    steps = Column(JSONB, nullable=False, default=list)
    done_when = Column(Text, nullable=True)
    waiting_for = Column(Text, nullable=True)
    next_check = Column(DateTime(timezone=True), nullable=True)
    report = Column(Text, nullable=True)
    question = Column(Text, nullable=True)
    # The owner's message that opened the work: the activity line sits under Maggie's answer to it.
    message_id = Column(String(26), nullable=True)
    context_id = Column(String(32), nullable=True)
    proaction_id = Column(String(64), nullable=True)
    # The approval cards its runs left (MAG-1095): a stop withdraws those still pending. Not in the JSON contract.
    approval_ids = Column(JSONB, nullable=True)
    created_at = Column(DateTime(timezone=True), nullable=False, default=lambda: datetime.now(UTC))
    updated_at = Column(DateTime(timezone=True), nullable=False, default=lambda: datetime.now(UTC))
    finished_at = Column(DateTime(timezone=True), nullable=True)

    def to_dict(self) -> dict:
        # Imported here: `app.llm` imports the database layer, not the other way round.
        from app.llm.streaming import answer_message_id

        return {
            "id": self.id,
            "title": self.title,
            "request": self.request,
            "status": self.status.value if self.status else None,
            "now": self.now,
            "steps": list(self.steps or []),
            "doneWhen": self.done_when,
            "waitingFor": self.waiting_for,
            "nextCheck": _iso(self.next_check),
            "report": self.report,
            "question": self.question,
            "messageId": self.message_id,
            "answerMessageId": answer_message_id(self.message_id) if self.message_id else None,
            "contextId": self.context_id,
            "proactionId": self.proaction_id,
            "createdAt": _iso(self.created_at),
            "updatedAt": _iso(self.updated_at),
            "finishedAt": _iso(self.finished_at),
        }
