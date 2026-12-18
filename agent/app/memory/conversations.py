"""The first layer of the memory: every conversation, whole, never rewritten.

A thread (`context_id`) is one file, `Conversations/AAAA/MM/AAAA-MM-JJ HHhMM — <sujet>.md`, dated at the
minute of its first message. Each message is added at the end with its own minute, an anchor
(`<!-- msg: <id> -->`) that tells a later pass it is already there, and its text as it was said. Nothing
above is ever touched: `MemoryService.write` refuses a conversation whose new text does not start with the
old one. This is written by the code after each answer, not by a tool the model would have to remember to
call — a phrase said in passing is in the file whatever the model did with it.

A question is stored before its thread is known (the router answers while the turn runs), so a pass is made
when the *answer* is stored: it adds every message of the thread the file does not hold yet. Messages with
no thread at all go to a file of their day.
"""

import asyncio
import logging
import re
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any
from zoneinfo import ZoneInfo

import yaml

from app.error_tracking import capture_error
from app.llm.image import PHOTO_ONLY
from app.memory import carte as carte_mod
from app.memory import paths
from app.memory.carte import Carte
from app.memory.service import MemoryService, memory_service
from app.memory.ulid import is_ulid

logger = logging.getLogger(__name__)

ROLE_NAMES = {"user": "Propriétaire", "assistant": "Maggie"}
NO_THREAD_SUBJECT = "Hors d'un fil"
_KEY = re.compile(r"^contexte:\s*(\S+)\s*$", re.MULTILINE)
_HEAD = 600

_locks: dict[tuple[str, str], asyncio.Lock] = {}
_files: dict[str, dict[str, str]] = {}


def anchor(message_id: str) -> str:
    return f"<!-- msg: {message_id} -->"


def _as_local(when: datetime | None, tz: ZoneInfo) -> datetime:
    when = when or datetime.now(UTC)
    if when.tzinfo is None:
        when = when.replace(tzinfo=UTC)
    return when.astimezone(tz)


def _tool_names(blocks: Any) -> list[str]:
    names: list[str] = []
    for turn in blocks if isinstance(blocks, list) else []:
        content = turn.get("content") if isinstance(turn, dict) else None
        for block in content if isinstance(content, list) else []:
            if isinstance(block, dict) and block.get("type") == "tool_use" and block.get("name"):
                names.append(str(block["name"]))
    return list(dict.fromkeys(names))


def render_message(msg: Any, tz: ZoneInfo) -> str:
    when = _as_local(msg.created_at, tz)
    role = ROLE_NAMES.get(msg.role, msg.role)
    # A message of photos alone says so (MAG-1102); the photos themselves stay in their own folder of the bucket.
    content = msg.content.strip() or (PHOTO_ONLY if getattr(msg, "photos", None) is not None else "")
    lines = [f"## {when:%Y-%m-%d %Hh%M} — {role}", anchor(msg.id), "", content]
    tools = _tool_names(getattr(msg, "blocks", None))
    if tools:
        lines += ["", f"_Outils appelés : {', '.join(tools)}_"]
    if getattr(msg, "interrupted", False):
        lines += ["", "_Réponse coupée par le propriétaire : seul ce qui précède a été dit._"]
    return "\n".join(lines) + "\n\n"


_MESSAGE = re.compile(
    rf"^## (?P<heure>\d{{4}}-\d{{2}}-\d{{2}} \d{{1,2}}h\d{{2}}) — (?P<role>{'|'.join(ROLE_NAMES.values())})[ \t]*$",
    re.MULTILINE,
)
_ANCHOR = re.compile(r"^<!-- msg: .*? -->[ \t]*\n?", re.MULTILINE)


@dataclass
class Message:
    heure: str
    role: str
    content: str


def messages_of(text: str) -> list[Message]:
    """The messages of a conversation file, as they stand: minute, speaker, text (the anchors left out)."""
    body = carte_mod.split(text)[1]
    found = list(_MESSAGE.finditer(body))
    out: list[Message] = []
    for index, match in enumerate(found):
        end = found[index + 1].start() if index + 1 < len(found) else len(body)
        content = _ANCHOR.sub("", body[match.end() : end].lstrip("\n"), count=1).strip()
        out.append(Message(match.group("heure"), match.group("role"), content))
    return out


def _header(key: str, subject: str, first: datetime) -> str:
    head = yaml.safe_dump(
        {"contexte": key, "sujet": subject, "debut": first.isoformat(timespec="minutes")},
        allow_unicode=True,
        sort_keys=False,
        default_flow_style=False,
    ).rstrip("\n")
    return (
        f"---\n{head}\n---\n\n# {subject}\n\n"
        "> Conversation entière : on n'y ajoute qu'à la suite, rien de ce qui est écrit plus haut ne change.\n\n"
    )


def _lock(user_id: str, key: str) -> asyncio.Lock:
    return _locks.setdefault((user_id, key), asyncio.Lock())


def _scan(service: MemoryService, user_id: str) -> dict[str, str]:
    folder = service.folder(user_id)
    found: dict[str, str] = {}
    prefix = f"{paths.CONVERSATIONS_DIR}/"
    for rel in folder.files():
        if not rel.startswith(prefix):
            continue
        text = folder.read(rel)
        match = _KEY.search(text[:_HEAD]) if text else None
        if match:
            found.setdefault(match.group(1), rel)
    return found


def find_file(service: MemoryService, user_id: str, key: str) -> str | None:
    """The conversation file of a thread: remembered, else read from the heads of the files themselves.

    Synchronous, and it reads the folder: from a coroutine, call it through `asyncio.to_thread`.
    """
    known = _files.get(user_id)
    rel = known.get(key) if known is not None else None
    if rel is not None and service.folder(user_id).exists(rel):
        return rel
    known = _files[user_id] = _scan(service, user_id)
    return known.get(key)


