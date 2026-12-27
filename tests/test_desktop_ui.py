"""Opt-in checks against a real Tk event loop, without changing gateway state."""

import gc
import os
import sys
import threading
import time

import pytest

from veil import pdf_text, runtime
from veil.desktop import PROVIDER_MODES, DesktopController
from veil.desktop_ui import DesktopWindow
from veil.gateway.config import SettingsError

pytestmark = pytest.mark.skipif(
    os.environ.get("VEIL_NATIVE_UI") != "1",
    reason="set VEIL_NATIVE_UI=1 on a graphical desktop to exercise native Tk",
)


@pytest.fixture
def window(tmp_path, monkeypatch):
    # Tcl objects from prior tests must be collected on this thread before a
    # new background action can trigger Python's cyclic garbage collector.
    gc.collect()
    app = DesktopWindow(DesktopController(tmp_path / "absent"))
    app.root.withdraw()
    # A real dialog would wait for a person; tests that expect one answer it.
    monkeypatch.setattr(
        app.messagebox, "askyesno", lambda *a, **k: pytest.fail("unexpected dialog")
    )
    yield app
    if not app.closed:
        app.close()
    app.executor.shutdown(wait=True, cancel_futures=True)
    app.control_executor.shutdown(wait=True, cancel_futures=True)


def answer(window, monkeypatch, reply):
    """Answer the replace-text question and count how often it is asked."""
    asked = []
    monkeypatch.setattr(
        window.messagebox, "askyesno", lambda *a, **k: asked.append(a) or reply
    )
    return asked


def pump(window, until):
    deadline = time.monotonic() + 3
    while True:
        # Mapping and geometry events may still be queued even when the last
        # application timer is already clear.
        window.root.update()
        if until():
            return
        if time.monotonic() >= deadline:
            pytest.fail(
                "native UI did not complete its background action: "
                f"{geometry_snapshot(window)}"
            )
        time.sleep(0.01)


def geometry_snapshot(window):
    """Include layout evidence on failure, without text or configuration values."""
    try:
        widgets = {}
        snapshot = {
            "state": window.root.state(),
            "geometry": window.root.geometry(),
            "page": window.current_page,
            "preview_wide": window.preview_wide,
            "layout_timer": window.layout_timer,
            "viewport_yview": window.viewport.yview(),
            "widgets": widgets,
        }
        for name in (
            "root",
            "viewport",
            "content",
            "preview_panes",
            "original_pane",
            "result_pane",
            "source",
            "output",
        ):
            widget = getattr(window, name)
            while str(widget) not in widgets:
                widgets[str(widget)] = {
                    "name": name,
                    "class": widget.winfo_class(),
                    "xy": (widget.winfo_x(), widget.winfo_y()),
                    "size": (widget.winfo_width(), widget.winfo_height()),
                    "requested": (widget.winfo_reqwidth(), widget.winfo_reqheight()),
                    "mapped": widget.winfo_ismapped(),
                }
                if widget is window.root:
                    break
                widget = widget.master
                name += ".parent"
        return snapshot
    except window.tk.TclError:
        return {"closed": window.closed}


def show_window(window):
    # Match run(): initialize the layout, map Overview, then allow navigation.
    window.root.update_idletasks()
    window.root.deiconify()
    pump(
        window,
        lambda: (
            window.root.winfo_ismapped()
            and window.viewport.winfo_ismapped()
            and window.viewport.winfo_width() > 1
            and window.layout_timer is None
        ),
    )


def test_logo_animates_without_blocking_and_close_cancels_callbacks(window):
    release = threading.Event()

    def work():
        assert release.wait(3)
        return "Done"

    window.submit(work, "Working locally…")
    window._receive()
    phase = window.phase
    try:
        pump(window, lambda: window.phase != phase)
        assert window.loader.itemcget(window.arc, "extent") != "0.0"
        assert window.app_icon.width() >= 256
        assert window.app_icon.transparency_get(0, 0)
        assert window.mark.transparency_get(0, 0)
        assert window.mark.width() > 30
        window.close()
    finally:
        release.set()


def test_error_stops_loader_and_survives_quiet_status_refresh(window):
    def fail():
        raise SettingsError("Choose a trusted local model folder.")

    window.submit(fail, "Validating…")
    window._receive()
    pump(window, lambda: not window.pending)
    assert window.notice.get() == "Choose a trusted local model folder."
    assert float(window.loader.itemcget(window.arc, "extent")) == 0
    assert window.animation is None
    assert not window.controller.directory.exists()


def test_result_that_cannot_be_shown_does_not_block_later_actions(window):
    window._receive()

    def fail(_):
        raise ValueError("private value")

    window.submit(lambda: "result", "First action", fail)
    pump(window, lambda: not window.pending and "could not" in window.notice.get())
    assert "private" not in window.notice.get()
    window.submit(lambda: "Second action completed", "Second action")
    pump(window, lambda: window.notice.get() == "Second action completed")
    assert not window.pending


def test_closing_while_a_result_is_shown_leaves_no_callbacks(window):
    errors = []
    window.root.report_callback_exception = lambda *args: errors.append(args)
    window.submit(lambda: "result", "Action", lambda _: window.close())
    deadline = time.monotonic() + 3
    while not window.closed and time.monotonic() < deadline:
        window._receive()
    assert window.closed
    assert errors == []


