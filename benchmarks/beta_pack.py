"""Build the release beta pack from a fixed list of fictional exercise files."""

from __future__ import annotations

import argparse
import zipfile
from pathlib import Path

from veil import __version__

ROOT = Path(__file__).resolve().parents[1]
FILES = (
    ("beta/README.md", "README.md"),
    ("beta/extra-tests.md", "extra-tests.md"),
    ("beta/check.py", "check.py"),
    ("beta/feedback.md", "feedback.md"),
    ("beta/workspace/contact.txt", "workspace/contact.txt"),
    ("beta/workspace/example.py", "workspace/example.py"),
    ("beta/workspace/example.env", "workspace/example.env"),
    ("docs/openai-integration.md", "docs/openai-integration.md"),
    ("docs/upgrading.md", "docs/upgrading.md"),
    ("LICENSE", "LICENSE"),
)
_SOURCE_DOCS = "https://github.com/Mpawlowski5467/veil/blob/main/"


def _content(source: str) -> str:
    """Keep checkout links local and adapt only known guide links in the pack."""
    content = (ROOT / source).read_text(encoding="utf-8")
    if source == "beta/extra-tests.md":
        for guide in ("openai-integration.md", "upgrading.md"):
            content = content.replace(f"(../docs/{guide})", f"(docs/{guide})")
    elif source == "docs/openai-integration.md":
        # These supplementary references are not included in the fictional pack.
        for guide in (
            "chat-workflow.md",
            "providers.md",
            "background-gateway.md",
            "verification.md",
            "install.md",
        ):
            content = content.replace(f"({guide})", f"({_SOURCE_DOCS}docs/{guide})")
        for anchor in (
            "register-names-and-other-private-values",
            "understand-the-boundaries",
        ):
            content = content.replace(
                f"(../README.md#{anchor})", f"({_SOURCE_DOCS}README.md#{anchor})"
            )
    elif source == "docs/upgrading.md":
        content = content.replace("(install.md#", f"({_SOURCE_DOCS}docs/install.md#")
    return content


def build(output: Path) -> Path:
    """Write only allowlisted files, excluding local reports and beta data."""
    output.mkdir(parents=True, exist_ok=True)
    name = f"veil-{__version__}-beta"
    destination = output / f"{name}.zip"
    with zipfile.ZipFile(destination, "w", compression=zipfile.ZIP_DEFLATED) as pack:
        for source, member in FILES:
            info = zipfile.ZipInfo(f"{name}/{member}", date_time=(1980, 1, 1, 0, 0, 0))
            info.create_system = 3
            info.external_attr = 0o100644 << 16
            info.compress_type = zipfile.ZIP_DEFLATED
            # Normalize checkout line endings for reproducible cross-platform packs.
            content = _content(source)
            pack.writestr(info, content.encode("utf-8"))
    return destination


def main() -> None:
    """Build a versioned archive for manual release publishing."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", type=Path, default=Path("dist"))
    args = parser.parse_args()
    print(build(args.output_dir))


if __name__ == "__main__":
    main()
