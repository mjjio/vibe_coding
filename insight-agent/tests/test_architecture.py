from __future__ import annotations

import ast
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def imports_under(folder: str) -> list[tuple[Path, str]]:
    found: list[tuple[Path, str]] = []
    for path in (ROOT / "app" / folder).rglob("*.py"):
        tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                found.extend((path, alias.name) for alias in node.names)
            elif isinstance(node, ast.ImportFrom) and node.module:
                found.append((path, node.module))
    return found


def assert_no_forbidden_imports(layer: str, forbidden: tuple[str, ...]) -> None:
    violations = [(str(path.relative_to(ROOT)), module)
                  for path, module in imports_under(layer)
                  if module in forbidden or module.startswith(tuple(f"{x}." for x in forbidden))]
    assert not violations, f"{layer} layer has forbidden dependencies: {violations}"


def test_api_layer_does_not_access_infrastructure_directly():
    assert_no_forbidden_imports("api", (
        "sqlalchemy", "app.database", "app.models", "app.storage",
        "app.infrastructure", "app.tasks", "app.agent", "app.tools", "app.report",
        "app.container",
    ))


def test_application_layer_is_framework_and_infrastructure_independent():
    assert_no_forbidden_imports("application", (
        "fastapi", "sqlalchemy", "redis", "httpx", "app.infrastructure",
        "app.database", "app.models", "app.storage", "app.tasks", "app.agent",
        "app.tools", "app.report", "app.container",
    ))


def test_infrastructure_never_calls_api_layer():
    assert_no_forbidden_imports("infrastructure", ("app.api",))
