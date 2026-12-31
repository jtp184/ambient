"""The alpha installer, device-free checks and recovery paths."""

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

from ambient import diagnostics, models
from ambient.desktop import launcher, workers


@pytest.fixture
def isolated(tmp_path, monkeypatch):
    for key in (
        "I3SOCK",
        "DISPLAY",
        "WAYLAND_DISPLAY",
        "XDG_SESSION_TYPE",
        "AMBIENT_CONFIG",
    ):
        monkeypatch.delenv(key, raising=False)
    for kind in ("DATA", "CONFIG", "CACHE"):
        monkeypatch.setenv(f"XDG_{kind}_HOME", str(tmp_path / kind))
    monkeypatch.setenv("AMBIENT_MODELS", str(tmp_path / "models"))
    return tmp_path


def test_doctor_offline_json_and_readable_report(isolated, monkeypatch):
    monkeypatch.setattr(workers, "cameras", list)
    monkeypatch.setattr(workers, "Worker", lambda *_: pytest.fail("worker started"))
    monkeypatch.setattr(
        models.urllib.request, "urlopen", lambda *_: pytest.fail("network")
    )
    info = diagnostics.doctor()
    assert info["session"] == "headless" and not info["i3_running"]
    assert info["settings"] == "defaults" and info["level"] == 2
    assert info["camera"] == [] and not info["selected_camera"]
    assert set(info["models"].values()) == {"missing"}
    assert not list(isolated.iterdir())
    assert "ambient models get gaze" in "\n".join(diagnostics.report(info))
    status = subprocess.run(
        [sys.executable, "-m", "ambient", "doctor", "--json"],
        capture_output=True,
        text=True,
        check=True,
        timeout=10,
    )
    parsed = json.loads(status.stdout)
    assert parsed["version"] and parsed["models"] == info["models"]
    assert not Path(parsed["config"]).exists()
    assert not models.directory().exists()


def test_doctor_does_not_echo_config_or_need_valid_settings(isolated, monkeypatch):
    path = isolated / "broken.toml"
    path.write_text('secret = "private test data"')
    root = models.directory()
    root.mkdir()
    damaged = root / "face.task"
    damaged.write_bytes(b"damaged")
    monkeypatch.setenv("WAYLAND_DISPLAY", "wayland-0")
    monkeypatch.setenv("DISPLAY", ":1")
    info = diagnostics.doctor(path)
    assert info["settings"] == "invalid" and info["level"] is None
    assert "private test data" not in json.dumps(info)
    assert info["session"] == "wayland" and info["models"]["gaze"] == "mismatch"
    output = "\n".join(diagnostics.report(info))
    assert "ambient config check" in output and "ambient models check gaze" in output
    assert damaged.read_bytes() == b"damaged"
    path.write_text("level = 2\n[profiles.no_camera]\nlevel = 0")
    assert diagnostics.doctor(path, "no_camera")["level"] == 0
    assert diagnostics.doctor(path, "other")["settings"] == "invalid"


def test_doctor_checks_real_i3_connection_and_saved_camera(isolated, monkeypatch):
    monkeypatch.setattr(
        workers, "cameras", lambda: [{"path": "/dev/video2", "id": "other"}]
    )
    monkeypatch.setattr(diagnostics.os, "access", lambda *_: True)
    monkeypatch.setattr(diagnostics.shutil, "which", lambda _: True)
    monkeypatch.setattr(diagnostics, "i3_available", lambda: True)
    monkeypatch.setenv("DISPLAY", ":99")
    path = isolated / "prefs.toml"
    path.write_text('[desktop]\ncamera="disconnected"')
    info = diagnostics.doctor(path)
    assert info["i3_running"] and not info["i3_socket"]
    assert info["camera"] and not info["selected_camera"]
    assert "connected camera" in "\n".join(diagnostics.report(info))
    assert diagnostics.doctor()["selected_camera"]


def test_missing_qt_dependency_is_actionable(monkeypatch):
    def fail(_):
        raise OSError("libxcb-cursor.so.0 missing")

    monkeypatch.setattr(diagnostics.ctypes, "CDLL", fail)
    assert "libxcb-cursor" in diagnostics.xcb_problem()
    assert not diagnostics.portaudio_available()


def test_unreadable_model_does_not_block_unrelated_groups(isolated, monkeypatch):
    original = models.state

    def state(path, meta):
        if path.name == "vad.onnx":
            raise PermissionError()
        return original(path, meta)

    monkeypatch.setattr(models, "state", state)
    groups, problems = models.inventory(models.directory())
    assert groups == {
        "voice": "unreadable",
        "gaze": "missing",
        "hands": "missing",
        "speech": "missing",
    }
    assert problems["voice"]["vad.onnx"] == "unreadable"


