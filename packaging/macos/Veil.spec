# PyInstaller spec: both executables share one read-only app runtime.
import json
import os
from pathlib import Path

from PyInstaller.utils.hooks import collect_data_files, collect_submodules, copy_metadata
from veil import __version__

root = Path(SPECPATH)
generated = Path(os.environ["VEIL_BUNDLE_RESOURCES"])
manifest = json.loads((generated / "build-manifest.json").read_text())
if manifest["version"] != __version__:
    raise ValueError("The build manifest does not match the installed candidate.")
versions = manifest["bundle_versions"]
datas = collect_data_files("veil")
datas += collect_data_files("faster_whisper")
for package in ("veil-mask", "spacy", "faster-whisper", "pypdfium2", "sounddevice"):
    datas += copy_metadata(package, recursive=True)
datas += [(str(generated / name), ".") for name in (
    "Veil.icns", "LICENSE.txt", "PYTHON-LICENSE.txt", "THIRD-PARTY-NOTICES.txt",
    "build-manifest.json",
)]

a = Analysis(
    [str(root / "entrypoint.py")],
    pathex=[],
    binaries=[],
    datas=datas,
    hiddenimports=collect_submodules("veil") + collect_submodules("av") + [
        "tkinter", "tkinter.ttk", "tkinter.filedialog", "PIL.Image", "PIL.ImageTk",
        "pystray._darwin", "spacy", "pypdf", "pypdfium2", "Vision", "Quartz",
        "Foundation", "AppKit", "faster_whisper", "sounddevice", "_sounddevice_data",
        "PyObjCTools.AppHelper", "PIL.ImageOps", "numpy", "objc", "pystray",
    ],
    hookspath=[],
    runtime_hooks=[],
    excludes=["pytest", "IPython", "matplotlib", "torch", "tensorflow", "scipy", "pandas"],
    noarchive=False,
)
pyz = PYZ(a.pure)
identity = os.environ.get("VEIL_CODESIGN_IDENTITY") or None
# A Developer ID build turns on the hardened runtime, which blocks the microphone
# unless the app is signed with this entitlement.
entitlements = str(root / "entitlements.plist")
gui = EXE(
    pyz, a.scripts, [], exclude_binaries=True, name="Veil", console=False,
    target_arch="arm64", codesign_identity=identity, argv_emulation=False,
    entitlements_file=entitlements,
)
helper = EXE(
    pyz, a.scripts, [], exclude_binaries=True, name="veil-runtime", console=True,
    target_arch="arm64", codesign_identity=identity, entitlements_file=entitlements,
)
app = BUNDLE(
    gui, helper, a.binaries, a.datas, name="Veil.app",
    icon=str(generated / "Veil.icns"), bundle_identifier="org.veil.desktop",
    version=versions["CFBundleShortVersionString"],
    info_plist={
        "CFBundleDisplayName": "Veil",
        "CFBundleName": "Veil",
        **versions,
        "NSHighResolutionCapable": True,
        "LSBackgroundOnly": False,
        "LSMinimumSystemVersion": "14.0",
        "NSMicrophoneUsageDescription": "Record audio only when you choose Record voice. Audio is transcribed locally on your Mac.",
        "NSHumanReadableCopyright": "Veil contributors. MIT License.",
    },
)