def test_provider_selection_is_explicit_and_survives_status_refresh(
    window, monkeypatch
):
    calls = []
    monkeypatch.setattr(
        window.controller, "provider", lambda mode: calls.append(mode) or "Applied"
    )
    snapshot = {
        "gateway": {
            "state": "running",
            "api": "openai",
            "auth": "chatgpt",
            "port": 8485,
        },
        "startup": {"state": "disabled"},
        "names": False,
        "registrations": 0,
    }
    window._update_snapshot(snapshot)
    assert window.provider_mode.get() == "OpenAI · ChatGPT sign-in (Codex)"
    window.provider_mode.set("Anthropic · API key / Claude Code")
    window.provider_choice.event_generate("<<ComboboxSelected>>")
    window._update_snapshot(snapshot)
    assert window.provider_mode.get().startswith("Anthropic")
    assert calls == []
    window._apply_provider()
    window._receive()
    pump(window, lambda: bool(calls) and not window.provider_dirty)
    assert calls == ["Anthropic · API key / Claude Code"]


def test_provider_apply_unavailable_when_startup_controls_mode(window):
    snapshot = {
        "gateway": {
            "state": "running",
            "api": "anthropic",
            "auth": "api-key",
            "port": 8484,
        },
        "startup": {"state": "enabled"},
        "names": False,
        "registrations": 0,
    }
    window._update_snapshot(snapshot)
    assert str(window.apply_provider["state"]) == "disabled"
    assert "http://127.0.0.1:8484" in window.provider_label["text"]


def test_only_visible_page_participates_in_keyboard_navigation(window):
    window.show_page("Masking preview")
    assert window.pages["Masking preview"].grid_info()
    assert not window.pages["Overview"].grid_info()
    assert not window.pages["Settings"].grid_info()
    window.source.insert("1.0", "Fictional input")
    window.show_page("Settings")
    window.show_page("Masking preview")
    assert window.source.get("1.0", "end-1c") == "Fictional input"
    window._clear_preview()
    with pytest.raises(window.tk.TclError, match="nothing to undo"):
        window.source.edit_undo()


def test_logo_fallback_works_without_pillow(tmp_path, monkeypatch):
    import importlib

    real_import = importlib.import_module

    def without_pillow(name, *args, **kwargs):
        if name == "PIL.Image":
            raise ImportError("optional dependency absent")
        return real_import(name, *args, **kwargs)

    monkeypatch.setattr("veil.desktop_ui.importlib.import_module", without_pillow)
    app = DesktopWindow(DesktopController(tmp_path / "absent"))
    try:
        assert 32 <= app.mark.width() <= 64
        assert 256 <= app.app_icon.width() <= 512
        assert app.app_icon.transparency_get(0, 0)
        assert app.brand_name.cget("text") == "veil"
    finally:
        app.close()


def test_pdf_import_updates_preview_without_retaining_previous_undo(
    window, monkeypatch
):
    from veil.pdf_text import PDFText

    monkeypatch.setattr(window.filedialog, "askopenfilename", lambda **_: "/local.pdf")
    monkeypatch.setattr(
        window.controller,
        "import_pdf",
        lambda _: PDFText("jane@example.com", 2, 1),
    )
    asked = answer(window, monkeypatch, True)
    window.source.insert("1.0", "previous private text")
    window._set_output("previous output")
    window._import_pdf()
    assert len(asked) == 1
    assert window.pending
    assert window.output.get("1.0", "end-1c") == ""
    window._receive()
    pump(window, lambda: window.source.get("1.0", "end-1c") == "jane@example.com")
    assert "1 page had no text" in window.pdf_detail.cget("text")
    assert "original PDF is unchanged" in window.notice.get()
    with pytest.raises(window.tk.TclError, match="nothing to undo"):
        window.source.edit_undo()
    window._clear_preview()
    assert window.source.get("1.0", "end-1c") == ""
    assert "Read 2 PDF pages" not in window.pdf_detail.cget("text")


def test_pdf_import_failure_preserves_existing_input(window, monkeypatch):
    def fail(_):
        raise SettingsError("Scanned pages need OCR support.")

    monkeypatch.setattr(window.filedialog, "askopenfilename", lambda **_: "/local.pdf")
    monkeypatch.setattr(window.controller, "import_pdf", fail)
    answer(window, monkeypatch, True)
    window.source.insert("1.0", "unfinished input")
    window._import_pdf()
    window._receive()
    pump(window, lambda: "OCR support" in window.notice.get())
    assert window.source.get("1.0", "end-1c") == "unfinished input"
    assert window.output.get("1.0", "end-1c") == ""


def test_cancelled_pdf_picker_preserves_preview(window, monkeypatch):
    monkeypatch.setattr(window.filedialog, "askopenfilename", lambda **_: "")
    window.source.insert("1.0", "unfinished input")
    window._set_output("previous output")
    window._import_pdf()
    assert not window.pending
    assert window.source.get("1.0", "end-1c") == "unfinished input"
    assert window.output.get("1.0", "end-1c") == "previous output"


def test_scan_import_explains_review_and_clears_previous_undo(window, monkeypatch):
    from veil.ocr import OCRText

    monkeypatch.setattr(window.filedialog, "askopenfilename", lambda **_: "/scan.png")
    monkeypatch.setattr(
        window.controller, "import_scan", lambda _: OCRText("jane@example.com", 2, 1)
    )
    asked = answer(window, monkeypatch, True)
    window.source.insert("1.0", "previous private text")
    window._set_output("previous output")
    window._import_scan()
    assert len(asked) == 1
    assert window.pending
    assert window.output.get("1.0", "end-1c") == ""
    window._receive()
    pump(window, lambda: not window.pending)
    assert window.source.get("1.0", "end-1c") == "jane@example.com"
    assert "1 page had no recognized text" in window.pdf_detail.cget("text")
    assert "review before sharing" in window.pdf_detail.cget("text")
    assert "Correct any misread details" in window.notice.get()
    with pytest.raises(window.tk.TclError, match="nothing to undo"):
        window.source.edit_undo()


