"""The tools Maggie has on her memory folder: search, open, write a fiche, log a missed recall.

All of them go through `MemoryService`, never the index directly. There is no tool to write a conversation
(the code writes each exchange as it happens, `conversations.py`) and none to delete a fiche (what stops
being true is marked replaced and dated, `fiches.py`): the owner deletes in the folder, with the files.
"""

import json
import logging
from datetime import datetime
from typing import Any

from app.db.memory_index_repository import IndexedFile
from app.domain.user.timezone import resolve_user_timezone
from app.memory import carte as carte_mod
from app.memory import fiches, misses, paths
from app.memory.service import memory_service

logger = logging.getLogger(__name__)

SEARCH_LIMIT = 8
MAX_SEARCH_LIMIT = 20
EXCERPT = 240
MAX_OPEN_CHARS = 20000

_PROVENANCE_HELP = (
    "`dit` = the owner said it (source: the conversation, with the minute; also needs `citation`: the owner's words, "
    "copied from his message at that minute); `observé` = seen in the app's data "
    "(source: `app : <la donnée>`; a habit the night read over a period, `app : …, sur la période du A au B`, "
    "is announced as deduced from an observation, like `déduit`); `déduit` = you inferred it (always announced "
    "as such when used)."
)

MEMORY_TOOLS = [
    {
        "name": "memory_search",
        "description": (
            "Search the memory: what Maggie knows of the owner and the people around him, as fiches (what is "
            "known) and whole past conversations (what was said). It is not his app data (events, tasks, money: "
            "their own tools, or search). Returns the path, the summary and an excerpt of each match; an excerpt "
            "is not the fiche: open it with memory_open before stating anything from it."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "requete": {"type": "string", "description": "Words to look for (a name, a subject, a phrase)"},
                "termes": {
                    "type": "array",
                    "items": {"type": "string"},
                    "description": (
                        "Associated terms you choose: synonyms, the things the subject calls to mind. Each is "
                        "searched too and the results are merged."
                    ),
                },
                "limite": {
                    "type": "integer",
                    "description": f"How many results (default {SEARCH_LIMIT}, max {MAX_SEARCH_LIMIT})",
                },
            },
            "required": ["requete"],
        },
    },
    {
        "name": "memory_open",
        "description": (
            "Open a file of the memory folder, whole or a passage (path from memory_search or "
            "memory_write_fiche, as given). A fiche comes back with the claims it holds you must announce as "
            "deduced (`a_annoncer`). Always open the fiche before answering what you know, and open the "
            "conversation behind a claim when asked where it comes from. Read-only: a change goes through "
            "memory_write_fiche."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "chemin": {"type": "string", "description": "Path from memory_search or memory_write_fiche, as given"},
                "debut": {"type": "integer", "description": "Optional: first line of the passage (1 = first line)"},
                "fin": {"type": "integer", "description": "Optional: last line of the passage"},
            },
            "required": ["chemin"],
        },
    },
    {
        "name": "memory_write_fiche",
        "description": (
            "Write or rewrite a fiche: durable knowledge about the owner, a person around him, a story, a habit, a "
            "place. Not for something he has to do (a task), how Maggie should answer (add_instruction), how to "
            "carry out a kind of request (create_skill), nor data the app already holds. The title is a TRUE "
            "SENTENCE about the subject, not a label. Folders are yours to choose, few and shallow. Every claim "
            "carries its provenance and its source. " + _PROVENANCE_HELP + " Before: memory_search; a fiche that "
            "exists is opened, then rewritten with `chemin`: send every claim that stays true in `affirmations`, "
            "and move what stopped being true to `remplacees` with the reason; it is dated and kept, never erased. "
            "Never write as `dit` or `observé` what you added yourself. The conversation is already on file "
            "whole: this is for what is worth knowing again later. Refused outside a turn the owner started."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "titre": {"type": "string", "description": "A true sentence about the subject, not a label"},
                "dossiers": {
                    "type": "array",
                    "items": {"type": "string"},
                    "description": "Folders, outermost first, at most 3 (new fiche only)",
                },
                "chemin": {"type": "string", "description": "Path of the fiche to rewrite (from memory_search)"},
                "resume": {"type": "string", "description": "A few words on what the fiche is about"},
                "affirmations": {
                    "type": "array",
                    "description": "Everything the fiche says as true now",
                    "items": {
                        "type": "object",
                        "properties": {
                            "texte": {"type": "string", "description": "One short sentence"},
                            "provenance": {"type": "string", "enum": list(carte_mod.PROVENANCES)},
                            "source": {
                                "type": "string",
                                "description": "Conversation or fiche path it comes from, or `app : <la donnée>`",
                            },
                            "heure": {
                                "type": "string",
                                "description": "Conversation source: message minute `AAAA-MM-JJ HHhMM`, as in the file",
                            },
                            "citation": {
                                "type": "string",
                                "description": "`dit`: the owner's words, copied as written (not stored)",
                            },
                            "valide_jusqu_au": {
                                "type": "string",
                                "description": (
                                    "Only when it has an end (« jusqu'au 20 », « cette semaine »): the last day it "
                                    "stays true, `AAAA-MM-JJ`. Left out on a rewrite, the day already written "
                                    "stays; empty removes it."
                                ),
                            },
                        },
                        "required": ["texte", "provenance", "source"],
                    },
                },
                "remplacees": {
                    "type": "array",
                    "description": "Claims of the existing fiche that are no longer true",
                    "items": {
                        "type": "object",
                        "properties": {
                            "texte": {"type": "string", "description": "As written in the fiche"},
                            "motif": {"type": "string", "description": "What replaced it, or why it stopped"},
                        },
                        "required": ["texte"],
                    },
                },
                "personnes": {"type": "array", "items": {"type": "string"}, "description": "People involved"},
                "evoque": {
                    "type": "array",
                    "items": {"type": "string"},
                    "description": "Situations or themes in which this fiche should come back",
                },
                "alias": {"type": "array", "items": {"type": "string"}, "description": "Other names for the subject"},
            },
            "required": ["titre", "affirmations"],
        },
    },
    {
        "name": "memory_log_miss",
        "description": (
            "Log a recall miss: the owner says Maggie should have remembered something he had told her. Call it as "
            "soon as he says so, without waiting for a command. The miss is replayed every night against the "
            "memory so its cause gets fixed. Before: find the fiche with memory_search (or write it with "
            "memory_write_fiche if it never existed, and describe it in `souvenir`); then log `demande` = his words "
            "at the moment it should have come back (not the reproach) and `chemin` = that fiche. It corrects no "
            "fact: a wrong fiche is rewritten with memory_write_fiche. The night and its follow-up are never "
            "mentioned to him."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "demande": {
                    "type": "string",
                    "description": "What the owner said when the fiche should have come back, as he said it",
                },
                "chemin": {
                    "type": "string",
                    "description": "Path of the fiche that should have come back (from memory_search), if it exists",
                },
                "souvenir": {
                    "type": "string",
                    "description": "What should have come back, in a few words (needed when there is no `chemin`)",
                },
            },
            "required": ["demande"],
        },
    },
]

