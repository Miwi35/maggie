"""Auto-generate a capability summary from loaded tool definitions."""

import re

_VERB_PREFIXES = re.compile(
    r"^(create|get|search|list|update|delete|add|remove|store|schedule|set|cancel|complete|check|end|move|manage|assign|generate)_"
)

# Maps a domain noun to (category_label, description)
_CATEGORY_MAP: dict[str, tuple[str, str]] = {
    "event": ("Calendrier", "consulter, créer, modifier et supprimer des événements"),
    "task": ("Calendrier", "gérer les tâches"),
    "recipe": ("Cuisine", "chercher, créer et modifier des recettes"),
    "ingredient": ("Cuisine", "gérer les ingrédients"),
    "product": ("Cuisine", "gérer les produits"),
    "meal": ("Cuisine", "planifier les repas"),
    "grocery": ("Cuisine", "gérer la liste de courses"),
    "errand": ("Cuisine", "gérer la liste de courses"),
    "fallback": ("Cuisine", "gérer la liste de courses"),
    "store": ("Cuisine", "gérer les magasins"),
    "stores": ("Cuisine", "gérer les magasins"),
    "memory": ("Mémoire", "retenir et retrouver des informations sur l'utilisateur"),
    "instruction": ("Directives", "enregistrer des règles de planification et des préférences de ton"),
    "skill": ("Compétences", "apprendre de nouvelles procédures"),
    "proaction": ("Proactions", "programmer des rappels et tâches autonomes"),
    "delegate": ("Délégation", "confier une tâche de recherche à un sous-agent"),
    "search": ("Recherche", "recherche plein texte dans les données de Maggie (pas Internet)"),
    "web_search": (
        "Web",
        "chercher sur Internet les faits publics (dates officielles, horaires, adresses) et citer ses sources",
    ),
    "conflicts": ("Calendrier", "gérer l'agenda, les routines, les lieux et les trajets"),
    "routine": ("Calendrier", "gérer l'agenda, les routines, les lieux et les trajets"),
    "routines": ("Calendrier", "gérer l'agenda, les routines, les lieux et les trajets"),
    "save_routine": ("Calendrier", "gérer l'agenda, les routines, les lieux et les trajets"),
    "estimate_trip": ("Calendrier", "gérer l'agenda, les routines, les lieux et les trajets"),
    "day_context": ("Calendrier", "gérer l'agenda, les routines, les lieux et les trajets"),
    "day_plan": ("Calendrier", "gérer l'agenda, les routines, les lieux et les trajets"),
    "places": ("Calendrier", "gérer l'agenda, les routines, les lieux et les trajets"),
    "save_place": ("Calendrier", "gérer l'agenda, les routines, les lieux et les trajets"),
    "trips": ("Calendrier", "gérer l'agenda, les routines, les lieux et les trajets"),
    "trip": ("Calendrier", "gérer l'agenda, les routines, les lieux et les trajets"),
    "agendas": ("Calendrier", "gérer l'agenda, les routines, les lieux et les trajets"),
    "periods": ("Calendrier", "gérer l'agenda, les routines, les lieux et les trajets"),
    "purchase_suggestions": ("Cuisine", "gérer les courses, le stock et la cuisine"),
    "seasonal_produce": ("Cuisine", "gérer les courses, le stock et la cuisine"),
    "aisles": ("Cuisine", "gérer les courses, le stock et la cuisine"),
    "recurring_groceries": ("Cuisine", "gérer les courses, le stock et la cuisine"),
    "stock": ("Cuisine", "gérer les courses, le stock et la cuisine"),
    "cooking_timers": ("Cuisine", "gérer les courses, le stock et la cuisine"),
    "utensils": ("Cuisine", "gérer les courses, le stock et la cuisine"),
    "ciqual_foods": ("Cuisine", "gérer les courses, le stock et la cuisine"),
    "meal_groceries": ("Cuisine", "gérer les courses, le stock et la cuisine"),
    "finance_projection": ("Finance", "gérer les comptes, les opérations et les projets financiers"),
    "finance_summary": ("Finance", "gérer les comptes, les opérations et les projets financiers"),
    "import_bank_transactions": ("Finance", "gérer les comptes, les opérations et les projets financiers"),
    "accounts": ("Finance", "gérer les comptes, les opérations et les projets financiers"),
    "categories": ("Finance", "gérer les comptes, les opérations et les projets financiers"),
    "contacts": ("Finance", "gérer les comptes, les opérations et les projets financiers"),
    "envelopes": ("Finance", "gérer les comptes, les opérations et les projets financiers"),
    "finance_settings": ("Finance", "gérer les comptes, les opérations et les projets financiers"),
    "investments": ("Finance", "gérer les comptes, les opérations et les projets financiers"),
    "loans": ("Finance", "gérer les comptes, les opérations et les projets financiers"),
    "operations": ("Finance", "gérer les comptes, les opérations et les projets financiers"),
    "peer_debts": ("Finance", "gérer les comptes, les opérations et les projets financiers"),
    "placements": ("Finance", "gérer les comptes, les opérations et les projets financiers"),
    "project_funding": ("Finance", "gérer les comptes, les opérations et les projets financiers"),
    "projects": ("Finance", "gérer les comptes, les opérations et les projets financiers"),
    "scenarios": ("Finance", "gérer les comptes, les opérations et les projets financiers"),
    "transactions": ("Finance", "gérer les comptes, les opérations et les projets financiers"),
    "read_bank_statement": ("Finance", "gérer les comptes, les opérations et les projets financiers"),
    "choose_workout_makeup": ("Santé", "suivre la santé, l'alimentation et le sport"),
    "daily_balance": ("Santé", "suivre la santé, l'alimentation et le sport"),
    "daily_energy": ("Santé", "suivre la santé, l'alimentation et le sport"),
    "exercises": ("Santé", "suivre la santé, l'alimentation et le sport"),
    "fasting": ("Santé", "suivre la santé, l'alimentation et le sport"),
    "health_day": ("Santé", "suivre la santé, l'alimentation et le sport"),
    "health_profile": ("Santé", "suivre la santé, l'alimentation et le sport"),
    "next_prescription": ("Santé", "suivre la santé, l'alimentation et le sport"),
    "training_status": ("Santé", "suivre la santé, l'alimentation et le sport"),
    "body_measurements": ("Santé", "suivre la santé, l'alimentation et le sport"),
    "food_intakes": ("Santé", "suivre la santé, l'alimentation et le sport"),
    "workouts": ("Santé", "suivre la santé, l'alimentation et le sport"),
    "activity_status": ("Général", "connaître le contexte (météo, lieu, fuseau) et lire le web"),
    "my_location": ("Général", "connaître le contexte (météo, lieu, fuseau) et lire le web"),
    "user_timezone": ("Général", "connaître le contexte (météo, lieu, fuseau) et lire le web"),
    "weather": ("Général", "connaître le contexte (météo, lieu, fuseau) et lire le web"),
    "daily_rendezvous": ("Général", "connaître le contexte (météo, lieu, fuseau) et lire le web"),
    "read_web_page": ("Général", "connaître le contexte (météo, lieu, fuseau) et lire le web"),
    "save_bilan_step": ("Général", "connaître le contexte (météo, lieu, fuseau) et lire le web"),
    "notifications": ("Notifications", "gérer les notifications"),
}


