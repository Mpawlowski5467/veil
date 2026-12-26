"""Install hints must name the real package and extras that exist."""

import re
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
tomlkit = pytest.importorskip("tomlkit")
PROJECT = tomlkit.parse((ROOT / "pyproject.toml").read_text(encoding="utf-8"))[
    "project"
]


def test_hints_name_the_package_and_a_real_extra():
    hints = {
        (path.name, *hint)
        for path in (ROOT / "src/veil").rglob("*.py")
        for hint in re.findall(
            r"optional '([\w-]+)\[(\w+)\]' extra", path.read_text(encoding="utf-8")
        )
    }
    assert {name for _, name, _ in hints} == {PROJECT["name"]}
    # Every extra has a feature that can ask for it.
    assert {extra for *_, extra in hints} == set(PROJECT["optional-dependencies"])


def test_docs_do_not_suggest_a_registry_install():
    """Nobody owns the name until it is published, so the docs must not use it."""
    wrong = [
        f"{path.relative_to(ROOT)}: {command}"
        for path in (ROOT / "README.md", *(ROOT / "docs").glob("*.md"))
        for command in re.findall(
            r"pip install '?veil(?:-mask)?(?:\[[\w,]+\])?'?$",
            path.read_text(encoding="utf-8"),
            re.MULTILINE,
        )
    ]
    assert wrong == []
