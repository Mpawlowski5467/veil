"""Shared tray artwork and opt-in native macOS rendering checks."""

import os
import subprocess
import sys
import textwrap
import threading
import time
from types import SimpleNamespace

import pytest

from veil import cli, desktop, service
from veil.gateway.config import SettingsError
from veil.tray_icon import create_tray_icon


@pytest.mark.parametrize("platform", ["win32", "linux"])
def test_system_tray_uses_transparent_teal_app_artwork(monkeypatch, platform):
    pytest.importorskip("PIL.Image")
    monkeypatch.setattr("veil.tray_icon.sys.platform", platform)
    backend = SimpleNamespace(
        Icon=lambda name, image, title, menu: SimpleNamespace(
            name=name, image=image, title=title, menu=menu
        )
    )
    menu = object()
    icon = create_tray_icon(backend, "Veil · ready", menu)
    assert icon.name == "veil"
    assert icon.title == "Veil · ready"
    assert icon.menu is menu
    assert icon.image.mode == "RGBA"
    assert icon.image.getpixel((0, 0))[3] == 0
    red, green, blue, alpha = icon.image.getpixel((64, 12))
    assert green > red
    assert green > blue
    assert alpha > 240


@pytest.mark.skipif(
    sys.platform != "darwin" or os.environ.get("VEIL_NATIVE_UI") != "1",
    reason="set VEIL_NATIVE_UI=1 on a macOS desktop for native menu-bar checks",
)
def test_mac_template_preserves_retina_backing_and_native_size():
    # Cocoa and Tk each own their NSApplication initialization. As in production,
    # run the tray in its own process so desktop tests can still initialize Tk.
    result = subprocess.run(
        [
            sys.executable,
            "-c",
            textwrap.dedent("""\
                import pystray
                from veil.tray_icon import create_tray_icon

                icon = create_tray_icon(pystray, "Veil · ready", None)
                try:
                    icon._assert_image()
                    native = icon._icon_image
                    assert native.isTemplate()
                    assert native.size().width == icon._status_bar.thickness()
                    assert native.size().height == icon._status_bar.thickness()
                    assert native.representations()[0].pixelsWide() == 128
                    assert icon._status_item.button().image() is native
                    icon._assert_image()
                    assert icon._icon_image is native
                finally:
                    icon._status_bar.removeStatusItem_(icon._status_item)
                """),
        ],
        capture_output=True,
        text=True,
        timeout=15,
        check=False,
    )
    assert result.returncode == 0, result.stderr


def wait_for(condition):
    deadline = time.monotonic() + 10
    while not condition():
        assert time.monotonic() < deadline, "the menu did not reach the expected state"
        time.sleep(0.01)


@pytest.fixture
def tray(monkeypatch, tmp_path):
    """Run the real menu logic against a stand-in icon and gateway."""
    gateway = SimpleNamespace(state="stopped", polls=0, error=None)

    class Icon:
        def __init__(self, title, menu):
            self.title, self.menu, self.rebuilt = title, menu, 0
            self.visible = False

        def update_menu(self):
            self.rebuilt += 1

        def run(self, setup):
            thread = threading.Thread(target=setup, args=(self,))
            thread.start()
            try:
                gateway.drive(self)
            finally:
                self.click("Quit menu (gateway stays running)")
                thread.join(10)
            assert not thread.is_alive()

        def stop(self):
            pass

        def click(self, name):
            next(item for item in self.menu if item and item[0] == name)[1]()

        def polled(self):
            """Wait until two more polls have finished."""
            seen = gateway.polls
            wait_for(lambda: gateway.polls >= seen + 2)

    def status(directory):
        gateway.polls += 1
        return {"state": gateway.state}

    def operate(controller, operation):
        if gateway.error:
            raise SettingsError(gateway.error)
        gateway.state = {"start": "running", "stop": "stopped"}[operation]

    backend = SimpleNamespace(
        Menu=type("Menu", (tuple,), {"__new__": lambda cls, *i: tuple(i)}),
        MenuItem=lambda text, action, **_: (text, action),
    )
    backend.Menu.SEPARATOR = None
    monkeypatch.setitem(sys.modules, "pystray", backend)
    monkeypatch.setitem(sys.modules, "PIL.Image", SimpleNamespace())
    monkeypatch.setattr("veil.tray_icon.on_main_thread", lambda work: work())
    monkeypatch.setattr(
        "veil.tray_icon.create_tray_icon", lambda _, title, menu: Icon(title, menu)
    )
    monkeypatch.setattr(service, "service_status", status)
    monkeypatch.setattr(desktop.DesktopController, "gateway", operate)
    monkeypatch.setattr(desktop, "_POLL_SECONDS", 0.02)

    def run(drive):
        gateway.drive = drive
        assert desktop.run_tray(tmp_path) == 0

    return gateway, run