def test_scan_failure_preserves_input_and_cancel_preserves_preview(window, monkeypatch):
    def fail(_):
        raise SettingsError("OCR found no readable text.")

    monkeypatch.setattr(window.filedialog, "askopenfilename", lambda **_: "/scan.png")
    monkeypatch.setattr(window.controller, "import_scan", fail)
    answer(window, monkeypatch, True)
    window.source.insert("1.0", "unfinished input")
    window._set_output("previous output")
    window._import_scan()
    window._receive()
    pump(window, lambda: not window.pending)
    assert window.source.get("1.0", "end-1c") == "unfinished input"
    assert window.output.get("1.0", "end-1c") == ""
    monkeypatch.setattr(window.filedialog, "askopenfilename", lambda **_: "")
    window._set_output("current output")
    window._import_scan()
    assert not window.pending
    assert window.output.get("1.0", "end-1c") == "current output"


def test_audio_import_enters_editable_review_without_undo(window, monkeypatch):
    from veil.voice import VoiceText

    monkeypatch.setattr(window.filedialog, "askopenfilename", lambda **_: "/voice.wav")
    monkeypatch.setattr(
        window.controller, "import_audio", lambda _: VoiceText("Jane example", 2)
    )
    answer(window, monkeypatch, True)
    window.source.insert("1.0", "unfinished text")
    window._set_output("old output")
    window._import_audio()
    assert window.pending
    assert window.output.get("1.0", "end-1c") == ""
    window._receive()
    pump(window, lambda: window.source.get("1.0", "end-1c") == "Jane example")
    assert "review before sharing" in window.pdf_detail.cget("text")
    assert "Correct misheard" in window.notice.get()
    with pytest.raises(window.tk.TclError, match="nothing to undo"):
        window.source.edit_undo()


class FakeRecording:
    def __init__(self):
        self.finished = threading.Event()
        self.cancelled = threading.Event()
        self.stopped = False

    def cancel(self):
        self.cancelled.set()

    def stop(self):
        self.stopped = True
        return b"fictional audio"


def start_fake_recording(window, monkeypatch):
    recording = FakeRecording()
    monkeypatch.setattr(window.controller, "start_recording", lambda: recording)
    window._record_voice()
    window._receive()
    pump(window, lambda: window.record_button.cget("text") == "Stop & transcribe")
    return recording


def test_record_stop_transcribes_only_after_device_is_closed(window, monkeypatch):
    from veil.voice import VoiceText

    recording = start_fake_recording(window, monkeypatch)
    assert str(window.record_button.cget("state")) == "normal"
    assert str(window.discard_recording.cget("state")) == "normal"
    assert str(window.source.cget("state")) == "disabled"
    assert "Recording" in window.notice.get()

    def transcribe(value):
        assert value is recording
        value.stop()
        assert value.stopped
        return VoiceText("Jane Example", 2)

    monkeypatch.setattr(window.controller, "transcribe_recording", transcribe)
    window._record_voice()
    pump(window, lambda: window.source.get("1.0", "end-1c") == "Jane Example")
    assert window.recording is None
    assert window.record_timer is None
    assert recording.stopped


def test_discard_stops_microphone_and_preserves_previous_input(window, monkeypatch):
    answer(window, monkeypatch, True)
    window.source.insert("1.0", "unfinished text")
    recording = start_fake_recording(window, monkeypatch)
    window._discard_recording()
    pump(window, lambda: recording.cancelled.is_set())
    assert window.recording is None
    assert window.record_timer is None
    assert window.source.get("1.0", "end-1c") == "unfinished text"


def test_voice_setup_shows_progress_and_offers_repair(window, monkeypatch):
    release = threading.Event()

    def setup(directory, cancelled, progress):
        progress(34_000_000, 78_000_000)
        assert release.wait(3)
        return "Local voice model is ready."

    monkeypatch.setattr("veil.voice_model.setup_model", setup)
    window._update_snapshot({**ready_snapshot(), "voice": False})
    assert window.voice_button["text"] == "Download voice model"
    window._receive()
    window.voice_button.invoke()
    pump(window, lambda: window.busy_text["text"] == "Downloaded 34 of 78 MB")
    release.set()
    pump(window, lambda: not window.pending)
    assert window.busy_text["text"] == ""
    window._update_snapshot({**ready_snapshot(), "voice": True})
    assert "repair" in window.voice_button["text"]


def test_capture_limit_automatically_stops_and_transcribes(window, monkeypatch):
    from veil.voice import VoiceText

    recording = start_fake_recording(window, monkeypatch)

    def transcribe(value):
        value.stop()
        return VoiceText("Timed recording", 300)

    monkeypatch.setattr(window.controller, "transcribe_recording", transcribe)
    recording.finished.set()
    window._record_tick()
    pump(window, lambda: window.source.get("1.0", "end-1c") == "Timed recording")
    assert recording.stopped


def test_close_cancels_recording_even_when_microphone_is_still_opening(
    window, monkeypatch
):
    entered, release = threading.Event(), threading.Event()
    recording = FakeRecording()

    def start():
        entered.set()
        assert release.wait(3)
        return recording

    monkeypatch.setattr(window.controller, "start_recording", start)
    window._record_voice()
    assert entered.wait(1)
    window.close()
    release.set()
    assert recording.cancelled.wait(2)


def test_close_stops_active_microphone(window, monkeypatch):
    recording = start_fake_recording(window, monkeypatch)
    window.close()
    assert recording.cancelled.is_set()


def ready_snapshot():
    return {
        "gateway": {
            "state": "running",
            "api": "openai",
            "auth": "chatgpt",
            "port": 8485,
        },
        "startup": {"state": "disabled"},
        "names": False,
        "registrations": 0,
    }


def state(widget):
    return str(widget["state"])