def test_interrupted_download_keeps_unrelated_files(isolated, monkeypatch):
    def interrupted(*args, **kwargs):
        raise models.urllib.error.URLError("offline")

    monkeypatch.setattr(models.urllib.request, "urlopen", interrupted)
    with pytest.raises(ValueError, match="retry"):
        models.verify(models.directory(), models.GROUPS["voice"], fetch=True)
    assert not models.directory().exists()


def test_menu_entry_is_owned_and_quotes_the_installed_path(isolated, monkeypatch):
    script = isolated / "tools with 50% $a" / "ambient"
    script.parent.mkdir()
    script.touch(mode=0o700)
    monkeypatch.setattr(sys, "argv", [str(script)])
    path = launcher.update()
    assert r'50%% \\$a/ambient" desktop' in path.read_text()
    assert launcher.update() == path
    launcher.update(remove=True)
    assert not path.exists()
    path.write_text("not managed")
    for remove in (False, True):
        with pytest.raises(ValueError, match="Another application"):
            launcher.update(remove=remove)
        assert path.read_text() == "not managed"


def test_installer_options_and_recovery(isolated, monkeypatch):
    # Never call the real package manager or install to a user's home.
    folder = isolated / "tool bin"
    folder.mkdir()
    monkeypatch.setenv("PATH", f"{folder}:{os.environ['PATH']}")
    monkeypatch.setenv("TEST_BIN", str(folder))
    (folder / "uv").write_text("""#!/bin/sh
case "$*" in
    'tool dir --bin') echo "$TEST_BIN";;
    'tool install '*) echo "installed" >> "$TEST_BIN/log";;
    *) exit 2;;
esac
""")
    (folder / "ambient").write_text("""#!/bin/sh
echo "$*" >> "$TEST_BIN/log"
if [ "$1" = models ]; then exit 1; fi
if [ "$*" = "config path" ]; then echo "$AMBIENT_CONFIG"; fi
""")
    for command in ("uv", "ambient"):
        (folder / command).chmod(0o700)
    script = Path(__file__).resolve().parents[1] / "install.sh"

    def run(*args):
        return subprocess.run(
            ["bash", str(script), *args],
            check=False,
            text=True,
            capture_output=True,
            cwd=isolated,
            timeout=10,
        )

    log = folder / "log"
    assert run("--help").returncode == 0 and run("--typo").returncode == 2
    assert not log.exists()
    assert run("--no-models", "--no-launcher").returncode == 0
    assert log.read_text().splitlines() == ["installed", "doctor"]
    log.unlink()
    assert run().returncode == 0
    assert log.read_text().splitlines() == ["installed", "launcher install", "doctor"]
    log.unlink()
    config = isolated / "custom settings.toml"
    monkeypatch.setenv("AMBIENT_CONFIG", str(config))
    config.touch()
    data = isolated / "DATA" / "ambient"
    marker = data / "setup-complete"
    legacy = data / "tour-complete"
    saved = data / "calibration" / "map.json"
    saved.parent.mkdir(parents=True)
    saved.touch()
    marker.touch()
    legacy.touch()
    cache = isolated / "CACHE" / "ambient"
    cache.mkdir(parents=True)
    flags = ("--no-models", "--no-launcher")
    assert run(*flags, "--clear-cache").returncode == 0
    assert not cache.exists() and marker.exists() and config.exists()
    cache.mkdir()
    assert run(*flags, "--clear-config").returncode == 0
    assert not config.exists() and not marker.exists() and not legacy.exists()
    assert saved.exists() and cache.exists()
    # Skipping setup alone does not create a preferences file.
    marker.touch()
    assert run(*flags, "--clear-config").returncode == 0
    assert not marker.exists() and saved.exists()
    log.unlink()
    result = run("--gaze-model")
    assert result.returncode == 1 and "models get gaze" in result.stderr
    assert log.read_text().splitlines() == [
        "installed",
        "launcher install",
        "models get gaze",
        "doctor",
    ]


def test_bad_display_reports_a_cli_error_before_qt_starts(isolated, monkeypatch):
    monkeypatch.setenv("DISPLAY", "invalid-display")
    monkeypatch.setenv("QT_QPA_PLATFORM", "xcb")
    result = subprocess.run(
        [sys.executable, "-m", "ambient", "desktop"],
        capture_output=True,
        text=True,
        check=False,
        timeout=8,
    )
    assert result.returncode == 2
    assert "X11" in result.stderr or "ambient doctor" in result.stderr
    assert "Traceback" not in result.stderr and not list(isolated.iterdir())
