"""The skills as Markdown files (MAG-218, ADR-011): what the owner teaches Maggie is memory, so he can open it.

The same machinery as the memory folder, with its own scope: `MemoryService`'s client, outbox, push
with compare-before-push, pull, conflicts and degraded mode, pointed at `Compétences/` instead of a user's
`Mémoire/`. The folder is global — skills carry no `user_id` until MAG-108 — so it sits outside every
user's folder, and the archive of the knowledge never holds a skill.

The files are the only truth. The `skill` table is an index derived from them: each pass of the
synchronisation reads the files and brings the table in step, so a file the owner corrected in the bucket
reaches the next prompt. A skill is identified by the `name` of its frontmatter, never by the file name.
"""

import logging
from collections.abc import Callable
from datetime import datetime
from pathlib import Path
from typing import Any

from app.config import settings
from app.db.memory_index_model import OP_DELETE
from app.db.memory_index_repository import memory_outbox_repo
from app.db.skill_repository import SkillRepository, skill_repo
from app.memory import paths
from app.memory.bucket import Bucket, BucketError
from app.memory.service import MemoryService, PassReport, memory_service
from app.metrics import MEMORY_DEGRADED
from app.skills.document import SkillEntry, parse_markdown, render_markdown
from app.skills.shipped import SHIPPED_SKILLS_DIR, load_shipped

logger = logging.getLogger(__name__)

SCOPE = paths.SKILLS_SCOPE
# Not Markdown: it travels nowhere and is no skill, it only tells that the folder was filled once.
MIGRATION_MARK = ".premier-remplissage"


