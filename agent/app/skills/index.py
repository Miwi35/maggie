import hashlib
import logging
from dataclasses import dataclass, field
from pathlib import Path

from app.db.instruction_model import InstructionKind
from app.db.instruction_repository import instruction_repo
from app.db.rule_version_model import AUTHOR_MAGGIE, AUTHOR_OWNER, RULE_SKILL
from app.db.rule_version_repository import rule_version_repo
from app.db.skill_model import Skill
from app.db.skill_repository import SkillRepository, skill_repo
from app.mercure import topics
from app.mercure.publisher import MercurePublisher
from app.skills.document import SkillEntry, parse_markdown, render_markdown
from app.skills.shipped import SHIPPED_SKILLS_DIR, ShippedSkill, load_shipped, with_preferences
from app.skills.store import SkillFiles, skill_files

logger = logging.getLogger(__name__)

LEGACY_SKILLS_DIR = Path("/app/data/skills")
# SHA-256 of the body of every earlier shipped version of a skill, from when shipped skills were copied into the
# folder (MAG-753). Migration only, never extended (MAG-1082): a stored copy that still matches one of them was
# never edited by the owner, so `migrate_shipped_copies` deletes it.
SUPERSEDED_BUILTIN_BODIES: dict[str, frozenset[str]] = {
    "trajets": frozenset({"d83361f03e16dc8fa26a4f3fc82da33276c65d0ae55d3c28478a48be1d6ec157"}),
    "bilan-soir": frozenset(
        {
            "865ed7bb25d31d55f85997030f664206cf77025ec70ce468b508b8af08779911",
            "ed40d96f0d7bac6c24d07ef51b07f7aec5d36bb0746c72acc4979ef9347da73f",
            "8264ba9b4dadac5cb127765ad977ced1f6ec3ea459ff139a60f4d64ceb96ddc7",
            "4903109d55706a5aa4244cb89d1cb5f8c1e09b6551c8372af1a1eedc28d1f583",
            "f0ca77921f11b4b33e37dcfc281cb02bd3a83266144c9865f4506ec072f36d6a",
            "455031d22211fa4c93c6e3edeb0931979ecc7e2ee0e883baca549ecbcd16257d",
            "a45371e2e7e7625c650317f86aca6cb2ad613d3333c24c8f978a342984520684",
            "d7133b2abd3081fdd9e0e6e2fb608efa91dd43f70cef4256a14686a216d297da",
        }
    ),
    "digest": frozenset(
        {
            "657ce662163ac8c41a38b0eac225c76618e1a0f2f7ca7ddd047f94fff7d8a8e1",
            "bc2f376bbaadcda64d1549e0eef3873c3116258d1c6be567301617de4a344cbd",
            "e811cba94733145c73397a1d6bff2d2a7ecd8b833d3f52598bb91e061afb3609",
            "edad938cdc10aad3cb738726f77f93eb11c214f7e843c2c99890b92e775bc6b1",
            "fa6c9fbe117c67ad53484bb531a9c0cd623873ffe3b17f4b42a5cff0b2d911e7",
            "1388c31d86eae127d2a65a6c96f6568637617058f016bdbf4287cc7e1d11fdb1",
            "46d2535a0652939b4c7e798e97559660cb15e84a1a08e64a65293125b5bf65d5",
            "6c79d72a78d6fed17d333c7c5d98a52a2d5f35f264a844b9b20d8826853f9eec",
        }
    ),
}

# Skills that are no longer shipped (MAG-1012): their rules live in the tool descriptions. A stored copy whose body
# still matches one of these hashes was never edited by the owner and is deleted at start-up; an edited one stays.
RETIRED_BUILTIN_BODIES: dict[str, frozenset[str]] = {
    "agenda": frozenset({"f97af73f9ed0462655f6368ddbdb03b46dd7fcd688a8504381c21bf43f5c4c9b"}),
    "courses": frozenset({"3ce2a717463f25cc258429f6bdbe8bf2c8c8cd7b2742f7398fd391b21b2d62b8"}),
    "periodes": frozenset({"cdcfc43a91a0fc27bb616523640d79c4635e6656ede2437366ab01fbab3e036f"}),
    "sport": frozenset({"1d65ad34fbc09eb333c3350faa973ec7aba7ca6805256e0bc5a4837067d51ae8"}),
    "taches": frozenset({"20c73584cd47202a8e6b0ed1caf20827f8c01285249dda870c63f61f4f2437cc"}),
    "trajectoire": frozenset({"89e24363567f28c87f30748c5fdd3d6e188fff155a949b7ed75385e4b303d42c"}),
}

