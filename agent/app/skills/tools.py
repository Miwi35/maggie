import json

from app.skills.cleanup import CleanedSkill, clean_skill
from app.skills.index import LOCKED_SKILL_DETAIL, PassageNotFound, SkillLocked, skill_index
from app.skills.inventory import INVENTORY_SKILL, build_inventory
from app.skills.shipped import SHIPPED_SKILL_DETAIL, ShippedSkill

# Skill tools (always available — chat + proaction)
SKILL_TOOLS = [
    {
        "name": "create_skill",
        "description": (
            "Create a skill: a procedure Maggie follows for a kind of request (when asked X, do Y), in markdown, "
            "listed by name and description in the prompt and loaded with get_skill. "
            "A general rule about how she should act is a skill, even about reminders or notifications. "
            "Tone and wording are a 'behavior' directive (add_instruction), when she acts on her own a 'planning' "
            "one, one run at a set time schedule_proaction, knowledge about the owner or the people around him "
            "a fiche (memory_write_fiche). "
            "The text is re-read to remove personal details: a fact about the owner goes in a fiche. "
            "Before: list_skills; a skill that already covers it is changed with update_skill, never doubled. "
            "The owner sees and edits skills in the admin, Réglages \u203a Agent \u203a Compétences. "
            "Tag the moment it applies, from what he said: 'moment:chat' (when he asks something), "
            "'moment:proaction' (when a reminder or a proaction comes due), 'moment:planification' (the daily "
            "planning). A skill tagged with a moment is put in full in the prompt at that moment; one without "
            "stays in the index only."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "name": {
                    "type": "string",
                    "description": "Unique skill name (kebab-case)",
                },
                "description": {
                    "type": "string",
                    "description": "Short description of what the skill does",
                },
                "tags": {
                    "type": "array",
                    "items": {"type": "string"},
                    "description": (
                        "Keywords describing the skill, plus the moment it applies "
                        "(e.g. ['rappel', 'notification', 'moment:proaction'])"
                    ),
                },
                "content": {
                    "type": "string",
                    "description": "The full skill procedure in markdown",
                },
            },
            "required": ["name", "description", "tags", "content"],
        },
    },
    {
        "name": "list_skills",
        "description": (
            "List the skills (name, description, tags). Read it before create_skill: "
            "a skill that already covers the request is updated, not created again."
        ),
        "input_schema": {
            "type": "object",
            "properties": {},
        },
    },
    {
        "name": "get_skill",
        "description": (
            "Charge une compétence de l'index « Compétences disponibles ». Quand sa description couvre la "
            "demande, charge-la au premier round, en même temps que tes premières lectures, "
            "et suis-la avant d'écrire."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "name": {
                    "type": "string",
                    "description": "The skill name to load",
                },
            },
            "required": ["name"],
        },
    },
    {
        "name": "update_skill",
        "description": (
            "Change a skill that exists (name from list_skills); read it with get_skill first, since content "
            "replaces the whole text. To fix one step, patch_skill. Tags replace the old ones: keep them, "
            "and add or fix the moment the skill applies ('moment:chat', 'moment:proaction', "
            "'moment:planification') when the user says when it should be applied."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "name": {
                    "type": "string",
                    "description": "The skill name to update",
                },
                "content": {
                    "type": "string",
                    "description": "New skill content (optional)",
                },
                "description": {
                    "type": "string",
                    "description": "New description (optional)",
                },
                "tags": {
                    "type": "array",
                    "items": {"type": "string"},
                    "description": "New tags, moment tags included (optional; they replace the old ones)",
                },
            },
            "required": ["name"],
        },
    },
    {
        "name": "patch_skill",
        "description": (
            "Replace one passage of a skill that exists (name from list_skills), when a step no longer works: "
            "old_text must appear exactly once in its text (read it with get_skill first), new_text takes its "
            "place, the rest stays as it is."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "name": {"type": "string", "description": "The skill name to patch"},
                "old_text": {"type": "string", "description": "The passage to replace; appears exactly once"},
                "new_text": {"type": "string", "description": "The passage that takes its place"},
            },
            "required": ["name", "old_text", "new_text"],
        },
    },
    {
        "name": "delete_skill",
        "description": (
            "Delete a skill by name (from list_skills). "
            "A directive goes with delete_instruction, a scheduled run with cancel_proaction."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "name": {
                    "type": "string",
                    "description": "The skill name to delete",
                },
            },
            "required": ["name"],
        },
    },
]


def _locked_skill_result(e: SkillLocked) -> str:
    return json.dumps({"error": "locked", "skill": e.name, "detail": LOCKED_SKILL_DETAIL}, ensure_ascii=False)


def _shipped_skill_result(e: ShippedSkill) -> str:
    return json.dumps({"error": "shipped", "skill": e.name, "detail": SHIPPED_SKILL_DETAIL}, ensure_ascii=False)


async def _clean(user_id: str, *, description: str | None, content: str):
    from app.container import container

    return await clean_skill(container.llm_client, user_id, description=description, content=content)