FAILED = "Veil · action failed; open controls"


def test_menu_keeps_an_error_until_an_action_succeeds(tray, monkeypatch):
    gateway, run = tray
    opened = []
    monkeypatch.setattr(desktop._Controls, "open", lambda _: opened.append(True))

    def drive(icon):
        wait_for(lambda: icon.title == "Veil · stopped")
        assert icon.visible
        gateway.error = "The port is already in use."
        icon.click("Start gateway")
        wait_for(lambda: icon.title == FAILED)
        icon.polled()
        assert icon.title == FAILED
        # Looking at the controls does not fix the gateway.
        icon.click("Open Veil controls")
        wait_for(lambda: bool(opened))
        icon.polled()
        assert icon.title == FAILED
        gateway.error = None
        icon.click("Stop gateway")
        wait_for(lambda: icon.title == "Veil · stopped")

    run(drive)


def test_menu_drops_an_error_once_the_gateway_changes(tray):
    gateway, run = tray

    def drive(icon):
        gateway.error = "The port is already in use."
        icon.click("Start gateway")
        wait_for(lambda: icon.title == FAILED)
        gateway.state = "running"  # Started from the controls window.
        wait_for(lambda: icon.title == "Veil · running")

    run(drive)


def test_menu_is_rebuilt_only_when_its_text_changes(tray):
    gateway, run = tray

    def drive(icon):
        wait_for(lambda: icon.title == "Veil · stopped")
        rebuilt = icon.rebuilt
        icon.polled()
        assert icon.rebuilt == rebuilt
        gateway.state = "running"
        wait_for(lambda: icon.title == "Veil · running")
        icon.polled()
        assert icon.rebuilt == rebuilt + 1

    run(drive)


def test_controls_reuse_one_window_until_it_closes():
    controls = desktop._Controls(
        [sys.executable, "-I", "-c", "import os\nwhile os.read(0, 1) != b'q': pass"]
    )
    controls.open()
    first = controls._process
    try:
        controls.open()
        controls.open()
        assert controls._process is first
        assert first.poll() is None
        first.stdin.write(b"q")
        first.wait(10)
        controls.open()
        assert controls._process is not first
    finally:
        for process in {first, controls._process}:
            process.kill()
            process.wait(10)
            process.stdin.close()


def test_tray_option_is_internal(monkeypatch, tmp_path, capsys):
    calls = []
    monkeypatch.setattr(
        desktop, "run_desktop", lambda *a, **k: calls.append(k["from_tray"]) or 0
    )
    assert cli.main(["--data-dir", str(tmp_path), "desktop"]) == 0
    assert cli.main(["--data-dir", str(tmp_path), "desktop", "--from-tray"]) == 0
    assert calls == [False, True]
    with pytest.raises(SystemExit):
        cli.main(["desktop", "--help"])
    assert "from-tray" not in capsys.readouterr().out


@pytest.mark.skipif(
    sys.platform != "darwin" or os.environ.get("VEIL_NATIVE_UI") != "1",
    reason="set VEIL_NATIVE_UI=1 on a macOS desktop for native menu-bar checks",
)
def test_mac_icon_changes_only_on_the_main_thread(tmp_path):
    result = subprocess.run(
        [
            sys.executable,
            "-c",
            textwrap.dedent("""\
                import itertools
                import sys
                import threading
                from pathlib import Path

                import pystray

                from veil import desktop, service, tray_icon

                calls = []
                states = itertools.cycle(["running", "stopped"])
                create = tray_icon.create_tray_icon

                def watched(*arguments):
                    icon = create(*arguments)
                    for name in ("_show", "_update_title", "_update_menu"):
                        def record(*a, name=name, original=getattr(icon, name)):
                            main = threading.current_thread() is threading.main_thread()
                            calls.append((name, main))
                            original(*a)
                            if len(calls) == 12:
                                icon.stop()
                        setattr(icon, name, record)
                    return icon

                tray_icon.create_tray_icon = watched
                service.service_status = lambda _: {"state": next(states)}
                desktop._POLL_SECONDS = 0.05
                desktop.run_tray(Path(sys.argv[1]))
                assert {name for name, _ in calls} == {
                    "_show", "_update_title", "_update_menu"
                }
                assert all(main for _, main in calls), calls
                """),
            str(tmp_path),
        ],
        capture_output=True,
        text=True,
        timeout=30,
        check=False,
    )
    assert result.returncode == 0, result.stderr