def test_failed_start_keeps_its_reason_visible(window):
    snapshot = ready_snapshot()
    snapshot["gateway"].update(state="failed", detail="The gateway could not start.")
    window._update_snapshot(snapshot)
    assert window.gateway_title["text"] == "Gateway could not start"
    assert window.gateway_detail["text"] == "The gateway could not start."
    assert str(window.badge["foreground"]) == "#ae3c3c"
    assert state(window.start_button) == "normal"
    snapshot = ready_snapshot()
    snapshot["gateway"].update(state="failed", error="port_in_use", detail="In use.")
    window._update_snapshot(snapshot)
    assert "port 8485" in window.gateway_detail["text"]
    assert "veil start --port" in window.gateway_detail["text"]


def test_settings_problem_is_shown_and_leaves_gateway_controls(window):
    show_window(window)
    broken = {
        **ready_snapshot(),
        "names": None,
        "registrations": None,
        "problem": "config.json: not valid JSON",
    }
    window._update_snapshot(broken)
    window.root.update()
    assert window.settings_problem.winfo_ismapped()
    assert "not valid JSON" in window.settings_problem["text"]
    assert state(window.stop_button) == state(window.restart_button) == "normal"
    assert state(window.disable_names) == "disabled"
    window._update_snapshot(ready_snapshot())
    window.root.update()
    assert not window.settings_problem.winfo_ismapped()


def test_running_gateway_with_older_settings_asks_for_a_restart(window):
    window._update_snapshot({**ready_snapshot(), "restart": True})
    assert "Restart needed" in window.badge["text"]
    assert "Restart needed" in window.side_status["text"]
    assert "not masked" in window.gateway_detail["text"]
    assert state(window.restart_button) == "normal"
    stopped = {**ready_snapshot(), "restart": True}
    stopped["gateway"]["state"] = "stopped"
    window._update_snapshot(stopped)
    assert "Restart needed" not in window.badge["text"]
    window._update_snapshot({**ready_snapshot(), "restart": False})
    assert window.side_status["text"] == "●  Gateway ready"


@pytest.mark.parametrize(
    ("startup", "label", "enable", "disable", "blocked"),
    [
        ({"state": "disabled", "active": False}, "disabled", 1, 0, ""),
        ({"state": "enabled", "active": True}, "enabled", 0, 1, "registered"),
        ({"state": "enabled", "active": False}, "not running", 1, 1, "registered"),
        (
            {"state": "unknown", "active": False, "detail": "folder is shared"},
            "folder is shared",
            0,
            0,
            "can be checked",
        ),
    ],
)
def test_startup_state_explains_which_controls_are_available(
    window, startup, label, enable, disable, blocked
):
    window._update_snapshot({**ready_snapshot(), "startup": startup})
    assert label in window.startup_label["text"]
    assert state(window.enable_startup) == ("normal" if enable else "disabled")
    assert state(window.disable_startup) == ("normal" if disable else "disabled")
    assert state(window.apply_provider) == ("disabled" if blocked else "normal")
    assert blocked in window.provider_blocked["text"]
    assert bool(blocked) == bool(window.provider_blocked["text"])


def test_quiet_poll_never_locks_controls_or_drops_user_action(window):
    poll_started, release_poll = threading.Event(), threading.Event()
    action_started, release_action = threading.Event(), threading.Event()
    window._update_snapshot(ready_snapshot())
    window.notice.set("Previous action completed")

    def read():
        poll_started.set()
        assert release_poll.wait(3)
        return ready_snapshot()

    def action():
        action_started.set()
        assert release_action.wait(3)
        return "User action completed"

    window.submit(read, "Quiet read", window._update_snapshot, foreground=False)
    try:
        assert poll_started.wait(1)
        assert window.refreshing
        assert not window.pending
        assert str(window.stop_button["state"]) == "normal"
        assert str(window.provider_choice["state"]) == "readonly"
        assert window.notice.get() == "Previous action completed"
        assert window.animation is None
        window.submit(action, "User action", control=True)
        assert window.controlling
        window._receive()
        release_poll.set()
        pump(window, lambda: not window.refreshing and action_started.is_set())
        assert window.controlling
        assert window.animation is not None
        assert str(window.stop_button["state"]) == "disabled"
        assert window.notice.get() == "User action"
        release_action.set()
        pump(window, lambda: window.notice.get() == "User action completed")
    finally:
        release_poll.set()
        release_action.set()


def test_menu_bar_icon_calls_an_open_window_forward(window, monkeypatch):
    raised = []
    monkeypatch.setattr(window.root, "lift", lambda: raised.append("lift"))
    monkeypatch.setattr(window.root, "focus_force", lambda: raised.append("focus"))
    source, sender = os.pipe()
    try:
        window.listen(source)
        show_window(window)
        window.root.iconify()
        window._receive()
        assert not raised
        os.write(sender, b"\n")
        pump(window, lambda: raised == ["lift", "focus"])
        pump(window, lambda: window.root.state() == "normal")
    finally:
        os.close(sender)
    # The menu can quit without closing the window it opened.
    pump(
        window,
        lambda: "veil-summon" not in [thread.name for thread in threading.enumerate()],
    )
    os.close(source)
    assert not window.closed


@pytest.fixture
def slow_import(window, monkeypatch, tmp_path):
    """Import a PDF with a real worker process that never answers."""
    processes = []
    original = runtime.subprocess.Popen

    def start(*args, **kwargs):
        processes.append(original(*args, **kwargs))
        return processes[-1]

    path = tmp_path / "fictional.pdf"
    path.write_bytes(b"%PDF-1.7")
    monkeypatch.setattr(runtime.subprocess, "Popen", start)
    monkeypatch.setattr(pdf_text.importlib.util, "find_spec", lambda _: object())
    monkeypatch.setattr(
        pdf_text,
        "command",
        lambda _: [sys.executable, "-I", "-c", "import time; time.sleep(60)"],
    )
    monkeypatch.setattr(window.filedialog, "askopenfilename", lambda **_: str(path))
    monkeypatch.setattr(window.controller, "snapshot", ready_snapshot)
    window._update_snapshot(ready_snapshot())
    show_window(window)
    window._receive()
    window._import_pdf()
    pump(window, lambda: bool(processes))
    return processes


