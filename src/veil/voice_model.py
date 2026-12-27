"""Explicit setup of a pinned, data-only local speech model."""

from __future__ import annotations

import contextlib
import hashlib
import importlib.util
import tempfile
import threading
import time
import urllib.request
from collections.abc import Callable
from pathlib import Path

from .gateway.config import SettingsError, prepare_data_dir
from .runtime import CancelledError

MODEL_REVISION = "0d3d19a32d3338f10357c0889762bd8d64bbdeba"
MODEL_REPOSITORY = "Systran/faster-whisper-tiny.en"
_STALL_SECONDS = 60
_STALL_BYTES = 512 * 1024
_FILES = {
    "config.json": (
        2317,
        "14b1b421a90349bc551b881461426b561a874049cb9e4c4864f2ca384f6a7cc5",
    ),
    "model.bin": (
        75_537_502,
        "1a5afae06a4db91c975c9a9d78be5cc110ee4ea022ad57d55492e4550e936b2a",
    ),
    "tokenizer.json": (
        2_128_466,
        "929c5252409436dce1b38a75d1abbcb5e132d170d8e324e4e04ed915fa2d22df",
    ),
    "vocabulary.txt": (
        422_309,
        "ff77588746d3a2595d32ab5b69ffd7b95ce2441ac57533cb66fc3eb575a115cf",
    ),
}


def require_voice() -> None:
    """Keep the base package independent of audio and model runtimes."""
    if any(importlib.util.find_spec(name) is None for name in ("faster_whisper", "av")):
        raise SettingsError(
            "Local voice support needs the optional 'veil[voice]' extra."
        )


def model_path(data_dir: Path) -> Path:
    """Use one predictable model folder without changing gateway settings."""
    return data_dir / "voice-model"


def model_ready(data_dir: Path) -> bool:
    """Check installed file structure without loading or hashing large weights."""
    folder = model_path(data_dir)
    try:
        return (
            folder.is_dir()
            and not folder.is_symlink()
            and all(
                (folder / name).is_file()
                and not (folder / name).is_symlink()
                and (folder / name).stat().st_size == size
                for name, (size, _digest) in _FILES.items()
            )
        )
    except OSError:
        return False


def validate_model(data_dir: Path) -> Path:
    """Verify pinned model contents before passing them to the native engine."""
    if not model_ready(data_dir):
        raise SettingsError(
            "Set up the local voice model in Settings or run veil voice setup."
        )
    folder = model_path(data_dir)
    try:
        for name, (_size, expected) in _FILES.items():
            digest = hashlib.sha256()
            with (folder / name).open("rb") as stream:
                for block in iter(lambda: stream.read(1024 * 1024), b""):
                    digest.update(block)
            if digest.hexdigest() != expected:
                raise SettingsError(
                    "The local voice model is damaged. Repair it in Settings or run "
                    "veil voice setup."
                )
    except OSError:
        raise SettingsError("Could not read the local voice model.") from None
    return folder


def _replaceable(folder: Path) -> bool:
    """Replace only a folder holding nothing but this model's own files."""
    if folder.is_symlink() or not folder.is_dir():
        return False
    return all(
        entry.name in {*_FILES, ".DS_Store"}
        and entry.is_file()
        and not entry.is_symlink()
        for entry in folder.iterdir()
    )


def _download(
    staging: Path,
    cancelled: threading.Event | None,
    progress: Callable[[int, int], None] | None,
) -> None:
    total = sum(size for size, _digest in _FILES.values())
    received = window = 0
    checked = time.monotonic()
    for name, (size, expected) in _FILES.items():
        url = (
            f"https://huggingface.co/{MODEL_REPOSITORY}/resolve/{MODEL_REVISION}/{name}"
        )
        digest = hashlib.sha256()
        count = 0
        path = staging / name
        path.touch(mode=0o600, exist_ok=False)
        with (
            urllib.request.urlopen(url, timeout=30) as response,
            path.open("wb") as output,
        ):
            while block := response.read1(64 * 1024):
                if cancelled is not None and cancelled.is_set():
                    raise CancelledError("Cancelled.")
                count += len(block)
                received += len(block)
                if count > size:
                    raise ValueError
                # A slow connection may finish; one that has stalled may not.
                window += len(block)
                if time.monotonic() - checked >= _STALL_SECONDS:
                    if window < _STALL_BYTES:
                        raise SettingsError(
                            "The voice model download stalled. Check your "
                            "connection, then retry. No audio was sent."
                        )
                    checked, window = time.monotonic(), 0
                digest.update(block)
                output.write(block)
                if progress is not None:
                    progress(received, total)
        if count != size or digest.hexdigest() != expected:
            raise ValueError


def setup_model(
    data_dir: Path,
    cancelled: threading.Event | None = None,
    progress: Callable[[int, int], None] | None = None,
) -> str:
    """Download only pinned public model assets, never audio or private text.

    A damaged or incomplete model stays in place until its replacement has been
    downloaded and verified.
    """
    require_voice()
    if model_ready(data_dir):
        with contextlib.suppress(SettingsError):
            validate_model(data_dir)
            return "Local voice model is ready (tiny.en)."
    prepare_data_dir(data_dir)
    target = model_path(data_dir)
    try:
        exists = target.exists() or target.is_symlink()
        if exists and not _replaceable(target):
            raise SettingsError(
                f"{target} holds files that Veil did not add. "
                "Move that folder elsewhere, then retry."
            )
        with tempfile.TemporaryDirectory(prefix=".voice-setup-", dir=data_dir) as temp:
            staging = Path(temp) / "voice-model"
            staging.mkdir(mode=0o700)
            _download(staging, cancelled, progress)
            previous = Path(temp) / "previous"
            if exists:
                target.rename(previous)
            try:
                staging.rename(target)
            except OSError:
                if exists:
                    previous.rename(target)
                raise
    except KeyboardInterrupt:
        raise SettingsError("Voice model setup cancelled. No audio was sent.") from None
    except SettingsError:
        raise
    except Exception:
        raise SettingsError(
            "Could not install the voice model. Check your connection and disk space, "
            "then retry. No audio was sent."
        ) from None
    return "Local voice model is ready (tiny.en). Transcription works offline."