INVENTORY_HINT = (
    'Pour toute question sur ce que tu sais faire ou sur l\'application : get_skill("inventaire") avant de répondre.'
)


def _extract_noun(tool_name: str) -> str:
    """Strip verb prefix to get the domain noun.

    Examples:
        create_event -> event
        get_events -> event
        search -> search
        add_recurring_grocery -> recurring_grocery
    """
    if tool_name.startswith("memory_"):
        return "memory"
    noun = _VERB_PREFIXES.sub("", tool_name)
    # Strip trailing _by_* qualifiers (e.g. events_by_date -> events)
    noun = re.sub(r"_by_\w+$", "", noun)
    return noun


def _normalize_noun(noun: str) -> str:
    """Normalize a noun to match a known category.

    Handles plurals (events -> event) and compound nouns
    (recurring_grocery -> grocery) by checking components against known keys.
    """
    # Direct match
    if noun in _CATEGORY_MAP:
        return noun

    # Try stripping trailing 's' for plurals
    if noun.endswith("s") and noun[:-1] in _CATEGORY_MAP:
        return noun[:-1]

    # For compound nouns, check each component against known categories
    parts = noun.split("_")
    for part in reversed(parts):
        if part in _CATEGORY_MAP:
            return part
        if part.endswith("s") and part[:-1] in _CATEGORY_MAP:
            return part[:-1]

    # Return as-is for unknown domains
    return noun


def _category(noun: str) -> tuple[str, str]:
    if noun in _CATEGORY_MAP:
        return _CATEGORY_MAP[noun]
    return noun.replace("_", " ").title(), f"gérer {noun.replace('_', ' ')}"


def category_of(tool_name: str) -> str:
    """The domain label of a tool, as the capability summary groups it."""
    return _category(_normalize_noun(_extract_noun(tool_name)))[0]


def generate_capability_summary(tools: list[dict] | None) -> str:
    """Group tools by domain category and return a concise French summary.

    Unknown tools (from future modules) auto-label from the noun — zero-edit scaling.
    """
    if not tools:
        return ""

    # Group tools by category
    categories: dict[str, dict] = {}  # label -> {descriptions: set, count: int}

    for tool in tools:
        name = tool.get("name", "")
        noun = _normalize_noun(_extract_noun(name))

        label, desc = _category(noun)

        if label not in categories:
            categories[label] = {"descriptions": set(), "count": 0}
        categories[label]["descriptions"].add(desc)
        categories[label]["count"] += 1

    # Build summary lines
    lines = ["Capacités disponibles :"]
    for label, info in categories.items():
        n = info["count"]
        unit = "outil" if n == 1 else "outils"
        descs = ", ".join(sorted(info["descriptions"]))
        lines.append(f"- {label} ({n} {unit}) : {descs}")

    lines.append(INVENTORY_HINT)

    return "\n".join(lines)