# When a skill applies, as its tags say (MAG-345): `moment:chat`, `moment:proaction`, `moment:planification`.
# The skills of the moment a prompt is built for are given in full; the others stay in the index.
MOMENT_TAG_PREFIX = "moment:"
MOMENT_CHAT = "chat"
MOMENT_PROACTION = "proaction"
MOMENT_PLANNING = "planification"
# Room the full skills of one moment may take in a prompt (~2k tokens). A skill that does
# not fit any more stays in the index, to be loaded with get_skill.
MOMENT_SKILLS_MAX_CHARS = 8000

LOCKED_SKILL_DETAIL = (
    "Le propriétaire a modifié cette compétence lui-même : elle est verrouillée. Ne la change pas. "
    "Propose-lui le changement (quoi et pourquoi) ; il l'applique depuis l'admin."
)


class SkillLocked(Exception):
    """Maggie tried to write a skill the owner locked; nothing was written."""

    def __init__(self, name: str):
        super().__init__(name)
        self.name = name


class UnknownVersion(Exception):
    """The skill, or the version asked of it, does not exist; nothing was written."""


class AlreadyActive(Exception):
    """The version asked is the skill's active one; nothing was written."""


class PassageNotFound(Exception):
    """`old_text` is absent from the skill (count 0) or appears more than once; nothing was written."""

    def __init__(self, count: int):
        super().__init__(count)
        self.count = count


