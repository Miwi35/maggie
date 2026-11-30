from app.llm.capabilities import (
    INVENTORY_HINT,
    _CATEGORY_MAP,
    _extract_noun,
    _normalize_noun,
    category_of,
    generate_capability_summary,
)


class TestExtractNoun:
    def test_simple_verb_prefix(self):
        assert _extract_noun("create_event") == "event"

    def test_get_prefix(self):
        assert _extract_noun("get_recipe") == "recipe"

    def test_search_prefix(self):
        assert _extract_noun("search_memory") == "memory"

    def test_by_qualifier_stripped(self):
        assert _extract_noun("get_events") == "events"

    def test_no_verb_prefix(self):
        assert _extract_noun("search") == "search"

    def test_compound_noun(self):
        assert _extract_noun("add_recurring_grocery") == "recurring_grocery"

    def test_list_prefix(self):
        assert _extract_noun("list_proactions") == "proactions"

    def test_the_memory_tools_are_one_domain(self):
        for name in ("memory_search", "memory_open", "memory_write_fiche"):
            assert _extract_noun(name) == "memory"

    def test_store_prefix(self):
        assert _extract_noun("store_memory") == "memory"

    def test_schedule_prefix(self):
        assert _extract_noun("schedule_proaction") == "proaction"

    def test_delete_prefix(self):
        assert _extract_noun("delete_instruction") == "instruction"


class TestNormalizeNoun:
    def test_direct_match(self):
        assert _normalize_noun("event") == "event"

    def test_plural_to_singular(self):
        assert _normalize_noun("events") == "event"

    def test_compound_noun_component_match(self):
        assert _normalize_noun("recurring_grocery") == "grocery"

    def test_compound_noun_plural_component(self):
        assert _normalize_noun("upcoming_events") == "event"

    def test_unknown_noun_passthrough(self):
        assert _normalize_noun("weather") == "weather"

    def test_proactions_plural(self):
        assert _normalize_noun("proactions") == "proaction"

    def test_search_direct(self):
        assert _normalize_noun("search") == "search"


class TestGenerateCapabilitySummary:
    def test_empty_tools_returns_empty_string(self):
        assert generate_capability_summary([]) == ""
        assert generate_capability_summary(None) == ""

    def test_calendar_groups_events_and_tasks(self):
        tools = [
            {"name": "create_event"},
            {"name": "get_events"},
            {"name": "update_event"},
            {"name": "delete_event"},
            {"name": "get_tasks"},
            {"name": "create_task"},
        ]
        summary = generate_capability_summary(tools)
        assert "Calendrier (6 outils)" in summary
        assert "événements" in summary
        assert "tâches" in summary

    def test_cuisine_groups_recipes_ingredients_meals_grocery(self):
        tools = [
            {"name": "search_recipe"},
            {"name": "create_recipe"},
            {"name": "get_ingredient"},
            {"name": "add_product"},
            {"name": "create_meal"},
            {"name": "get_grocery"},
        ]
        summary = generate_capability_summary(tools)
        assert "Cuisine (6 outils)" in summary
        assert "recettes" in summary
        assert "ingrédients" in summary

    def test_memory_tools(self):
        tools = [
            {"name": "memory_search"},
            {"name": "memory_open"},
            {"name": "memory_write_fiche"},
        ]
        summary = generate_capability_summary(tools)
        assert "Mémoire (3 outils)" in summary

    def test_unknown_tools_auto_labeled(self):
        tools = [
            {"name": "get_horoscope"},
            {"name": "set_horoscope"},
        ]
        summary = generate_capability_summary(tools)
        assert "Horoscope" in summary
        assert "2 outils" in summary

    def test_unknown_compound_tools_separate_categories(self):
        tools = [
            {"name": "get_horoscope"},
            {"name": "set_horoscope_alert"},
        ]
        summary = generate_capability_summary(tools)
        assert "Horoscope" in summary
        assert "Horoscope Alert" in summary

    def test_single_tool_uses_singular_unit(self):
        tools = [{"name": "search"}]
        summary = generate_capability_summary(tools)
        assert "1 outil)" in summary

    def test_header_line_present(self):
        tools = [{"name": "memory_search"}]
        summary = generate_capability_summary(tools)
        assert summary.startswith("Capacités disponibles :")

    def test_mixed_domains(self):
        tools = [
            {"name": "create_event"},
            {"name": "memory_write_fiche"},
            {"name": "schedule_proaction"},
            {"name": "add_instruction"},
        ]
        summary = generate_capability_summary(tools)
        assert "Calendrier" in summary
        assert "Mémoire" in summary
        assert "Proactions" in summary
        assert "Directives" in summary


