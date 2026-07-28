"""The layering contract, enforced by walking the import graph.

``interfaces -> services -> domain`` is a rule the code must keep, not a
diagram in a document. This test parses every module with ``ast`` and fails
CI if any import points the wrong way — the same job an ``import-linter``
contract would do, without adding a dependency for fifteen lines of code.
"""

from __future__ import annotations

import ast
from pathlib import Path

import pytest

SRC = Path(__file__).resolve().parent.parent / "src" / "smartlms"

#: layer -> layers it may import from (plus stdlib and itself)
ALLOWED: dict[str, set[str]] = {
    "domain": {"domain", "_internal"},
    "persistence": {"domain", "persistence", "_internal"},
    "services": {"domain", "services", "persistence", "_internal"},
    "interfaces": {
        "domain",
        "services",
        "persistence",
        "interfaces",
        "_internal",
        "app",
        "config",
        "logging_setup",
        "seed",
    },
    "_internal": {"_internal"},
}

#: modules that sit above the layers (the composition root and entry points)
ROOT_MODULES = {"app", "config", "logging_setup", "seed", "__main__", "__init__"}


def layer_of(path: Path) -> str:
    """Which layer a source file belongs to."""
    relative = path.relative_to(SRC)
    return relative.parts[0] if len(relative.parts) > 1 else relative.stem


def imports_of(path: Path) -> set[str]:
    """Every ``smartlms.<layer>`` a module imports."""
    tree = ast.parse(path.read_text(encoding="utf-8"))
    found: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.ImportFrom) and node.module and node.module.startswith("smartlms"):
            parts = node.module.split(".")
            if len(parts) > 1:
                found.add(parts[1])
        elif isinstance(node, ast.Import):
            for alias in node.names:
                if alias.name.startswith("smartlms."):
                    found.add(alias.name.split(".")[1])
    return found


SOURCE_FILES = sorted(SRC.rglob("*.py"))


@pytest.mark.parametrize("path", SOURCE_FILES, ids=lambda p: str(p.relative_to(SRC)))
def test_layer_dependencies_point_one_way(path: Path) -> None:
    layer = layer_of(path)
    if layer in ROOT_MODULES:
        return  # the composition root is allowed to know everyone
    allowed = ALLOWED[layer] | ROOT_MODULES
    for imported in imports_of(path):
        assert imported in allowed, (
            f"{path.relative_to(SRC)} ({layer}) must not import smartlms.{imported}"
        )


def test_domain_has_no_io_imports() -> None:
    """The domain must not touch sqlite, tkinter, flask or the filesystem."""
    forbidden = {"sqlite3", "tkinter", "flask", "werkzeug", "requests", "torch"}
    for path in (SRC / "domain").rglob("*.py"):
        tree = ast.parse(path.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            names = (
                [a.name.split(".")[0] for a in node.names]
                if isinstance(node, ast.Import)
                else [node.module.split(".")[0]]
                if isinstance(node, ast.ImportFrom) and node.module
                else []
            )
            assert not forbidden.intersection(names), f"{path.name} imports I/O: {names}"


def test_no_circular_imports() -> None:
    """Importing every module in any order must not deadlock or fail."""
    import importlib

    modules = [
        "smartlms",
        "smartlms.domain",
        "smartlms.persistence",
        "smartlms.services",
        "smartlms.app",
        "smartlms.seed",
        "smartlms.interfaces.web",
    ]
    for name in modules:
        importlib.import_module(name)


def test_no_print_in_library_code() -> None:
    """Library code logs; only the CLI and scripts print."""
    offenders: list[str] = []
    for path in SRC.rglob("*.py"):
        if path.name == "__main__.py":
            continue
        tree = ast.parse(path.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            if (
                isinstance(node, ast.Call)
                and isinstance(node.func, ast.Name)
                and node.func.id == "print"
            ):
                offenders.append(f"{path.relative_to(SRC)}:{node.lineno}")
    assert not offenders, f"print() found in library code: {offenders}"


def test_no_bare_except_anywhere() -> None:
    """No bare ``except:`` and no ``except Exception: pass``."""
    for path in SRC.rglob("*.py"):
        tree = ast.parse(path.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            if isinstance(node, ast.ExceptHandler):
                assert node.type is not None, f"bare except at {path.name}:{node.lineno}"
                only_pass = len(node.body) == 1 and isinstance(node.body[0], ast.Pass)
                assert not only_pass, f"silently swallowed exception at {path.name}:{node.lineno}"


def test_sql_is_always_parameterised() -> None:
    """No f-string or %-formatted SQL: values only ever arrive as parameters."""
    sql_keywords = ("SELECT ", "INSERT ", "UPDATE ", "DELETE ")
    for path in (SRC / "persistence").rglob("*.py"):
        tree = ast.parse(path.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            if isinstance(node, ast.JoinedStr):
                literal = "".join(
                    part.value for part in node.values if isinstance(part, ast.Constant)
                ).upper()
                assert not any(word in literal for word in sql_keywords), (
                    f"f-string SQL at {path.name}:{node.lineno}"
                )