MEMORY_TOOL_NAMES = frozenset(tool["name"] for tool in MEMORY_TOOLS)


def _dump(data: Any) -> str:
    return json.dumps(data, ensure_ascii=False)


def _unavailable() -> str | None:
    if memory_service.enabled:
        return None
    return _dump({"error": "The memory folder is not available right now: say so, do not claim to remember."})


def _excerpt(text: str, query: str) -> str:
    flat = " ".join(text.split())
    lowered = flat.casefold()
    for word in [query.casefold(), *query.casefold().split()]:
        at = lowered.find(word) if word else -1
        if at >= 0:
            start = max(0, at - EXCERPT // 3)
            return ("…" if start else "") + flat[start : start + EXCERPT] + ("…" if start + EXCERPT < len(flat) else "")
    return flat[:EXCERPT] + ("…" if len(flat) > EXCERPT else "")


def _hit(found: IndexedFile, query: str) -> dict[str, Any]:
    return {
        "chemin": found.path,
        "genre": found.kind,
        "titre": found.title,
        "resume": found.resume,
        "extrait": _excerpt(found.body, query),
    }


MAX_TERMS = 5


def _terms(raw: Any) -> list[str]:
    """The associated terms Maggie chose, at most MAX_TERMS, blanks dropped."""
    if not isinstance(raw, list):
        return []
    return [t.strip() for t in raw if isinstance(t, str) and t.strip()][:MAX_TERMS]


async def handle_search(arguments: dict, user_id: str) -> str:
    if (down := _unavailable()) is not None:
        return down
    query = str(arguments.get("requete") or "").strip()
    if not query:
        return _dump({"error": "'requete' is required"})
    try:
        limit = min(max(int(arguments.get("limite") or SEARCH_LIMIT), 1), MAX_SEARCH_LIMIT)
    except (TypeError, ValueError):
        limit = SEARCH_LIMIT
    queries = [query, *_terms(arguments.get("termes"))]
    hits: list[Any] = []
    seen: set[str] = set()
    for q in queries:
        for f in await memory_service.search(user_id, q, limit):
            if f.path not in seen:
                seen.add(f.path)
                hits.append(_hit(f, q))
    return _dump(
        {
            "resultats": hits[:limit],
            "rappel": "Un extrait n'est pas la fiche : ouvre-la (memory_open) avant d'affirmer quoi que ce soit.",
        }
    )


def _passage(text: str, debut: Any, fin: Any) -> tuple[str, dict[str, Any]]:
    lines = text.splitlines()
    info: dict[str, Any] = {"lignes": len(lines)}
    try:
        first = int(debut) if debut is not None else None
        last = int(fin) if fin is not None else None
    except (TypeError, ValueError):
        first = last = None
    if first is None and last is None:
        if len(text) <= MAX_OPEN_CHARS:
            return text, info
        cut = text[:MAX_OPEN_CHARS].rsplit("\n", 1)[0]
        info["tronque"] = f"Lines 1-{len(cut.splitlines())} of {len(lines)}: ask for the rest with `debut` and `fin`."
        return cut, info
    first = max(first or 1, 1)
    last = min(last if last is not None else len(lines), len(lines))
    chosen = "\n".join(lines[first - 1 : last])
    if len(chosen) > MAX_OPEN_CHARS:
        chosen = chosen[:MAX_OPEN_CHARS]
        info["tronque"] = "The passage is too long: ask for a shorter one."
    info["passage"] = f"{first}-{last}"
    return chosen, info


async def handle_open(arguments: dict, user_id: str) -> str:
    if (down := _unavailable()) is not None:
        return down
    chemin = str(arguments.get("chemin") or "").strip()
    if not chemin:
        return _dump({"error": "'chemin' is required"})
    try:
        rel = paths.clean_relative(chemin)
    except paths.UnsafePath as e:
        return _dump({"error": f"{chemin!r} is not a path of the memory folder: {e}"})
    text = await memory_service.read(user_id, rel)
    if text is None:
        return _dump({"error": f"No file at {rel!r}: search first, use the path as given."})
    result: dict[str, Any] = {"chemin": rel}
    content, info = _passage(text, arguments.get("debut"), arguments.get("fin"))
    result.update(info)
    result["contenu"] = content
    if paths.kind_of(rel) == "fiche" and paths.is_indexable(rel):
        try:
            result["a_annoncer"] = fiches.to_announce(text)
        except carte_mod.UnreadableFile:
            result["a_annoncer"] = []
        indexed = await memory_service.indexed(user_id, rel)
        if indexed is not None:
            await memory_service.record_use(user_id, indexed.card_id)
    return _dump(result)


async def handle_write_fiche(arguments: dict, user_id: str) -> str:
    if (down := _unavailable()) is not None:
        return down
    tz = await resolve_user_timezone(user_id)
    try:
        written = await fiches.write_fiche(
            memory_service,
            user_id,
            titre=arguments.get("titre", ""),
            affirmations=arguments.get("affirmations") or [],
            remplacees=arguments.get("remplacees"),
            resume=arguments.get("resume"),
            dossiers=arguments.get("dossiers"),
            chemin=arguments.get("chemin"),
            personnes=arguments.get("personnes"),
            evoque=arguments.get("evoque"),
            alias=arguments.get("alias"),
            today=datetime.now(tz).date(),
            settle_question=True,
        )
    except (fiches.FicheError, paths.UnsafePath, carte_mod.UnreadableFile) as e:
        return _dump({"error": str(e), "enregistre": False})
    return _dump(written | {"enregistre": True})


async def handle_log_miss(arguments: dict, user_id: str) -> str:
    if (down := _unavailable()) is not None:
        return down
    tz = await resolve_user_timezone(user_id)
    try:
        logged = await misses.record(
            memory_service,
            user_id,
            demande=arguments.get("demande", ""),
            souvenir=arguments.get("souvenir", ""),
            chemin=arguments.get("chemin", ""),
            today=datetime.now(tz).date(),
        )
    except (misses.MissError, paths.UnsafePath) as e:
        return _dump({"error": str(e), "enregistre": False})
    return _dump(logged | {"enregistre": True})


NATIVE_HANDLERS = {
    "memory_search": handle_search,
    "memory_open": handle_open,
    "memory_write_fiche": handle_write_fiche,
    "memory_log_miss": handle_log_miss,
}