@dataclass
class SkillIndex:
    """In-memory index of the skills. They are Markdown files (`SkillFiles`); the `skill` table in `maggie_agent`
    is the index derived from them, which this one is loaded from."""

    repo: SkillRepository = field(default_factory=lambda: skill_repo)
    store: SkillFiles = field(default_factory=lambda: skill_files)
    entries: list[SkillEntry] = field(default_factory=list)
    # Where the shipped skills are deployed (MAG-1082); None: no shipped skill.
    shipped_dir: Path | None = None
    shipped: dict[str, SkillEntry] = field(default_factory=dict)
    _publisher: MercurePublisher = field(default_factory=MercurePublisher)

    async def rebuild(self) -> None:
        """Reload the index from the table and the shipped files. Errors propagate: an unreadable store must not
        look like no skills."""
        # The deployed files first: a table that cannot be read must not let a shipped skill be written.
        self.shipped = load_shipped(self.shipped_dir) if self.shipped_dir else {}
        skills = await self.repo.list_all()
        entries = []
        for skill in skills:
            if skill.name in self.shipped:
                logger.warning(f"Skill {skill.name} of the table is a shipped one: the deployed text is used")
                continue
            entries.append(_entry(skill))
        self.entries = entries + list(self.shipped.values())

    def is_shipped(self, name: str) -> bool:
        return name in self.shipped

    def _refuse_shipped(self, name: str) -> None:
        if self.is_shipped(name):
            raise ShippedSkill(name)

    async def refresh(self) -> None:
        """Reload before building a prompt: start a catch-up with the skill files (never waited for: the
        owner's change lands at the next turn), then read the table as it is. Each worker process holds its
        own copy, so a skill created through another one is only seen after a reload. A failed reload keeps
        the last index: a passing hiccup must not take the chat down."""
        try:
            await self.store.catch_up()
            await self.rebuild()
        except Exception as e:
            logger.warning(f"Could not refresh the skill index, keeping the last one: {e}")

    async def import_legacy_files(self, directory: Path = LEGACY_SKILLS_DIR) -> int:
        """Move skill files left in the old container directory into the table, never overwriting a stored skill.
        The skills folder takes them from there when it is first filled."""
        if not directory.is_dir():
            return 0
        imported = 0
        for path in sorted(directory.glob("*.md")):
            try:
                parsed = parse_markdown(path)
                if parsed is None:
                    continue
                entry, body = parsed
                if await self.repo.get(entry.name) is None:
                    await self.repo.upsert(entry.name, entry.description, entry.tags, body, motivated_by=[])
                    imported += 1
            except Exception as e:
                logger.warning(f"Failed to import legacy skill file {path}: {e}")
        return imported

    async def retire_builtin(self) -> list[str]:
        """Delete the stored copies of the skills no longer shipped that the owner never edited; the names deleted."""
        retired: list[str] = []
        for name, bodies in RETIRED_BUILTIN_BODIES.items():
            try:
                existing = await self.repo.get(name)
                if existing is None:
                    continue
                digest = hashlib.sha256((existing.content or "").strip().encode("utf-8")).hexdigest()
                if digest in bodies:
                    await self.delete(name)
                    retired.append(name)
            except Exception as e:
                logger.warning(f"Failed to retire the shipped skill {name}: {e}")
        return retired

    async def migrate_shipped_copies(self) -> list[str]:
        """Delete the copies of the shipped skills left in the table or the folder; the names migrated (MAG-1082).

        A copy that is the deployed text or an earlier one (`SUPERSEDED_BUILTIN_BODIES`) is deleted. One the owner
        edited becomes a preference of that skill, by the owner, for every user who is not a technical account,
        then is deleted: nothing he wrote is lost. With no such user it stays, to be tried again at the next start.
        """
        from app.domain.instructions.service import instruction_service
        from app.domain.user.timezone import is_technical_account

        migrated: list[str] = []
        for name, entry in (load_shipped(self.shipped_dir) if self.shipped_dir else {}).items():
            try:
                copy = self.store.load(name)
                body = copy[1] if copy is not None else None
                if body is None:
                    stored = await self.repo.get(name)
                    if stored is None:
                        continue
                    body = stored.content or ""
                body = body.strip()
                if body and body != entry.content and not _is_superseded(name, body):
                    owners = [u for u in await instruction_repo.find_user_ids() if not await is_technical_account(u)]
                    if not owners:
                        logger.warning(f"Edited copy of the shipped skill {name} kept: no owner to give it to yet")
                        continue
                    for user_id in owners:
                        if body in [p.content for p in await instruction_repo.find_for_skill(user_id, name)]:
                            continue
                        await instruction_service.store(
                            user_id, body, kind=InstructionKind.SKILL, skill=name, author=AUTHOR_OWNER
                        )
                    logger.info(f"Edited copy of the shipped skill {name} kept as a preference of the owner")
                await self._delete(name)
                migrated.append(name)
            except Exception as e:
                logger.warning(f"Failed to migrate the copy of the shipped skill {name}: {e}")
        return migrated

    async def get_skill(self, name: str) -> Skill | None:
        return await self.repo.get(name)

    async def get(self, name: str, user_id: str | None = None) -> str | None:
        """Full skill as Markdown (frontmatter + body), or None if unknown. A shipped one is its deployed text,
        then the user's preferences for it."""
        shipped = self.shipped.get(name)
        if shipped is not None:
            preferences = await shipped_preferences(user_id) if user_id else {}
            body = with_preferences(shipped.content, preferences.get(name, []))
            return render_markdown(shipped.name, shipped.description, shipped.tags, body)
        skill = await self.repo.get(name)
        if skill is None:
            return None
        return render_markdown(skill.name, skill.description, list(skill.tags or []), skill.content)

    def list_all(self) -> list[SkillEntry]:
        return list(self.entries)

    def _remember(self, entry: SkillEntry) -> None:
        self.entries = [e for e in self.entries if e.name != entry.name] + [entry]

    async def _publish(self, user_id: str, payload: dict) -> None:
        try:
            await self._publisher.publish(topics.for_user(topics.SKILLS, user_id), payload)
        except Exception as e:
            logger.warning(f"Failed to publish skill event: {e}")

    def _locked(self, name: str) -> bool:
        current = self.store.load(name)
        return current is not None and current[0].locked

    async def create(
        self,
        name: str,
        description: str,
        tags: list[str],
        content: str,
        user_id: str,
        by_owner: bool = False,
        *,
        motivated_by: list[dict] | None = None,
        note: str | None = None,
    ) -> SkillEntry:
        """Write a skill's file (replacing one of the same name), update the table and the index, publish to Mercure.

        `by_owner` (the admin) locks the skill; without it, a locked skill of that name raises `SkillLocked`.
        A shipped skill raises `ShippedSkill`."""
        self._refuse_shipped(name)
        if not by_owner and self._locked(name):
            raise SkillLocked(name)
        content = content.strip()
        await self.store.save(name, description, tags, content, locked=by_owner)
        skill = await self.repo.upsert(
            name, description, tags, content, author=_author(by_owner), motivated_by=motivated_by, note=note
        )
        entry = _entry(skill)
        entry.locked = by_owner
        self._remember(entry)
        await self._publish(user_id, {"name": entry.name, "description": entry.description, "tags": entry.tags})
        return entry

    async def update(
        self,
        name: str,
        description: str | None = None,
        tags: list[str] | None = None,
        content: str | None = None,
        user_id: str = "default",
        by_owner: bool = False,
        *,
        author: str | None = None,
        motivated_by: list[dict] | None = None,
        note: str | None = None,
    ) -> SkillEntry | None:
        """`author` names who the version is by (the evening review); without it, the owner or Maggie."""
        self._refuse_shipped(name)
        current = self.store.load(name)
        if current is None:
            stored = await self.repo.get(name)
            if stored is None:
                return None
            current = (_entry(stored), stored.content or "")
        entry, body = current
        if entry.locked and not by_owner:
            raise SkillLocked(name)
        locked = by_owner or entry.locked
        new_description = entry.description if description is None else description
        new_tags = entry.tags if tags is None else tags
        new_content = body if content is None else content.strip()
        await self.store.save(name, new_description, new_tags, new_content, locked=locked)
        skill = await self.repo.upsert(
            name,
            new_description,
            new_tags,
            new_content,
            author=author or _author(by_owner),
            motivated_by=motivated_by,
            note=note,
        )
        entry = _entry(skill)
        entry.locked = locked
        self._remember(entry)
        await self._publish(user_id, {"name": entry.name, "description": entry.description, "tags": entry.tags})
        return entry

    async def patch(
        self,
        name: str,
        old_text: str,
        new_text: str,
        user_id: str = "default",
        *,
        author: str | None = None,
        motivated_by: list[dict] | None = None,
        note: str | None = None,
    ) -> SkillEntry | None:
        """Replace the one occurrence of `old_text` in the skill's text; the rest stays as it is."""
        self._refuse_shipped(name)
        current = self.store.load(name)
        if current is None:
            stored = await self.repo.get(name)
            if stored is None:
                return None
            current = (_entry(stored), stored.content or "")
        entry, body = current
        if entry.locked:
            raise SkillLocked(name)
        count = body.count(old_text)
        if count != 1:
            raise PassageNotFound(count)
        return await self.update(
            name,
            content=body.replace(old_text, new_text, 1),
            user_id=user_id,
            author=author,
            motivated_by=motivated_by,
            note=note,
        )

    async def revert(self, name: str, version: int, user_id: str = "default") -> SkillEntry:
        """Bring back what version `version` said, file and table, as a new version by the owner (MAG-1080).

        The lock stays as it is: a revert neither locks a skill nor unlocks it. Raises `UnknownVersion` (no such
        skill or version) or `AlreadyActive` (the skill already says it)."""
        self._refuse_shipped(name)
        stored = await self.repo.get(name)
        target = await rule_version_repo.get_version(RULE_SKILL, name, version)
        if stored is None or target is None:
            raise UnknownVersion(name)
        snapshot = dict(target.snapshot or {})
        description = str(snapshot.get("description") or "")
        tags = list(snapshot.get("tags") or [])
        content = str(snapshot.get("content") or "")
        active = (stored.description, list(stored.tags or []), stored.content)
        if version == stored.version or active == (description, tags, content):
            raise AlreadyActive(name)
        locked = self._locked(name)
        await self.store.save(name, description, tags, content, locked=locked)
        skill = await self.repo.upsert(
            name, description, tags, content, author=AUTHOR_OWNER, motivated_by=[], revert_of=version
        )
        entry = _entry(skill)
        entry.locked = locked
        self._remember(entry)
        await self._publish(user_id, {"name": entry.name, "description": entry.description, "tags": entry.tags})
        return entry

    async def delete(self, name: str, user_id: str = "default") -> bool:
        self._refuse_shipped(name)
        return await self._delete(name, user_id)

    async def _delete(self, name: str, user_id: str = "default") -> bool:
        # The row first: a pass that pushed the file's deletion must not find the row and take it for a table to move.
        had_row = await self.repo.delete(name)
        removed = await self.store.remove(name)
        if not had_row and not removed:
            return False
        self.entries = [e for e in self.entries if e.name != name]
        await self._publish(user_id, {"name": name, "deleted": True})
        return True

    def get_skills_index(self) -> str:
        """Build the system prompt section listing every skill (name and description only), sorted by name."""
        if not self.entries:
            return ""
        lines = ["\n\nCompétences disponibles (charge-les avec get_skill avant d'agir) :"]
        for entry in sorted(self.entries, key=lambda e: e.name):
            lines.append(f"- {entry.name}: {entry.description}")
        return "\n".join(lines)

    def skills_for_moment(self, moment: str, preferences: dict[str, list[str]] | None = None) -> str:
        """The full content of the skills tagged `moment:<moment>`, sorted by name, as a prompt section; a shipped
        one with the user's `preferences` for it below its text.

        Read from the entries `refresh()` just loaded. A skill that would take the section past
        MOMENT_SKILLS_MAX_CHARS is left out: it is still in the index, to be loaded with get_skill.
        Empty when no skill is tagged for the moment.
        """
        tag = f"{MOMENT_TAG_PREFIX}{moment}"
        header = "Compétences à appliquer maintenant (déjà chargées, inutile d'appeler get_skill) :"
        sections: list[str] = []
        size = len(header)
        for entry in sorted(self.entries, key=lambda e: e.name):
            if tag not in entry.tags:
                continue
            body = entry.content.strip()
            if entry.shipped:
                body = with_preferences(body, (preferences or {}).get(entry.name, []))
            section = f"\n\n## {entry.name}\n{body}"
            if size + len(section) > MOMENT_SKILLS_MAX_CHARS:
                logger.warning(f"Skill {entry.name} left out of the {moment} prompt: over the size cap")
                continue
            sections.append(section)
            size += len(section)
        if not sections:
            return ""
        return header + "".join(sections)


