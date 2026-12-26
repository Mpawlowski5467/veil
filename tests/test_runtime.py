"""A bundled runtime stays pinned and dispatches only known entry points."""

import json
import os
import subprocess
import sys
from types import SimpleNamespace

import pytest

from veil import cli, ocr, pdf_text, runtime, startup, voice
from veil.gateway.config import SettingsError


def test_python_worker_is_isolated_from_cwd_and_pythonpath(tmp_path):
    (tmp_path / "veil.py").write_text("raise RuntimeError('untrusted module')")
    result = subprocess.run(
        runtime.command("cli", "--help"),
        cwd=tmp_path,
        env={**os.environ, "PYTHONPATH": str(tmp_path)},
        capture_output=True,
        text=True,
        check=False,
        timeout=10,
    )
    assert result.returncode == 0, result.stderr
    assert "Mask personal data" in result.stdout


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("Zoë 👋🏽 at 東京\r\n\x00", "Zoë 👋🏽 at 東京\r\n\x00"),
        ("joined \ud83d\ude00 pair", "joined 😀 pair"),
        ("half \ud83d emoji \ude00", "half \ufffd emoji \ufffd"),
    ],
)
def test_valid_text_replaces_only_half_characters(text, expected):
    assert runtime.valid_text(text) == expected
    assert runtime.valid_text(text).encode()


@pytest.mark.parametrize("name", ["pdf", "ocr", "voice"])
def test_imported_text_can_always_be_shown_and_written(tmp_path, monkeypatch, name):
    payload = {"text": "a\ud83db", "pages": 1, "empty_pages": 0, "seconds": 1}
    monkeypatch.setattr(
        subprocess,
        "run",
        lambda *a, **k: subprocess.CompletedProcess(a, 0, json.dumps(payload)),
    )
    path = tmp_path / "document"
    path.write_bytes(b"%PDF-1.7 fictional")
    if name == "voice":
        monkeypatch.setattr(voice, "require_voice", lambda: None)
        monkeypatch.setattr(voice, "model_ready", lambda _: True)
        document = voice.transcribe_file(path, tmp_path)
    else:
        module = {"pdf": pdf_text, "ocr": ocr}[name]
        monkeypatch.setattr(module.importlib.util, "find_spec", lambda _: object())
        monkeypatch.setattr(ocr.shutil, "which", lambda _: "/local/tesseract")
        extract = {"pdf": pdf_text.extract_pdf, "ocr": ocr.extract_ocr}[name]
        document = extract(path)
    assert document.text == "a\ufffdb"


@pytest.fixture
def frozen(tmp_path, monkeypatch):
    folder = tmp_path / "Veil app with spaces.app" / "Contents" / "MacOS"
    folder.mkdir(parents=True)
    helper = folder / "veil-runtime"
    helper.touch()
    monkeypatch.setattr(sys, "frozen", True, raising=False)
    monkeypatch.setattr(sys, "executable", str(folder / "Veil"))
    return helper


@pytest.mark.parametrize("target", ["cli", "gateway", "pdf", "ocr", "voice"])
def test_frozen_workers_use_console_helper_and_literal_arguments(frozen, target):
    assert runtime.command(target, "a path with $quotes'", "plain") == [
        str(frozen),
        "--veil-worker",
        target,
        "a path with $quotes'",
        "plain",
    ]


def test_missing_bundle_helper_refuses_instead_of_using_system_python(frozen):
    frozen.unlink()
    with pytest.raises(SettingsError, match="incomplete"):
        runtime.command("pdf")


def test_frozen_startup_hook_and_skill_pin_same_helper(frozen, tmp_path):
    from veil.skill import _bundle

    expected = [str(frozen), "--veil-worker", "cli"]
    assert startup.isolated_command(tmp_path, "status") == [
        *expected,
        "--data-dir",
        str(tmp_path),
        "status",
    ]
    assert cli.hook_command(tmp_path) == [
        *expected,
        "--data-dir",
        str(tmp_path),
        "hook",
    ]
    text = _bundle()["runtime.md"].decode()
    argv = json.loads(text.split("```json\n")[1].split("\n```", 1)[0])
    assert argv == expected


@pytest.mark.parametrize(
    "arguments", [["--veil-worker"], ["--veil-worker", "os.system"]]
)
def test_unknown_or_missing_worker_target_never_imports_code(arguments, monkeypatch):
    monkeypatch.setattr(sys, "argv", ["Veil", *arguments])
    monkeypatch.setattr(
        runtime.importlib, "import_module", lambda _: pytest.fail("unexpected import")
    )
    assert runtime.main() == 2


def test_worker_receives_only_its_own_arguments(monkeypatch):
    monkeypatch.setattr(sys, "argv", ["Veil", "--veil-worker", "voice", "/data"])
    observed = []

    def worker():
        observed.append(list(sys.argv))
        return 7

    monkeypatch.setattr(
        runtime.importlib, "import_module", lambda name: SimpleNamespace(_worker=worker)
    )
    assert runtime.main() == 7
    assert observed == [["Veil", "/data"]]


def test_finder_launch_opens_desktop_and_cli_keeps_arguments(monkeypatch):
    monkeypatch.setattr(cli, "main", lambda arguments: arguments)
    monkeypatch.setattr(sys, "executable", "/Applications/Veil.app/Contents/MacOS/Veil")
    monkeypatch.setattr(sys, "argv", ["Veil"])
    assert runtime.main() == ["desktop"]
    monkeypatch.setattr(sys, "argv", ["Veil", "--help"])
    assert runtime.main() == ["--help"]