class SkillFiles(MemoryService):
    # No generated file lives here: once the last skill is deleted the folder is truly empty.
    guard_empty_listing = False

    def __init__(
        self,
        bucket: Bucket | None,
        root: Path,
        *,
        repo: SkillRepository | None = None,
        clock: Callable[[], datetime] | None = None,
        shipped_dir: Path | None = SHIPPED_SKILLS_DIR,
        **kwargs: Any,
    ) -> None:
        super().__init__(bucket, root, clock=clock, **kwargs)
        self.repo = repo or skill_repo
        self.shipped_dir = shipped_dir
        self._migrated = False

    def _check_scope(self, scope: str) -> str:
        if scope != SCOPE:
            raise paths.UnsafePath(f"{scope!r} is not the scope of the skills")
        return scope

    def _is_scope(self, scope: str) -> bool:
        return scope == SCOPE

    def _publish_degraded(self) -> None:
        # The gauge is the memory's: this scope may raise it, never lower it under a memory still cut.
        if self.degraded():
            MEMORY_DEGRADED.set(1)

    async def users(self) -> list[str]:
        return [SCOPE]

    async def journal(self, user_id: str, text: str) -> None:
        logger.info("Skills folder: %s", text)

    async def _generate(self, *args: object, **kwargs: object) -> None:
        """The skills folder holds the owner's documents and nothing Maggie writes about them."""

    # ------------------------------------------------------------------ the files

    async def catch_up(self) -> None:
        """Before a prompt is built: start a catch-up with the bucket, never wait for it.

        The owner's correction reaches the table once the pass has reindexed: the next turn at the latest."""
        self.catch_up_soon(SCOPE)

    def _scan(self) -> list[tuple[str, SkillEntry, str]]:
        """(file, entry, body) of every skill file that can be read; Conflits/ holds set-aside versions, not skills."""
        folder = self.folder(SCOPE)
        found: list[tuple[str, SkillEntry, str]] = []
        for rel in folder.files():
            if rel.split("/", 1)[0] == paths.CONFLICTS_DIR:
                continue
            text = folder.read(rel)
            parsed = parse_markdown(text, default_name=Path(rel).stem) if text is not None else None
            if parsed is None:
                logger.warning("Skill file %s has no readable frontmatter: left out of the index", rel)
                continue
            found.append((rel, *parsed))
        return found

    def documents(self) -> dict[str, tuple[str, SkillEntry, str]]:
        """name -> (file, entry, body). Two files of one name: the first one (by path) is used."""
        found: dict[str, tuple[str, SkillEntry, str]] = {}
        for rel, entry, body in self._scan():
            if entry.name in found:
                logger.warning("Skill %s is in %s and %s: the first one is used", entry.name, found[entry.name][0], rel)
                continue
            found[entry.name] = (rel, entry, body)
        return found

    def indexed(self) -> dict[str, tuple[str, SkillEntry, str]]:
        """The documents the table is built from: a file named like a shipped skill is not one (MAG-1082), the
        deployed text is."""
        documents = self.documents()
        shipped = set(load_shipped(self.shipped_dir)) if self.shipped_dir else set()
        for name in sorted(shipped & set(documents)):
            logger.warning("Skill file %s holds the shipped skill %s: left out of the index", documents[name][0], name)
            del documents[name]
        return documents

    def load(self, name: str) -> tuple[SkillEntry, str] | None:
        found = self.documents().get(name)
        return (found[1], found[2]) if found else None

    async def save(self, name: str, description: str, tags: list[str], content: str, *, locked: bool = False) -> str:
        """Write the skill's file (replacing the one of that name), queue it for the bucket. Returns the file."""
        text = render_markdown(name, description, tags, content, locked=locked)
        folder = self.folder(SCOPE)
        existing = self.documents().get(name)
        rel = existing[0] if existing else paths.unique_relative("", paths.filename_for(name), folder.files())
        async with self._lock(self._index_locks, SCOPE):
            await self._save_local_and_queue(SCOPE, rel, text)
        self.schedule(SCOPE)
        return rel

    async def remove(self, name: str) -> bool:
        """Delete the skill's file now, from the bucket at the next push. False when no file holds that name."""
        folder = self.folder(SCOPE)
        files = [rel for rel, entry, _ in self._scan() if entry.name == name]
        if not files:
            return False
        async with self._lock(self._file_locks, SCOPE):
            for rel in files:
                known = folder.load_state().get(rel)
                folder.delete(rel)
                await memory_outbox_repo.enqueue(SCOPE, rel, OP_DELETE, None, known.etag if known else None)
        self.schedule(SCOPE)
        return True

    # ------------------------------------------------------------------ the derived table

    async def _reconcile_index(self, user_id: str, report: PassReport) -> None:
        """Bring the `skill` table in step with the files. Runs after a pass that reached the bucket."""
        async with self._lock(self._index_locks, SCOPE):
            documents = self.indexed()
            rows = {row.name: row for row in await self.repo.list_all()}
            if not documents and rows and await self._first_run():
                await self._move_table_to_files(list(rows.values()))
                report.again = True
                documents = self.indexed()
            if documents:
                await self._mark_migrated()
            pending = await self._pending_names()
            for name, (_, entry, body) in documents.items():
                row = rows.get(name)
                if row is None or (row.description, list(row.tags or []), row.content) != (
                    entry.description,
                    entry.tags,
                    body,
                ):
                    # No turn is its motive: a pass started from a tool call runs in that turn's context.
                    await self.repo.upsert(name, entry.description, entry.tags, body, motivated_by=[])
                    report.reindexed += 1
            for name in sorted(set(rows) - set(documents) - pending):
                await self.repo.delete(name)
                report.reindexed += 1

    async def _first_run(self) -> bool:
        """The folder has never been filled: no file, nothing waiting to be pushed, and no mark left by a first fill.
        An empty folder alone proves nothing — it is also what the owner leaves by deleting the last skill."""
        if self.folder(SCOPE).files() or await memory_outbox_repo.pending(SCOPE):
            return False
        return not await self._is_marked()

    def _local_mark(self) -> Path:
        return paths.local_top(self.root, SCOPE) / MIGRATION_MARK

    async def _is_marked(self) -> bool:
        if self._migrated:
            return True
        if self.enabled:
            assert self.bucket is not None
            try:
                found = await self.bucket.head(paths.bucket_prefix(SCOPE) + MIGRATION_MARK) is not None
            except BucketError:
                found = True  # not sure: better no move than a skill coming back from the dead
        else:
            found = self._local_mark().exists()
        self._migrated = found
        return found

    async def _mark_migrated(self) -> None:
        """Leave a mark, next to the files and not among them, that the folder has been filled once."""
        if await self._is_marked():
            return
        try:
            if self.enabled:
                assert self.bucket is not None
                await self.bucket.put(paths.bucket_prefix(SCOPE) + MIGRATION_MARK, b"")
            else:
                self._local_mark().parent.mkdir(parents=True, exist_ok=True)
                self._local_mark().touch()
        except (BucketError, OSError) as e:
            logger.warning("Could not leave the mark of the skills' first fill: %s", e)
            return
        self._migrated = True

    async def _move_table_to_files(self, rows: list) -> None:
        """The skills of MAG-187 leave the table for files, never over a file that is already there."""
        folder = self.folder(SCOPE)
        for row in rows:
            rel = paths.unique_relative("", paths.filename_for(row.name), folder.files())
            if folder.exists(rel):
                continue
            text = render_markdown(row.name, row.description, list(row.tags or []), row.content or "")
            await self._save_local_and_queue(SCOPE, rel, text)
        await self._mark_migrated()
        logger.info("Moved %d skill(s) from the table to the skills folder", len(rows))

    async def _pending_names(self) -> set[str]:
        """Skills written here (or by another pod) whose file has not reached the bucket: their row stays."""
        names: set[str] = set()
        for entry in await memory_outbox_repo.pending(SCOPE):
            parsed = parse_markdown(entry.body, default_name=Path(entry.path).stem) if entry.body else None
            if parsed is not None:
                names.add(parsed[0].name)
        return names

    # ------------------------------------------------------------------ boot and rebuild

    async def start_up(self) -> None:
        """At boot: take the bucket's files and build the table from them, then keep both in step.

        A bucket that does not answer leaves the table as it is, unless the local copy has files to build
        it from: a stale index is better than no skill at all.
        """
        if self.enabled:
            try:
                await self.sync_user(SCOPE)
            except BucketError as e:
                logger.warning("Skills folder not reached at boot, the index stays as it is: %s", e)
                if self.folder(SCOPE).files():
                    await self._reconcile_index(SCOPE, PassReport())
            finally:
                self.start()
            return
        await self._reconcile_index(SCOPE, PassReport())

    async def rebuild_table(self) -> int:
        """Empty the table and rebuild it from the files. Returns the number of skills.

        The bucket is read first when it answers. With no file to build from, the table is left alone
        rather than emptied: it is then the last copy there is.
        """
        if self.enabled:
            try:
                await self.sync_user(SCOPE)
            except BucketError as e:
                logger.warning("Rebuilding the skills from the local copy: %s", e)
        async with self._lock(self._index_locks, SCOPE):
            documents = self.indexed()
            if not documents:
                if await self.repo.list_all():
                    logger.critical("Not rebuilding the skills: no file to rebuild them from")
                return 0
            for row in await self.repo.list_all():
                await self.repo.delete(row.name)
            for name, (_, entry, body) in documents.items():
                await self.repo.upsert(name, entry.description, entry.tags, body, motivated_by=[])
            return len(documents)


def build_skill_files() -> SkillFiles:
    return SkillFiles(
        memory_service.bucket,
        Path(settings.memory_local_dir),
        interval_seconds=settings.memory_sync_interval_seconds,
        max_backoff_seconds=settings.memory_sync_max_backoff_seconds,
        turn_max_age_seconds=settings.memory_turn_sync_max_age_seconds,
        turn_timeout_seconds=settings.memory_turn_sync_timeout_seconds,
    )


skill_files = build_skill_files()
