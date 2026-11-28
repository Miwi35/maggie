"""Layering guards (MAG-885): the engine never reaches the HTTP layer, the domain knows no FastAPI."""

import ast
from pathlib import Path

import app
import app.api.approval_routes as routes

APP_DIR = Path(app.__file__).parent


def _imported(path: Path) -> set[str]:
    modules = set()
    for node in ast.walk(ast.parse(path.read_text())):
        if isinstance(node, ast.Import):
            modules.update(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom):
            base = node.module or ""
            modules.add(base)
            modules.update(f"{base}.{alias.name}" for alias in node.names)
    return modules


def _is(module: str, package: str) -> bool:
    return module == package or module.startswith(package + ".")


def test_the_engine_never_imports_the_http_layer():
    offenders = {
        path.relative_to(APP_DIR).as_posix()
        for path in (APP_DIR / "llm").rglob("*.py")
        if any(_is(m, "app.api") for m in _imported(path))
    }
    assert offenders == set()


def test_the_domain_and_message_reply_do_not_import_fastapi():
    paths = [*(APP_DIR / "domain").rglob("*.py"), APP_DIR / "llm" / "message_reply.py"]
    offenders = {p.relative_to(APP_DIR).as_posix() for p in paths if any(_is(m, "fastapi") for m in _imported(p))}
    assert offenders == set()


def test_the_approval_logic_left_the_routes():
    for name in (
        "announce_approved_action",
        "_pending_action_or_error",
        "_answer_channel",
        "_is_overdue",
        "_is_error_result",
    ):
        assert not hasattr(routes, name), name


def test_the_message_repository_is_sql_only():
    imported = _imported(APP_DIR / "db" / "message_repository.py")
    assert not any(_is(m, "app.mercure") or _is(m, "app.memory") for m in imported)


def test_the_context_repository_is_sql_only():
    imported = _imported(APP_DIR / "db" / "context_repository.py")
    assert not any(_is(m, "app.mercure") or _is(m, "app.memory") or _is(m, "app.llm") or _is(m, "app.domain") for m in imported)


def test_the_instruction_repository_is_sql_only():
    imported = _imported(APP_DIR / "db" / "instruction_repository.py")
    assert not any(_is(m, "app.mercure") or _is(m, "app.memory") or _is(m, "app.llm") or _is(m, "app.domain") for m in imported)


def test_the_pending_action_repository_is_sql_only():
    imported = _imported(APP_DIR / "db" / "pending_action_repository.py")
    assert not any(_is(m, "app.mercure") or _is(m, "app.memory") or _is(m, "app.llm") or _is(m, "app.domain") for m in imported)


def _importers_of(directory: str, layers: tuple[str, ...], allowed: dict[str, str]) -> set[str]:
    offenders = {
        rel
        for path in (APP_DIR / directory).rglob("*.py")
        if any(_is(m, layer) for m in _imported(path) for layer in layers)
        for rel in [path.relative_to(APP_DIR).as_posix()]
    }
    return offenders - set(allowed)


# Existing exceptions, each with the ticket that lifts it.
DOMAIN_TO_HTTP_OR_BACKGROUND: dict[str, str] = {}
RUNTIME_TO_DOMAIN: dict[str, str] = {}


def test_the_domain_never_imports_the_http_or_background_layers():
    assert _importers_of("domain", ("app.api", "app.background"), DOMAIN_TO_HTTP_OR_BACKGROUND) == set()


def test_the_runtime_never_imports_the_domain():
    assert _importers_of("runtime", ("app.domain",), RUNTIME_TO_DOMAIN) == set()
