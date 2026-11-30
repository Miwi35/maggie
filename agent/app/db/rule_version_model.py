import uuid
from datetime import UTC, datetime

from sqlalchemy import Column, DateTime, Integer, String, Text, UniqueConstraint
from sqlalchemy.dialects.postgresql import JSONB

from app.db.base import AgentBase

# What a personal rule is (MAG-1080): a skill, keyed by its name, or an instruction, keyed by its id.
RULE_SKILL = "skill"
RULE_INSTRUCTION = "instruction"

# Who wrote a version: the owner (admin, bucket, import, revert), Maggie (her tools), the evening review, or the
# text shipped with Maggie (the seed).
AUTHOR_OWNER = "owner"
AUTHOR_MAGGIE = "maggie"
AUTHOR_REVIEW = "review"
AUTHOR_SHIPPED = "shipped"


class RuleVersion(AgentBase):
    """One version of a personal rule, with what it said and why it changed (MAG-1080).

    A column of version on the rule and this history, not a version engine: every write of a skill or of an
    instruction that changes it adds a row here, in the same transaction. The `skill` table is rebuilt from the
    files, so its number is read back from here.
    """

    __tablename__ = "agent_rule_version"
    __table_args__ = (UniqueConstraint("rule_kind", "rule_key", "version", name="uq_agent_rule_version"),)

    id = Column(String(32), primary_key=True, default=lambda: uuid.uuid4().hex)
    # Null for a skill: they are global.
    user_id = Column(String(36), nullable=True)
    rule_kind = Column(String(16), nullable=False)
    rule_key = Column(String(200), nullable=False)
    version = Column(Integer, nullable=False)
    # A skill: {description, tags, content}; an instruction: {content, kind}.
    snapshot = Column(JSONB, nullable=False)
    author = Column(String(16), nullable=False)
    # The turns that motivated the change: [{turnId, at}].
    motivated_by = Column(JSONB, nullable=False, default=list)
    revert_of = Column(Integer, nullable=True)
    note = Column(Text, nullable=True)
    created_at = Column(DateTime(timezone=True), nullable=False, default=lambda: datetime.now(UTC))

    def to_dict(self) -> dict:
        return {
            "version": self.version,
            "snapshot": dict(self.snapshot or {}),
            "author": self.author,
            "motivatedBy": list(self.motivated_by or []),
            "revertOf": self.revert_of,
            "note": self.note,
            "createdAt": self.created_at.isoformat() if self.created_at else None,
        }
