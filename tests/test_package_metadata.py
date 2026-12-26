"""Install hints must name the real package and extras that exist."""

import re
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
tomlkit = pytest.importorskip("tomlkit")
SETTINGS = tomlkit.parse((ROOT / "pyproject.toml").read_text(encoding="utf-8"))
PROJECT = SETTINGS["project"]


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


def test_package_page_links_reach_the_released_files():
    """The build applies the same substitutions to the page shown on PyPI."""
    page = (ROOT / "README.md").read_text(encoding="utf-8")
    hooks = SETTINGS["tool"]["hatch"]["metadata"]["hooks"]
    for rule in hooks["fancy-pypi-readme"]["substitutions"]:
        replacement = rule["replacement"].replace("$HFPR_VERSION", "9.9")
        page = re.sub(rule["pattern"], replacement, page)
    images = re.findall(r'(?:!\[[^\]]*\]\(|src=")([^)"]+)', page)
    links = re.findall(r'(?<!!)\[[^\]]*\]\(([^)"]+)|href="([^"]+)', page)
    targets = images + [first or second for first, second in links]
    assert images
    assert all(target.startswith(("https://", "#")) for target in targets)
    files = [
        target.split("/v9.9/")[1].split("#")[0]
        for target in targets
        if "/v9.9/" in target
    ]
    assert len(files) > 40
    assert [name for name in files if not (ROOT / name).exists()] == []
    assert not any("github.com" in image and "/blob/" in image for image in images)


def test_installed_images_stay_small():
    """Large masters belong in docs and packaging, not in every install."""
    sizes = {
        path.name: path.stat().st_size for path in (ROOT / "src/veil/assets").iterdir()
    }
    assert set(sizes) == {"veil-app-icon.png", "veil-mark.png"}
    assert sum(sizes.values()) < 250_000
