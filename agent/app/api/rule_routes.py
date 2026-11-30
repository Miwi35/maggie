"""The versions of a personal rule, and going back to one (MAG-1080)."""

from typing import Literal

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

from app.auth import get_current_user_id
from app.db.instruction_repository import instruction_repo
from app.db.rule_version_model import RULE_SKILL
from app.db.rule_version_repository import rule_version_repo
from app.domain.instructions import service as instructions
from app.domain.instructions.service import instruction_service
from app.skills import index as skills
from app.skills.index import skill_index
from app.skills.shipped import SHIPPED_SKILL_DETAIL, ShippedSkill

router = APIRouter()

RuleKind = Literal["skill", "instruction"]


class RevertRequest(BaseModel):
    version: int = Field(ge=1)


async def _active_version(kind: str, key: str, user_id: str) -> int:
    """The rule's active version; 404 when it does not exist, or is another user's instruction."""
    if kind == RULE_SKILL:
        rule = await skill_index.get_skill(key)
    else:
        rule = await instruction_repo.get(user_id, key)
    if rule is None:
        raise HTTPException(status_code=404, detail="Rule not found")
    return int(rule.version or 1)


@router.get("/rules/{kind}/{key}/versions")
async def list_rule_versions(kind: RuleKind, key: str, user_id: str = Depends(get_current_user_id)):
    """Every version of a skill or of an instruction, the most recent first, and the active one."""
    active = await _active_version(kind, key, user_id)
    versions = await rule_version_repo.list_versions(kind, key)
    return {
        "kind": kind,
        "key": key,
        "activeVersion": active,
        "versions": [version.to_dict() for version in versions],
    }


@router.post("/rules/{kind}/{key}/revert")
async def revert_rule(kind: RuleKind, key: str, data: RevertRequest, user_id: str = Depends(get_current_user_id)):
    """Bring back what an earlier version said, as a new version by the owner; the version created."""
    try:
        if kind == RULE_SKILL:
            created = (await skill_index.revert(key, data.version, user_id=user_id)).version
        else:
            created = await instruction_service.revert(user_id, key, data.version)
    except (skills.UnknownVersion, instructions.UnknownVersion) as e:
        raise HTTPException(status_code=404, detail="Rule or version not found") from e
    except (skills.AlreadyActive, instructions.AlreadyActive) as e:
        raise HTTPException(status_code=409, detail="This version is already the active one") from e
    except ShippedSkill as e:
        raise HTTPException(status_code=409, detail=SHIPPED_SKILL_DETAIL) from e
    version = await rule_version_repo.get_version(kind, key, created)
    if version is None:
        raise HTTPException(status_code=404, detail="Rule or version not found")
    return version.to_dict()