def _entry(skill: Skill) -> SkillEntry:
    return SkillEntry(
        name=skill.name,
        description=skill.description,
        tags=list(skill.tags or []),
        content=skill.content or "",
        version=int(getattr(skill, "version", None) or 1),
    )


def _author(by_owner: bool) -> str:
    return AUTHOR_OWNER if by_owner else AUTHOR_MAGGIE


async def shipped_preferences(user_id: str) -> dict[str, list[str]]:
    """The user's preferences for the shipped skills (MAG-1082): name -> their texts, oldest first. Never raises: a
    database hiccup costs the preferences, not the skill."""
    try:
        found = await instruction_repo.find_for_skill(user_id)
    except Exception as e:
        logger.warning(f"Could not read the preferences of the shipped skills: {e}")
        return {}
    preferences: dict[str, list[str]] = {}
    for instruction in found:
        if instruction.skill:
            preferences.setdefault(instruction.skill, []).append(instruction.content)
    return preferences


skill_index = SkillIndex(shipped_dir=SHIPPED_SKILLS_DIR)


def _is_superseded(name: str, content: str) -> bool:
    digest = hashlib.sha256(content.strip().encode("utf-8")).hexdigest()
    return digest in SUPERSEDED_BUILTIN_BODIES.get(name, frozenset())