def _locate(service: MemoryService, user_id: str, key: str) -> tuple[str | None, str | None]:
    """A thread's file and what it holds: reads the folder, so off the event loop."""
    rel = find_file(service, user_id, key)
    current = service.folder(user_id).read(rel) if rel else None
    return rel, current


def _new_path(service: MemoryService, user_id: str, first: datetime, subject: str) -> str:
    """The path of a thread's new file, clear of the files already in the folder: reads the folder."""
    return paths.conversation_relative(first, subject, service.folder(user_id).files())


async def append_messages(
    user_id: str,
    key: str,
    subject: str,
    messages: list[Any],
    *,
    tz: ZoneInfo,
    service: MemoryService | None = None,
) -> str | None:
    """Add to the thread's file the messages it does not hold yet. Returns the file, None when nothing was written."""
    service = service or memory_service
    ordered = sorted(messages, key=lambda m: _as_local(m.created_at, tz))
    if not ordered:
        return None
    async with _lock(user_id, key):
        rel, current = await asyncio.to_thread(_locate, service, user_id, key)
        fresh = [m for m in ordered if current is None or anchor(m.id) not in current]
        if not fresh:
            return rel
        blocks = "".join(render_message(m, tz) for m in fresh)
        if rel is None or current is None:
            first = _as_local(fresh[0].created_at, tz)
            rel = await asyncio.to_thread(_new_path, service, user_id, first, subject)
            text = _header(key, subject, first) + blocks
        else:
            text = current + ("" if current.endswith("\n") else "\n") + blocks
        await service.write(user_id, rel, text, conversation=True, journal=False)
        _files.setdefault(user_id, {})[key] = rel
        return rel


async def update_carte(
    user_id: str,
    key: str,
    change: Callable[[Carte], Carte],
    *,
    reason: str,
    service: MemoryService | None = None,
) -> str | None:
    """Rewrite the carte on top of a thread's file; the messages below it are carried over byte for byte.

    `change` gets the carte as it is and returns the one to write. The lock is the one the messages are
    added under, so a message arriving meanwhile is not lost. Returns the file, None when the thread has
    none yet. Raises `UnreadableFile` when the owner left the carte in a state that cannot be read.
    """
    service = service or memory_service
    async with _lock(user_id, key):
        rel, current = await asyncio.to_thread(_locate, service, user_id, key)
        if rel is None or current is None:
            return None
        carte = change(carte_mod.parse(current).carte)
        text = carte_mod.render_head(carte, extra_first=True) + carte_mod.split(current)[1]
        if text != current:
            await service.write(user_id, rel, text, conversation=True, reason=reason)
        return rel


def key_of(service: MemoryService, user_id: str, rel: str) -> str | None:
    """The thread a conversation file belongs to, read from its head."""
    text = service.folder(user_id).read(rel)
    match = _KEY.search(text[:_HEAD]) if text else None
    return match.group(1) if match else None


async def update_carte_of_file(
    user_id: str, rel: str, change: Callable[[Carte], Carte], *, reason: str, service: MemoryService | None = None
) -> bool:
    """`update_carte` for a conversation known by its file. False when the file is gone or has no thread key."""
    service = service or memory_service
    key = await asyncio.to_thread(key_of, service, user_id, rel)
    if key is None:
        return False
    found = await asyncio.to_thread(find_file, service, user_id, key)
    if found != rel:
        _files.setdefault(user_id, {})[key] = rel
    return await update_carte(user_id, key, change, reason=reason, service=service) is not None


async def record(msg: Any) -> None:
    """Called when a message is stored: an answer brings its thread's missing messages into the file."""
    if msg.role != "assistant":
        return
    await record_thread(msg.user_id, msg.context_id, last=msg)


async def record_thread(
    user_id: str, context_id: str | None, *, last: Any = None, service: MemoryService | None = None
) -> None:
    """Bring into the file of a thread (or of the day, when there is none) the messages it does not hold yet.

    Called when an answer is stored, when the router tags a question with its thread and before a memory
    tool runs, so what was just said is on file before anything cites it. Never raises: the answer matters more.
    """
    service = service or memory_service
    if not service.enabled or not is_ulid(user_id):
        return
    try:
        await _record(service, user_id, context_id, last)
    except Exception as exc:
        logger.exception("Could not write the conversation of %s (thread %s) into its file", user_id, context_id)
        capture_error(exc, user_id=user_id, context_id=context_id)


async def _record(service: MemoryService, user_id: str, context_id: str | None, last: Any) -> None:
    from app.db.context_repository import context_repo
    from app.db.message_repository import message_repo
    from app.domain.user.timezone import resolve_user_timezone

    tz = await resolve_user_timezone(user_id)
    if context_id:
        context = await context_repo.get(context_id)
        subject = str(context.label) if context else NO_THREAD_SUBJECT
        thread = await message_repo.find_by_context(context_id, user_id=user_id, limit=500)
        key = context_id
    else:
        today = _as_local(last.created_at if last is not None else None, tz).date()
        recent = await message_repo.find_recent(user_id, 40)
        thread = [m for m in recent if m.context_id is None and _as_local(m.created_at, tz).date() == today]
        subject = NO_THREAD_SUBJECT
        key = f"jour-{today:%Y-%m-%d}"
    if last is not None and all(m.id != last.id for m in thread):
        thread.append(last)
    await append_messages(user_id, key, subject, thread, tz=tz, service=service)
