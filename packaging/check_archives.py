"""Fail unless the built archives hold exactly the files that Git tracks."""

from __future__ import annotations

import argparse
import re
import subprocess
import tarfile
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PACKAGE = "src/veil/"
SOURCE_FILES = {".gitignore", "CHANGELOG.md", "LICENSE", "README.md", "pyproject.toml"}
METADATA = {"METADATA", "RECORD", "WHEEL", "entry_points.txt", "licenses/LICENSE"}


def tracked_files(root: Path) -> set[str]:
    """List the files that Git tracks in a checkout."""
    result = subprocess.run(
        ["git", "-C", str(root), "ls-files", "-z"], check=True, capture_output=True
    )
    return set(result.stdout.decode("utf-8").split("\0")) - {""}


def source_members(archive: Path) -> set[str]:
    """List a source archive's files as checkout paths."""
    with tarfile.open(archive) as source:
        names = {item.name for item in source.getmembers() if not item.isdir()}
    prefix = archive.name.removesuffix(".tar.gz") + "/"
    return {name.removeprefix(prefix) for name in names} - {"PKG-INFO"}


def wheel_members(archive: Path) -> set[str]:
    """List a wheel's files as checkout paths, without its generated metadata."""
    with zipfile.ZipFile(archive) as wheel:
        names = {name for name in wheel.namelist() if not name.endswith("/")}
    generated = "-".join(archive.name.split("-")[:2]) + ".dist-info/"
    names -= {generated + name for name in METADATA}
    return {re.sub(r"\Aveil/", PACKAGE, name) for name in names}


def problems(archive: Path, tracked: set[str]) -> list[str]:
    """Describe each unexpected or missing file in one archive."""
    package = {name for name in tracked if name.startswith(PACKAGE)}
    if archive.suffix == ".whl":
        found, expected = wheel_members(archive), package
    else:
        found, expected = source_members(archive), package | (SOURCE_FILES & tracked)
    return [f"unexpected file: {name}" for name in sorted(found - expected)] + [
        f"missing file: {name}" for name in sorted(expected - found)
    ]


def main() -> None:
    """Check one wheel and one source archive from the same build."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path, nargs="?", default=ROOT / "dist")
    folder = parser.parse_args().folder
    wheels, sources = sorted(folder.glob("*.whl")), sorted(folder.glob("*.tar.gz"))
    if len(wheels) != 1 or len(sources) != 1:
        raise SystemExit(f"Expected one wheel and one source archive in {folder}.")
    tracked = tracked_files(ROOT)
    failed = False
    for archive in (*wheels, *sources):
        found = problems(archive, tracked)
        failed = failed or bool(found)
        print(f"{archive.name}: {'FAILED' if found else 'ok'}")
        for problem in found[:20]:
            print(f"  {problem}")
        if len(found) > 20:
            print(f"  and {len(found) - 20} more")
    if failed:
        raise SystemExit("Do not publish these archives.")


if __name__ == "__main__":
    main()