def test_cancel_stops_an_import_and_keeps_existing_text(window, slow_import):
    window.source.configure(state="normal")
    window.source.insert("1.0", "my draft")
    window.source.configure(state="disabled")
    assert window.cancel_button.winfo_ismapped()
    window.cancel_button.invoke()
    assert state(window.cancel_button) == "disabled"
    pump(window, lambda: not window.pending)
    assert slow_import[0].poll() is not None
    assert "Cancelled" in window.notice.get()
    assert window.source.get("1.0", "end-1c") == "my draft"
    window.root.update()
    assert not window.cancel_button.winfo_ismapped()
    # Cancelling one action must not cancel the next.
    window.submit(lambda: "Next action completed", "Next action")
    pump(window, lambda: window.notice.get() == "Next action completed")


def test_gateway_can_be_stopped_while_an_import_runs(window, slow_import, monkeypatch):
    calls = []
    monkeypatch.setattr(
        window.controller,
        "gateway",
        lambda operation: calls.append(operation) or "Gateway: stopped",
    )
    assert state(window.stop_button) == "normal"
    assert {state(button) for button in window.buttons} == {"disabled"}
    window.stop_button.invoke()
    assert state(window.stop_button) == "disabled"
    pump(window, lambda: not window.controlling)
    assert calls == ["stop"]
    assert window.pending
    assert window.animation is not None
    assert state(window.cancel_button) == "normal"
    assert {state(button) for button in window.buttons} == {"disabled"}


def test_closing_the_window_stops_a_running_import(window, slow_import):
    window.close()
    window.executor.shutdown(wait=True)
    assert slow_import[0].poll() is not None


def test_footer_shows_both_lines_in_full(window):
    show_window(window)
    window.root.geometry("840x640")
    window.notice.set("A long message about the gateway and its settings. " * 3)
    window.root.update()
    for label in window.message.winfo_children():
        assert label.winfo_height() >= label.winfo_reqheight()


def test_cancel_button_does_not_cover_a_long_message(window, slow_import):
    window.root.geometry("840x640")
    window.notice.set("A long message about the gateway and its settings. " * 3)
    pump(window, lambda: window.layout_timer is None)
    window.root.update()
    message, button = window.notice_label, window.cancel_button
    assert button.winfo_width() >= button.winfo_reqwidth()
    assert message.winfo_rootx() + message.winfo_width() <= button.winfo_rootx()


def test_unchanged_snapshot_does_not_redraw_or_reset_pending_selection(
    window, monkeypatch
):
    snapshot = ready_snapshot()
    window._update_snapshot(snapshot)
    window.provider_mode.set("Anthropic · API key / Claude Code")
    window.provider_dirty = True

    def unexpected_redraw(**kwargs):
        pytest.fail("unchanged status repainted widgets")

    monkeypatch.setattr(window.badge, "configure", unexpected_redraw)
    monkeypatch.setattr(window.stop_button, "configure", unexpected_redraw)
    window._update_snapshot(dict(snapshot))
    assert window.provider_mode.get().startswith("Anthropic")


def test_late_poll_failure_preserves_action_message(window):
    window._update_snapshot(ready_snapshot())
    window.notice.set("Preview complete")
    window._complete(window._update_snapshot, None, "Status read failed", False)
    assert window.notice.get() == "Preview complete"
    assert window.gateway_state == "unknown"


def test_page_scroll_position_survives_navigation(window):
    window.root.geometry("840x640")
    window.root.deiconify()
    mapped_at = time.monotonic()
    window.reduce_motion.set(True)
    window.show_page("Settings")
    pump(
        window,
        lambda: (
            window.content.winfo_reqheight() > window.viewport.winfo_height()
            and window.layout_timer is None
            and time.monotonic() - mapped_at > 0.25
        ),
    )
    window.viewport.yview_moveto(0.5)
    position = window.viewport.yview()[0]
    assert position > 0.1, (
        window.root.geometry(),
        window.content.winfo_reqheight(),
        window.viewport.winfo_height(),
        window.viewport.cget("scrollregion"),
    )
    window.show_page("Overview")
    pump(window, lambda: window.layout_timer is None)
    window.show_page("Settings")
    pump(window, lambda: window.layout_timer is None)
    assert abs(window.viewport.yview()[0] - position) < 0.01


def test_rapid_navigation_settles_and_close_cancels_motion(window):
    errors = []
    window.root.report_callback_exception = lambda *args: errors.append(args)
    window.root.deiconify()
    window.source.insert("1.0", "Unfinished private draft")
    for _ in range(10):
        window.show_page("Settings")
        window.show_page("Masking preview")
        window.show_page("Overview")
    pump(window, lambda: window.transition is None and window.layout_timer is None)
    assert window.viewport.coords(window.content_window) == [0.0, 0.0]
    assert window.source.get("1.0", "end-1c") == "Unfinished private draft"
    assert errors == []
    window.show_page("Settings")
    assert window.transition is not None
    window.close()
    window.close()


def test_reduce_motion_keeps_loader_static_and_navigation_instant(window):
    release = threading.Event()
    window.reduce_motion.set(True)
    window._motion_changed()
    window.show_page("Settings")
    assert window.transition is None
    window.submit(lambda: release.wait(3), "Working")
    try:
        assert window.animation is None
        assert float(window.loader.itemcget(window.arc, "extent")) > 0
    finally:
        release.set()


