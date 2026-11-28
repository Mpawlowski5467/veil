"""The fictional beta guides must work in both a checkout and the release ZIP."""

import importlib.util
import posixpath
import re
import zipfile
from pathlib import Path
from urllib.parse import urlsplit

SPEC = importlib.util.spec_from_file_location(
    "veil_beta_pack",
    Path(__file__).resolve().parents[1] / "benchmarks" / "beta_pack.py",
)
beta_pack = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(beta_pack)


def local_links(text):
    for target in re.findall(r"\]\(([^)]+)\)", text):
        parts = urlsplit(target)
        if not parts.scheme and parts.path:
            yield parts.path


def test_checkout_and_packed_guides_resolve_local_links(tmp_path):
    for source, _member in beta_pack.FILES:
        if not source.endswith(".md"):
            continue
        path = beta_pack.ROOT / source
        for target in local_links(path.read_text(encoding="utf-8")):
            assert (path.parent / target).is_file(), (source, target)

    archive = beta_pack.build(tmp_path)
    original = archive.read_bytes()
    with zipfile.ZipFile(archive) as pack:
        members = set(pack.namelist())
        for member in members:
            if not member.endswith(".md"):
                continue
            for target in local_links(pack.read(member).decode("utf-8")):
                resolved = posixpath.normpath(
                    posixpath.join(posixpath.dirname(member), target)
                )
                assert resolved in members, (member, target)
    assert beta_pack.build(tmp_path).read_bytes() == original
