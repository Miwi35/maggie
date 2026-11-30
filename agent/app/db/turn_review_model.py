import uuid
from datetime import UTC, datetime

from sqlalchemy import Column, DateTime, Index, String, Text
from sqlalchemy.dialects.postgresql import JSONB

from app.db.base import AgentBase

VERDICT_OK = "ok"
VERDICT_MISS = "miss"


class TurnType(AgentBase):
    """A kind of turn the evening review files its runs under (MAG-1090). The list only grows: the judge adds one
    after looking for an existing type, each with its date."""

    __tablename__ = "agent_turn_type"

    name = Column(String(200), primary_key=True)
    description = Column(Text, nullable=False)
    created_at = Column(DateTime(timezone=True), nullable=False, default=lambda: datetime.now(UTC))

    def to_dict(self) -> dict:
        return {
            "name": self.name,
            "description": self.description,
            "createdAt": self.created_at.isoformat() if self.created_at else None,
        }


class TurnReview(AgentBase):
    """A tagged run (« déroulé tagué », MAG-1090): one turn of the day as the evening review judged it.

    What Maggie ran (`actions`, from the journal), the rule the turn followed at its version, the verdict and, when
    there is one, the owner's correction and the judge's proposal — kept as is, applied by the correction ticket.
    """

    __tablename__ = "agent_turn_review"
    __table_args__ = (Index("idx_agent_turn_review_user_created", "user_id", "created_at"),)

    id = Column(String(32), primary_key=True, default=lambda: uuid.uuid4().hex)
    user_id = Column(String(36), nullable=False)
    turn_id = Column(String(32), nullable=False, unique=True)
    # The day of the turn, on the owner's wall clock.
    day = Column(String(10), nullable=False)
    type = Column(String(200), nullable=False)
    verdict = Column(String(8), nullable=False)  # ok, miss
    rule_kind = Column(String(16), nullable=False)  # skill, instruction, generic
    rule_key = Column(String(200), nullable=True)  # null for generic
    # The version the turn ran with: its number, the fingerprint of a shipped skill, or the release for generic.
    rule_version = Column(String(64), nullable=True)
    motif = Column(Text, nullable=True)
    scope = Column(String(16), nullable=True)  # personal, generic
    actions = Column(JSONB, nullable=False, default=list)  # [{tool, input, result}]
    owner_correction = Column(Text, nullable=True)
    proposal = Column(JSONB, nullable=True)
    created_at = Column(DateTime(timezone=True), nullable=False, default=lambda: datetime.now(UTC))

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "turnId": self.turn_id,
            "day": self.day,
            "type": self.type,
            "verdict": self.verdict,
            "rule": {"kind": self.rule_kind, "key": self.rule_key, "version": self.rule_version},
            "motif": self.motif,
            "scope": self.scope,
            "actions": list(self.actions or []),
            "ownerCorrection": self.owner_correction,
            "proposal": self.proposal,
            "createdAt": self.created_at.isoformat() if self.created_at else None,
        }
