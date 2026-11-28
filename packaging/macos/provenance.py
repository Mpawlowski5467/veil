"""Identify the checkout and verify the installed sources used by a Mac build."""

from __future__ import annotations

import hashlib
import re
import subprocess
from pathlib import Path


def source_manifest(root: Path, package_root: Path) -> dict[str, str]:
    """Return source provenance, refusing an installed wheel from another tree."""

    def git(*arguments: str) -> str:
        return subprocess.check_output(
            ["git", "-C", str(root), *arguments], text=True
        ).strip()

    commit = git("rev-parse", "HEAD")
    state = (
        "dirty" if git("status", "--porcelain", "--untracked-files=normal") else "clean"
    )
    tracked = git("ls-files", "-z", "--", "src/veil").split("\0")
    checkout = {
        str(Path(name).relative_to("src/veil")): (root / name).read_bytes()
        for name in tracked
        if name
    }
    installed = {
        str(path.relative_to(package_root)): path.read_bytes()
        for path in sorted(package_root.rglob("*"))
        if path.is_file() and "__pycache__" not in path.parts
    }
    if not checkout or checkout != installed:
        raise ValueError(
            "Installed Veil sources differ from this checkout; rebuild and install "
            "the candidate wheel before packaging."
        )
    digest = hashlib.sha256()
    for name, content in installed.items():
        digest.update(name.encode())
        digest.update(content)
    return {
        "source_git_commit": commit,
        "source_git_commit_count": git("rev-list", "--count", "HEAD"),
        "source_git_tree_state": state,
        "source_state": f"{state} checkout; not a published release",
        "source_sha256": digest.hexdigest(),
    }


def bundle_versions(version: str, build_number: str) -> dict[str, str]:
    """Keep the exact candidate name beside Apple's numeric release/build fields."""
    release = re.fullmatch(r"(\d+\.\d+\.\d+)(?:(?:a|b|rc)\d+)?", version)
    if release is None or not build_number.isdecimal() or int(build_number) < 1:
        raise ValueError("A release triplet and positive numeric build are required.")
    return {
        "CFBundleShortVersionString": release[1],
        "CFBundleVersion": str(int(build_number)),
        "VeilReleaseVersion": version,
    }