def test_action_and_notice_do_not_move_sidebar_or_viewport(window):
    release = threading.Event()
    window.root.deiconify()
    mapped_at = time.monotonic()
    pump(
        window,
        lambda: time.monotonic() - mapped_at > 0.25 and window.layout_timer is None,
    )
    before = (window.viewport.winfo_height(), window.loader.winfo_y())
    window.submit(lambda: release.wait(3), "A long action label " * 12)
    try:
        window.root.update()
        after = (window.viewport.winfo_height(), window.loader.winfo_y())
        assert after == before
    finally:
        release.set()


def test_editing_source_invalidates_previous_masked_result(window):
    window.source.insert("1.0", "jane@example.com")
    window.root.update()
    window._set_output("[EMAIL_1]")
    window.source.insert("end", " and another detail")
    window.root.update()
    assert window.output.get("1.0", "end-1c") == ""


def test_every_page_fits_minimum_width_without_clipped_controls(window):
    window.root.deiconify()
    errors = []
    window.root.report_callback_exception = lambda *args: errors.append(args)
    # The label while recording is the longer one.
    window.record_button.configure(text="Stop & transcribe")
    for width, height in ((1160, 820), (840, 640), (980, 720)):
        window.root.geometry(f"{width}x{height}")
        for name in window.pages:
            window.show_page(name)
            pump(
                window,
                lambda: window.transition is None and window.layout_timer is None,
            )
            window.root.update()
            left = window.viewport.winfo_rootx()
            right = left + window.viewport.winfo_width()
            for button in [*window.buttons, window.provider_choice]:
                if button.winfo_ismapped():
                    assert button.winfo_width() >= button.winfo_reqwidth()
                    assert button.winfo_rootx() >= left
                    assert button.winfo_rootx() + button.winfo_width() <= right
    assert errors == []


def test_example_masks_in_real_controller_and_stays_until_source_changes(window):
    window.root.deiconify()
    window.show_page("Masking preview")
    window._example()
    window.root.update()
    window._mask_preview()
    window._receive()
    pump(window, lambda: window.notice.get().startswith("Preview complete"))
    masked = window.output.get("1.0", "end-1c")
    assert "jane@example.com" not in masked
    assert "EMAIL" in masked
    window.root.update()
    assert window.output.get("1.0", "end-1c") == masked
    window.source.insert("end", " A new detail.")
    window.root.update()
    assert window.output.get("1.0", "end-1c") == ""
    assert not window.controller.directory.exists()


def test_preview_reflows_without_losing_text_or_restoring_editable_output(window):
    show_window(window)
    window.reduce_motion.set(True)
    window.show_page("Masking preview")
    window.source.insert("1.0", "jane@example.com")
    window.root.update()
    window._set_output("[EMAIL_1]")
    wide_width = min(1160, window.root.winfo_screenwidth())
    max_height = window.root.maxsize()[1]
    for width, wide in ((wide_width, True), (840, False), (wide_width, True)):
        # Aqua may keep a window at its previous zoomed width. Constrain this
        # test window within the screen, then check the actual pane breakpoint.
        window.root.minsize(width, 640)
        window.root.maxsize(width, max_height)
        window.root.geometry(f"{width}x760")
        pump(
            window,
            lambda wide=wide: (
                (window.preview_panes.winfo_width() >= 700) is wide
                and window.preview_wide is wide
                and window.layout_timer is None
                and window.source.winfo_ismapped()
                and window.output.winfo_ismapped()
                and window.original_pane.winfo_width() > 1
                and window.result_pane.winfo_width() > 1
            ),
        )
        original, result = window.original_pane, window.result_pane
        if wide:
            assert result.winfo_x() >= original.winfo_x() + original.winfo_width()
            assert result.winfo_y() == original.winfo_y()
        else:
            assert result.winfo_x() == original.winfo_x()
            assert result.winfo_y() >= original.winfo_y() + original.winfo_height()
        assert (
            result.winfo_x() + result.winfo_width()
            <= window.preview_panes.winfo_width()
        )
        assert window.source.get("1.0", "end-1c") == "jane@example.com"
        assert window.output.get("1.0", "end-1c") == "[EMAIL_1]"
        assert str(window.output.cget("state")) == "disabled"


def test_native_view_menu_switches_pages_without_running_gateway(window):
    menu = window.root.nametowidget(window.root.cget("menu"))
    view = window.root.nametowidget(menu.entrycget("View", "menu"))
    view.invoke("Settings")
    assert window.current_page == "Settings"
    assert not window.pending
    assert not window.controller.directory.exists()


MODIFIER = "Command" if sys.platform == "darwin" else "Control"


def test_number_keys_switch_pages(window):
    show_window(window)
    window.root.focus_force()
    pump(window, lambda: window.root.focus_get() is not None)
    for key, page in ((2, "Masking preview"), (3, "Settings"), (1, "Overview")):
        window.root.event_generate(f"<{MODIFIER}-KeyPress-{key}>")
        window.root.update()
        assert window.current_page == page


@pytest.mark.parametrize("held", [0, 0x4, 0x8], ids=["none", "control", "mod1"])
@pytest.mark.parametrize("button", [1, 2, 3])
def test_clicks_never_switch_pages(window, held, button):
    # Mod1 is Command on a Mac and NumLock on Windows, where it is often on.
    show_window(window)
    window.show_page("Masking preview")
    pump(window, lambda: window.transition is None and window.layout_timer is None)
    window.source.event_generate(f"<ButtonPress-{button}>", x=8, y=8, state=held)
    window.source.event_generate(f"<ButtonRelease-{button}>", x=8, y=8, state=held)
    window.root.update()
    assert window.current_page == "Masking preview"