# The tools the API serves (api/contract/mcp-tools.json, out of reach of the agent's test container)
API_TOOL_NAMES = (
    "add_grocery_item",
    "answer_task_reminder",
    "assign_product_store",
    "cancel_proaction",
    "check_conflicts",
    "check_grocery_item",
    "check_routine",
    "choose_workout_makeup",
    "claim_due_proactions",
    "create_event",
    "create_recipe",
    "create_task",
    "delete_event",
    "delete_recipe",
    "delete_task",
    "end_errand",
    "estimate_trip",
    "generate_grocery_list",
    "get_activity_status",
    "get_daily_balance",
    "get_daily_energy",
    "get_day_context",
    "get_day_plan",
    "get_event",
    "get_events",
    "get_exercises",
    "get_fasting",
    "get_finance_projection",
    "get_finance_summary",
    "get_grocery_list",
    "get_health_day",
    "get_health_profile",
    "get_my_location",
    "get_next_prescription",
    "get_purchase_suggestions",
    "get_recipe",
    "get_seasonal_produce",
    "get_tasks",
    "get_training_status",
    "get_user_timezone",
    "get_weather",
    "import_bank_transactions",
    "list_daily_rendezvous",
    "list_past_errands",
    "list_places",
    "list_proactions",
    "list_routines",
    "list_trips",
    "manage_accounts",
    "manage_agendas",
    "manage_aisles",
    "manage_body_measurements",
    "manage_categories",
    "manage_contacts",
    "manage_cooking_timers",
    "manage_envelopes",
    "manage_finance_settings",
    "manage_food_intakes",
    "manage_ingredients",
    "manage_investments",
    "manage_loans",
    "manage_meal_groceries",
    "manage_meal_settings",
    "manage_meals",
    "manage_notifications",
    "manage_operations",
    "manage_peer_debts",
    "manage_periods",
    "manage_placements",
    "manage_products",
    "manage_project_funding",
    "manage_projects",
    "manage_recurring_groceries",
    "manage_scenarios",
    "manage_stores",
    "manage_transactions",
    "manage_utensils",
    "manage_workouts",
    "mark_grocery_item_missing",
    "move_to_fallback",
    "read_bank_statement",
    "read_web_page",
    "record_proaction_result",
    "remove_grocery_item",
    "reorder_grocery_items",
    "replace_recipe_ingredient",
    "save_bilan_step",
    "save_place",
    "save_routine",
    "schedule_proaction",
    "search",
    "search_ciqual_foods",
    "search_ingredients",
    "search_products",
    "search_recipes",
    "set_day_plan",
    "set_trip",
    "update_event",
    "update_health_day",
    "update_health_profile",
    "update_recipe",
    "update_stock",
    "update_task",
)


def test_every_api_tool_has_the_domain_of_its_module():
    automatic = [name for name in API_TOOL_NAMES if _normalize_noun(_extract_noun(name)) not in _CATEGORY_MAP]

    assert automatic == []
    domains = {"Calendrier", "Cuisine", "Proactions", "Recherche", "Finance", "Santé", "Notifications", "Général"}
    assert {category_of(name) for name in API_TOOL_NAMES} <= domains
    assert category_of("manage_loans") == "Finance"
    assert category_of("get_daily_energy") == "Santé"
    assert category_of("get_weather") == "Général"
    assert category_of("generate_grocery_list") == "Cuisine"


def test_category_of_gives_the_label_the_summary_uses():
    for name in ("create_event", "manage_envelopes", "memory_search", "get_horoscope"):
        label = category_of(name)
        assert f"- {label} (1 outil)" in generate_capability_summary([{"name": name}])


def test_the_summary_ends_with_the_inventory_line():
    summary = generate_capability_summary([{"name": "create_event"}])

    assert summary.splitlines()[-1] == INVENTORY_HINT
    assert 'get_skill("inventaire")' in INVENTORY_HINT
