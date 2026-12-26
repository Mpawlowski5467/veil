"""Build a self-contained Apple Silicon app from an installed candidate wheel."""

from __future__ import annotations

import importlib.metadata
import json
import os
import platform
import plistlib
import subprocess
import sys
import sysconfig
from pathlib import Path

from PIL import Image
from provenance import bundle_versions, source_manifest

import veil

ROOT = Path(__file__).resolve().parents[2]


def main() -> None:
    """Build and verify the bundle; never copy user configuration into artifacts."""
    if sys.platform != "darwin" or platform.machine() != "arm64":
        raise SystemExit("This build recipe currently targets Apple Silicon macOS.")
    if Path(veil.__file__).resolve().is_relative_to(ROOT):
        raise SystemExit(
            "Install the candidate wheel in the isolated build environment first."
        )
    output = ROOT / "dist" / "macos"
    generated = ROOT / "build" / "macos-resources"
    generated.mkdir(parents=True, exist_ok=True)
    with Image.open(Path(__file__).with_name("veil-app-icon.png")) as image:
        image.save(generated / "Veil.icns", format="ICNS")
    (generated / "LICENSE.txt").write_bytes((ROOT / "LICENSE").read_bytes())
    python_license = Path(sysconfig.get_path("stdlib")) / "LICENSE.txt"
    (generated / "PYTHON-LICENSE.txt").write_bytes(python_license.read_bytes())
    distributions = sorted(
        importlib.metadata.distributions(), key=lambda dist: dist.metadata["Name"]
    )
    notices = []
    for dist in distributions:
        name = dist.metadata["Name"]
        notices.append(f"\n{'=' * 72}\n{name} {dist.version}\n")
        for item in dist.files or ():
            if any(
                word in item.name.lower() for word in ("license", "copying", "notice")
            ):
                path = Path(dist.locate_file(item))
                if path.is_file():
                    notices.append(path.read_text(encoding="utf-8", errors="replace"))
    (generated / "THIRD-PARTY-NOTICES.txt").write_text("\n".join(notices))
    package_root = Path(veil.__file__).resolve().parent
    provenance = source_manifest(ROOT, package_root)
    versions = bundle_versions(veil.__version__, provenance["source_git_commit_count"])
    manifest = {
        "version": veil.__version__,
        "architecture": "arm64",
        "build_os": platform.mac_ver()[0],
        "python": platform.python_version(),
        **provenance,
        "bundle_versions": versions,
        "signing": "Developer ID requested"
        if os.environ.get("VEIL_CODESIGN_IDENTITY")
        else "ad-hoc; not notarized",
        "dependencies": {d.metadata["Name"]: d.version for d in distributions},
    }
    (generated / "build-manifest.json").write_text(
        json.dumps(manifest, indent=2) + "\n"
    )
    environment = {
        **os.environ,
        "VEIL_BUNDLE_RESOURCES": str(generated),
        "PYINSTALLER_CONFIG_DIR": str(ROOT / "build" / "pyinstaller-cache"),
        "PYINSTALLER_STRICT_BUNDLE_CODESIGN_ERROR": "1",
    }
    subprocess.run(
        [
            sys.executable,
            "-m",
            "PyInstaller",
            "--noconfirm",
            "--clean",
            "--distpath",
            str(output),
            "--workpath",
            str(ROOT / "build" / "macos"),
            str(Path(__file__).with_name("Veil.spec")),
        ],
        env=environment,
        check=True,
    )
    subprocess.run(
        [
            "/usr/bin/codesign",
            "--verify",
            "--deep",
            "--strict",
            str(output / "Veil.app"),
        ],
        check=True,
    )
    with (output / "Veil.app/Contents/Info.plist").open("rb") as source:
        info = plistlib.load(source)
    if any(info.get(key) != value for key, value in versions.items()):
        raise RuntimeError("Built app versions do not match its source manifest.")
    print(f"Built {output / 'Veil.app'}")


if __name__ == "__main__":
    main()