def show_settings(window):
    show_window(window)
    window.root.geometry("900x640")
    window.show_page("Settings")
    pump(window, lambda: window.transition is None and window.layout_timer is None)
    window.root.update()
    assert window.viewport.canvasy(0) == 0


def trackpad(window, widget, down, sideways=0):
    packed = (sideways & 0xFFFF) << 16 | (-down & 0xFFFF)
    window.root.tk.call(
        "event", "generate", str(widget), "<TouchpadScroll>", "-delta", packed
    )
    window.root.update()


def test_trackpad_scrolls_the_page_by_pixels(window):
    if window.tk.TkVersion < 8.7:
        pytest.skip("this Tk reports trackpad scrolling as wheel events")
    show_settings(window)
    for _ in range(10):
        trackpad(window, window.provider_label, 7)
    assert window.viewport.canvasy(0) == 70
    trackpad(window, window.provider_label, 0, sideways=40)
    trackpad(window, window.provider_label, 0, sideways=-40)
    assert window.viewport.canvasy(0) == 70
    trackpad(window, window.provider_label, -500)
    assert window.viewport.canvasy(0) == 0


def test_scrolling_over_a_choice_moves_the_page_and_keeps_the_choice(window):
    show_settings(window)
    window.provider_mode.set(next(iter(PROVIDER_MODES)))
    before = window.provider_mode.get(), window.kind.get()
    notch = -1 if sys.platform == "darwin" and window.tk.TkVersion < 8.7 else -120
    window.provider_choice.event_generate("<MouseWheel>", delta=notch)
    window.root.update()
    assert window.viewport.canvasy(0) == 24
    window.kind_choice.event_generate("<MouseWheel>", delta=notch)
    window.root.update()
    assert window.viewport.canvasy(0) == 48
    if window.tk.TkVersion >= 8.7:
        trackpad(window, window.provider_choice, 30)
        assert window.viewport.canvasy(0) == 78
    assert (window.provider_mode.get(), window.kind.get()) == before
    assert not window.provider_dirty


@pytest.mark.parametrize("action", ["example", "pdf", "scan", "audio", "record"])
def test_typed_text_is_replaced_only_after_a_yes(window, monkeypatch, action):
    started = []
    monkeypatch.setattr(window.filedialog, "askopenfilename", lambda **_: "/local")
    for name in ("import_pdf", "import_scan", "import_audio"):
        monkeypatch.setattr(window.controller, name, started.append)
    monkeypatch.setattr(
        window.controller, "start_recording", lambda: started.append("microphone")
    )
    run = {
        "example": window._example,
        "pdf": window._import_pdf,
        "scan": window._import_scan,
        "audio": window._import_audio,
        "record": window._record_voice,
    }[action]
    window.source.insert("1.0", "my own draft")
    window._set_output("my own preview")
    asked = answer(window, monkeypatch, False)
    run()
    window.executor.submit(lambda: None).result(3)
    assert len(asked) == 1
    assert not started
    assert not window.pending
    assert window.source.get("1.0", "end-1c") == "my own draft"
    assert window.output.get("1.0", "end-1c") == "my own preview"


def test_text_the_app_inserted_is_replaced_without_asking(window, monkeypatch):
    from veil.pdf_text import PDFText

    monkeypatch.setattr(window.filedialog, "askopenfilename", lambda **_: "/local")
    monkeypatch.setattr(
        window.controller, "import_pdf", lambda _: PDFText("from the document\n", 1, 0)
    )
    window._receive()
    window._example()
    example = window.source.get("1.0", "end-1c")
    window._example()
    assert window.source.get("1.0", "end-1c") == example
    window._import_pdf()
    pump(window, lambda: not window.pending)
    assert "from the document" in window.source.get("1.0", "end-1c")
    window._example()
    assert window.source.get("1.0", "end-1c") == example
    # One correction makes it the user's own text.
    window.source.insert("end", " Thanks.")
    asked = answer(window, monkeypatch, False)
    window._example()
    assert len(asked) == 1
    assert window.source.get("1.0", "end-1c") == example + " Thanks."


def test_private_value_is_cleared_only_after_it_is_saved(window, monkeypatch):
    def refuse(kind, value):
        raise SettingsError("config.json could not be saved")

    monkeypatch.setattr(window.controller, "register", refuse)
    window._receive()
    window.private.set("Jan Nowak")
    window._register()
    pump(window, lambda: not window.pending)
    assert window.notice.get() == "config.json could not be saved"
    assert window.private.get() == "Jan Nowak"

    monkeypatch.setattr(window.controller, "register", lambda *_: "Value registered.")
    recording = start_fake_recording(window, monkeypatch)
    window._register()
    assert window.private.get() == "Jan Nowak"
    window._discard_recording()
    pump(window, lambda: recording.cancelled.is_set() and not window.pending)

    window._register()
    pump(window, lambda: not window.pending)
    assert window.private.get() == ""
    assert window.notice.get() == "Value registered."

    # A second value typed while the first is saved stays in the field.
    window.private.set("Jan Nowak")
    window._register()
    window.private.set("Ada Quill")
    pump(window, lambda: not window.pending)
    assert window.private.get() == "Ada Quill"


def test_return_registers_the_private_value(window, monkeypatch):
    calls = []
    monkeypatch.setattr(
        window.controller,
        "register",
        lambda kind, value: calls.append((kind, value)) or "Value registered.",
    )
    show_settings(window)
    window._receive()
    window.private_entry.focus_force()
    window.private.set("Jan Nowak")
    pump(window, lambda: window.root.focus_get() is window.private_entry)
    window.private_entry.event_generate("<Return>")
    pump(window, lambda: not window.pending and bool(calls))
    assert calls == [("PERSON", "Jan Nowak")]


