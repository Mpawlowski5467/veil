"""Mac build provenance must identify the sources actually installed in the bundle."""

import re
import runpy
import shutil
import subprocess
from pathlib import Path

import pytest

provenance = runpy.run_path(
    str(Path(__file__).resolve().parents[1] / "packaging/macos/provenance.py")
)
source_manifest = provenance["source_manifest"]
bundle_versions = provenance["bundle_versions"]


@pytest.fixture
def checkout(tmp_path):
    if shutil.which("git") is None:
        pytest.skip("git is required for checkout provenance")
    root = tmp_path / "checkout"
    package = root / "src/veil"
    package.mkdir(parents=True)
    (package / "__init__.py").write_text('__version__ = "1.0.0rc1"\n')
    (package / "assets").mkdir()
    (package / "assets/example.txt").write_text("fictional bundled content\n")
    subprocess.run(["git", "init", "-q", str(root)], check=True)
    subprocess.run(["git", "-C", str(root), "add", "src"], check=True)
    subprocess.run(
        [
            "git",
            "-C",
            str(root),
            "-c",
            "user.name=Veil test",
            "-c",
            "user.email=fictional@example.invalid",
            "-c",
            "commit.gpgsign=false",
            "-c",
            "core.hooksPath=/dev/null",
            "commit",
            "-qm",
            "Fictional package fixture",
        ],
        check=True,
    )
    installed = tmp_path / "installed/veil"
    shutil.copytree(package, installed)
    return root, package, installed


def test_manifest_identifies_matching_committed_package(checkout):
    root, _, installed = checkout
    manifest = source_manifest(root, installed)
    commit = subprocess.check_output(
        ["git", "-C", str(root), "rev-parse", "HEAD"], text=True
    ).strip()
    assert manifest["source_git_commit"] == commit
    assert manifest["source_git_commit_count"] == "1"
    assert manifest["source_git_tree_state"] == "clean"
    assert len(manifest["source_sha256"]) == 64
    (installed / "__pycache__").mkdir()
    (installed / "__pycache__/ignored.pyc").write_bytes(b"compiled cache")
    assert source_manifest(root, installed) == manifest


def test_manifest_reports_dirty_checkout_without_misattributing_package(checkout):
    root, _, installed = checkout
    before = source_manifest(root, installed)
    (root / "release-notes.txt").write_text("uncommitted release notes\n")
    after = source_manifest(root, installed)
    assert after["source_git_tree_state"] == "dirty"
    assert after["source_git_commit"] == before["source_git_commit"]
    assert after["source_sha256"] == before["source_sha256"]


@pytest.mark.parametrize("changed", ["checkout", "installed", "extra_installed_file"])
def test_manifest_refuses_a_stale_or_incomplete_installed_wheel(checkout, changed):
    root, package, installed = checkout
    if changed == "extra_installed_file":
        (installed / "obsolete.py").write_text("# an obsolete module\n")
    else:
        target = package if changed == "checkout" else installed
        (target / "__init__.py").write_text('__version__ = "other"\n')
    with pytest.raises(ValueError, match="rebuild and install"):
        source_manifest(root, installed)


@pytest.mark.parametrize("version", ["1.0.0rc1", "1.0.0b2", "1.0.0a3", "1.0.0"])
def test_bundle_versions_preserve_exact_candidate_with_numeric_apple_fields(version):
    assert bundle_versions(version, "42") == {
        "CFBundleShortVersionString": "1.0.0",
        "CFBundleVersion": "42",
        "VeilReleaseVersion": version,
    }


@pytest.mark.parametrize(("version", "build"), [("1.0", "1"), ("1.0.0rc1", "0")])
def test_bundle_versions_reject_ambiguous_release_or_build_numbers(version, build):
    with pytest.raises(ValueError, match="release triplet"):
        bundle_versions(version, build)


def test_bundle_lists_every_module_that_is_loaded_by_name():
    """The packager cannot see these imports, so a missing one fails at runtime."""
    root = Path(__file__).resolve().parents[1]
    spec = (root / "packaging/macos/Veil.spec").read_text(encoding="utf-8")
    loaded = {
        name
        for path in (root / "src/veil").rglob("*.py")
        for name in re.findall(
            r'import_module\(\s*"([\w.]+)"', path.read_text(encoding="utf-8")
        )
    }
    assert "PyObjCTools.AppHelper" in loaded
    assert {name for name in loaded if f'"{name}"' not in spec} == set()
