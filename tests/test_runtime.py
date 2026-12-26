"""A bundled runtime stays pinned and dispatches only known entry points."""

import json
import os
import subprocess
import sys
import threading
import time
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


def worker(code):
    return [sys.executable, "-I", "-c", "import os, sys, time\n" + code]


@pytest.fixture
def started(monkeypatch):
    """Record every process, so a test can prove that none was left running."""
    processes = []

    class Recorded(subprocess.Popen):
        def __init__(self, *args, **kwargs):
            super().__init__(*args, **kwargs)
            processes.append(self)

    monkeypatch.setattr(subprocess, "Popen", Recorded)
    return processes


def test_worker_exchanges_large_data_with_its_own_environment():
    source = os.urandom(1024) * 2048
    result = runtime.run_worker(
        worker(
            "data = sys.stdin.buffer.read()\n"
            "sys.stdout.buffer.write(data)\n"
            "sys.stderr.write(os.environ['FICTIONAL'])\n"
            "sys.exit(3)"
        ),
        source,
        30,
        env={**os.environ, "FICTIONAL": "orchard"},
    )
    assert (result.returncode, result.stderr) == (3, b"orchard")
    assert result.stdout == source


def test_worker_that_starts_reading_late_receives_everything():
    # More than a pipe holds, so sending has to continue after the wait.
    code = "time.sleep(0.7); print(len(sys.stdin.buffer.read()), end='')"
    result = runtime.run_worker(
        worker(code), bytes(2_000_000), 30, cancelled=threading.Event()
    )
    assert result.stdout == b"2000000"


def test_cancel_stops_the_worker_at_once(started):
    cancelled = threading.Event()
    threading.Timer(0.5, cancelled.set).start()
    before = time.monotonic()
    with pytest.raises(runtime.CancelledError):
        runtime.run_worker(worker("time.sleep(60)"), b"x", 60, cancelled=cancelled)
    assert time.monotonic() - before < 20
    assert started[0].poll() is not None


def test_timeout_and_interrupt_leave_no_worker_running(started, monkeypatch):
    with pytest.raises(subprocess.TimeoutExpired) as error:
        runtime.run_worker(worker("time.sleep(60)"), b"fictional orchard", 0.5)
    assert "orchard" not in repr(error.value)

    def interrupt(*args, **kwargs):
        raise KeyboardInterrupt

    monkeypatch.setattr(subprocess.Popen, "communicate", interrupt)
    with pytest.raises(KeyboardInterrupt):
        runtime.run_worker(worker("time.sleep(60)"), b"", 60)
    assert [process.poll() is not None for process in started] == [True, True]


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
    payload["damaged"] = False
    for module in (pdf_text, ocr, voice):
        monkeypatch.setattr(
            module,
            "run_worker",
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