def test_select_all_matches_the_edit_menu(window):
    keys = window.root.tk.call("event", "info", "<<SelectAll>>")
    assert f"<{'Mod1' if sys.platform == 'darwin' else 'Control'}-Key-a>" in [
        str(key) for key in keys
    ]
    assert "<Control-Key-a>" not in window.root.event_info("<<LineStart>>") or (
        sys.platform == "darwin"
    )


def descendants(widget):
    for child in widget.winfo_children():
        yield child
        yield from descendants(child)


def test_readonly_result_is_keyboard_reachable_and_stays_readonly(window):
    show_window(window)
    window.reduce_motion.set(True)
    window.show_page("Masking preview")
    pump(
        window,
        lambda: (
            window.source.winfo_ismapped()
            and window.output.winfo_ismapped()
            and window.layout_timer is None
        ),
    )
    window._set_output("[EMAIL_1]")
    current = window.source
    visited = set()
    while str(current) not in visited:
        visited.add(str(current))
        current = current.tk_focusNext()
    assert str(window.output) in visited
    assert not any(
        str(item).startswith(str(window.pages["Settings"])) for item in visited
    )
    window.output.event_generate("<<SelectAll>>")
    assert window.output.get("sel.first", "sel.last").strip() == "[EMAIL_1]"
    window.output.insert("end", "must not be editable")
    assert window.output.get("1.0", "end-1c") == "[EMAIL_1]"


def test_keyboard_focus_scrolls_offscreen_settings_control_into_view(window):
    window.reduce_motion.set(True)
    window.root.geometry("840x640")
    window.show_page("Settings")
    window.root.deiconify()
    pump(window, lambda: window.layout_timer is None)
    entry = next(
        item
        for item in descendants(window.pages["Settings"])
        if item.winfo_class() == "TEntry"
        and str(item.cget("textvariable")) == str(window.private)
    )
    window.root.focus_force()
    entry.focus_set()
    pump(window, lambda: window.root.focus_get() is entry)
    window.root.update()
    top = window.viewport.winfo_rooty()
    assert entry.winfo_rooty() >= top
    assert (
        entry.winfo_rooty() + entry.winfo_height()
        <= top + window.viewport.winfo_height()
    )
    assert window.viewport.yview()[0] > 0
    window.provider_choice.focus_set()
    pump(window, lambda: window.root.focus_get() is window.provider_choice)
    window.root.update()
    assert window.provider_choice.winfo_rooty() >= top


@pytest.mark.parametrize("close_with", ["shortcut", "escape", "menu"])
def test_diagnostics_is_readonly_and_closes_without_closing_controls(
    window, monkeypatch, close_with
):
    monkeypatch.setattr(window.controller, "diagnostics", lambda: '{"ready": true}')
    window.root.deiconify()
    window.root.focus_force()
    window._diagnostics()
    window._receive()
    pump(window, lambda: window.notice.get() == "Local diagnostics are ready.")
    dialog = next(
        item
        for item in window.root.winfo_children()
        if item.winfo_class() == "Toplevel"
    )
    output = next(item for item in descendants(dialog) if item.winfo_class() == "Text")
    window.root.update()
    assert dialog.focus_lastfor() is output
    # Activate the dialog independently of the desktop's window focus policy.
    output.focus_force()
    assert window.root.tk.call("tk::FocusOK", str(output)) == 1
    assert str(output.cget("state")) == "disabled"
    output.event_generate("<<SelectAll>>")
    assert output.get("sel.first", "sel.last").strip() == '{"ready": true}'
    if close_with == "menu":
        menu = window.root.nametowidget(window.root.cget("menu"))
        file_menu = window.root.nametowidget(menu.entrycget("File", "menu"))
        file_menu.invoke("Close window")
    else:
        modifier = "Command" if sys.platform == "darwin" else "Control"
        output.event_generate(
            f"<{modifier}-w>" if close_with == "shortcut" else "<Escape>"
        )
    pump(window, lambda: not dialog.winfo_exists())
    assert not window.closed
    assert window.root.winfo_exists()
    assert not window.controller.directory.exists()


def test_reduced_motion_toggle_cancels_running_animation_and_transition(window):
    release = threading.Event()
    window.show_page("Settings")
    window.submit(lambda: release.wait(3), "Working")
    try:
        assert window.animation is not None
        assert window.transition is not None
        window.reduce_motion.set(True)
        window._motion_changed()
        assert window.animation is None
        assert window.transition is None
        assert window.viewport.coords(window.content_window) == [0.0, 0.0]
        assert float(window.loader.itemcget(window.arc, "extent")) > 0
        window.reduce_motion.set(False)
        window._motion_changed()
        assert window.animation is not None
    finally:
        release.set()


def test_audio_picker_failure_and_cancel_preserve_input(window, monkeypatch):
    def fail(_):
        raise SettingsError("Choose a supported local audio file.")

    monkeypatch.setattr(window.filedialog, "askopenfilename", lambda **_: "")
    monkeypatch.setattr(window.controller, "import_audio", fail)
    answer(window, monkeypatch, True)
    window.source.insert("1.0", "unfinished input")
    window._set_output("current output")
    window._import_audio()
    assert not window.pending
    assert window.output.get("1.0", "end-1c") == "current output"
    monkeypatch.setattr(window.filedialog, "askopenfilename", lambda **_: "/voice.wav")
    window._import_audio()
    window._receive()
    pump(window, lambda: not window.pending)
    assert window.source.get("1.0", "end-1c") == "unfinished input"
    assert window.output.get("1.0", "end-1c") == ""
    assert window.notice.get() == "Choose a supported local audio file."
