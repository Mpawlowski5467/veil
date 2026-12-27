"""Published archives must hold the package and nothing else from the folder."""

import io
import runpy
import tarfile
import zipfile
from pathlib import Path

import pytest

checker = runpy.run_path(
    str(Path(__file__).resolve().parents[1] / "packaging/check_archives.py")
)
problems = checker["problems"]
TRACKED = {
    ".gitignore",
    "CHANGELOG.md",
    "LICENSE",
    "README.md",
    "pyproject.toml",
    "src/veil/__init__.py",
    "src/veil/assets/example.txt",
    "tests/test_example.py",
}
SOURCE = [
    "PKG-INFO",
    ".gitignore",
    "CHANGELOG.md",
    "LICENSE",
    "README.md",
    "pyproject.toml",
    "src/veil/__init__.py",
    "src/veil/assets/example.txt",
]
WHEEL = [
    "veil/__init__.py",
    "veil/assets/example.txt",
    "example-1.0.dist-info/METADATA",
    "example-1.0.dist-info/RECORD",
    "example-1.0.dist-info/WHEEL",
    "example-1.0.dist-info/entry_points.txt",
    "example-1.0.dist-info/licenses/LICENSE",
]


def source_archive(folder, names):
    path = folder / "example-1.0.tar.gz"
    with tarfile.open(path, "w:gz") as archive:
        for name in names:
            item = tarfile.TarInfo(f"example-1.0/{name}")
            item.size = 9
            archive.addfile(item, io.BytesIO(b"fictional"))
    return path


def wheel_archive(folder, names):
    path = folder / "example-1.0-py3-none-any.whl"
    with zipfile.ZipFile(path, "w") as archive:
        for name in names:
            archive.writestr(name, "fictional")
    return path


@pytest.mark.parametrize(
    ("build", "names"), [(source_archive, SOURCE), (wheel_archive, WHEEL)]
)
def test_expected_archives_pass(tmp_path, build, names):
    assert problems(build(tmp_path, names), TRACKED) == []


@pytest.mark.parametrize(
    "private",
    [".claude/notes.md", ".smok/session.json", "notes.txt", "tests/test_example.py"],
)
def test_other_files_in_a_source_archive_fail(tmp_path, private):
    archive = source_archive(tmp_path, [*SOURCE, private])
    assert problems(archive, TRACKED) == [f"unexpected file: {private}"]


def test_untracked_files_inside_the_package_fail(tmp_path):
    source = source_archive(tmp_path, [*SOURCE, "src/veil/scratch.py"])
    wheel = wheel_archive(tmp_path, [*WHEEL, "veil/scratch.py", "extra.pth"])
    assert problems(source, TRACKED) == ["unexpected file: src/veil/scratch.py"]
    assert problems(wheel, TRACKED) == [
        "unexpected file: extra.pth",
        "unexpected file: src/veil/scratch.py",
    ]


def test_missing_package_files_fail(tmp_path):
    source = source_archive(tmp_path, [n for n in SOURCE if n != "LICENSE"])
    wheel = wheel_archive(tmp_path, WHEEL[1:])
    assert problems(source, TRACKED) == ["missing file: LICENSE"]
    assert problems(wheel, TRACKED) == ["missing file: src/veil/__init__.py"]