def _skill_result(entry, cleaned) -> str:
    result = {"name": entry.name, "description": entry.description, "tags": entry.tags, "rewritten": cleaned.rewritten}
    if cleaned.rewritten:
        result["description"] = entry.description
        if cleaned.content:
            result["content"] = cleaned.content
    return json.dumps(result, ensure_ascii=False)


async def handle_create_skill(arguments: dict, user_id: str) -> str:
    name = arguments.get("name", "")
    description = arguments.get("description", "")
    tags = arguments.get("tags", [])
    content = arguments.get("content", "")
    if not name or not content:
        return json.dumps({"error": "'name' and 'content' are required"})
    if len(name) > 200:
        return json.dumps({"error": "'name' must be 200 characters or fewer"})
    if not isinstance(tags, list):
        return json.dumps({"error": "'tags' must be a list of strings"})
    if name == INVENTORY_SKILL:
        return json.dumps({"error": "'inventaire' is reserved: the generated inventory, read with get_skill"})
    if skill_index.is_shipped(name):
        return _shipped_skill_result(ShippedSkill(name))
    cleaned = await _clean(user_id, description=description, content=content)
    try:
        entry = await skill_index.create(name, cleaned.description, tags, cleaned.content, user_id)
    except SkillLocked as e:
        return _locked_skill_result(e)
    except ShippedSkill as e:
        return _shipped_skill_result(e)
    return _skill_result(entry, cleaned)


async def handle_list_skills(arguments: dict, user_id: str) -> str:
    await skill_index.refresh()
    entries = skill_index.list_all()
    return json.dumps(
        [{"name": e.name, "description": e.description, "tags": e.tags, "shipped": e.shipped} for e in entries]
    )


async def handle_get_skill(arguments: dict, user_id: str, source: str = "chat") -> str:
    name = arguments.get("name", "")
    if not name:
        return json.dumps({"error": "'name' is required"})
    if name == INVENTORY_SKILL:
        from app.container import container

        await skill_index.refresh()
        tools = await container.tool_router.get_tool_definitions(source=source)
        return json.dumps({"name": name, "content": build_inventory(tools, skill_index.list_all())}, ensure_ascii=False)
    content = await skill_index.get(name, user_id)
    if content is None:
        return json.dumps({"error": f"Skill '{name}' not found"})
    return json.dumps({"name": name, "content": content})


async def handle_update_skill(arguments: dict, user_id: str) -> str:
    name = arguments.get("name", "")
    if not name:
        return json.dumps({"error": "'name' is required"})
    if arguments.get("tags") is not None and not isinstance(arguments["tags"], list):
        return json.dumps({"error": "'tags' must be a list of strings"})
    if skill_index.is_shipped(name):
        return _shipped_skill_result(ShippedSkill(name))
    description = arguments.get("description")
    content = arguments.get("content")
    cleaned = CleanedSkill(description, content or "", False)
    if content:
        cleaned = await _clean(user_id, description=description, content=content)
    elif description:
        as_text = await _clean(user_id, description=None, content=description)
        cleaned = CleanedSkill(as_text.content, "", as_text.rewritten)
    try:
        entry = await skill_index.update(
            name,
            description=cleaned.description,
            tags=arguments.get("tags"),
            content=cleaned.content if content is not None else None,
            user_id=user_id,
        )
    except SkillLocked as e:
        return _locked_skill_result(e)
    except ShippedSkill as e:
        return _shipped_skill_result(e)
    if entry is None:
        return json.dumps({"error": f"Skill '{name}' not found"})
    return _skill_result(entry, cleaned)


async def handle_delete_skill(arguments: dict, user_id: str) -> str:
    name = arguments.get("name", "")
    if not name:
        return json.dumps({"error": "'name' is required"})
    try:
        deleted = await skill_index.delete(name, user_id=user_id)
    except ShippedSkill as e:
        return _shipped_skill_result(e)
    if not deleted:
        return json.dumps({"error": f"Skill '{name}' not found"})
    return json.dumps({"deleted": True, "name": name})


async def handle_patch_skill(arguments: dict, user_id: str) -> str:
    name = arguments.get("name", "")
    old_text = arguments.get("old_text")
    new_text = arguments.get("new_text")
    if not name or not isinstance(old_text, str) or not old_text or not isinstance(new_text, str):
        return json.dumps({"error": "'name', 'old_text' and 'new_text' are required"})
    if skill_index.is_shipped(name):
        return _shipped_skill_result(ShippedSkill(name))
    cleaned = await _clean(user_id, description=None, content=new_text) if new_text.strip() else None
    try:
        entry = await skill_index.patch(name, old_text, cleaned.content if cleaned else new_text, user_id)
    except SkillLocked as e:
        return _locked_skill_result(e)
    except ShippedSkill as e:
        return _shipped_skill_result(e)
    except PassageNotFound as e:
        return json.dumps({"error": "old_text must appear exactly once in the skill", "found": e.count})
    if entry is None:
        return json.dumps({"error": f"Skill '{name}' not found"})
    result = {"name": entry.name, "patched": True, "rewritten": bool(cleaned and cleaned.rewritten)}
    if result["rewritten"]:
        result["new_text"] = cleaned.content
    return json.dumps(result, ensure_ascii=False)
