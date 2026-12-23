"""Local installation checks. Never open a camera, mic, player or model runtime."""

import ctypes
import importlib.util
import os
import platform
import shutil
from importlib import metadata
from pathlib import Path

from . import models
from .config import STARTER, Config, locate


def version():
    try:
        return metadata.version("ambient-local")
    except metadata.PackageNotFoundError:
        return "source checkout"


def desktop_session():
    """An XWayland connection does not provide desktop-wide gaze control."""
    session = os.getenv("XDG_SESSION_TYPE", "").lower()
    if session == "wayland" or (session != "x11" and os.getenv("WAYLAND_DISPLAY")):
        return "wayland"
    return "x11" if os.getenv("DISPLAY") else "headless"


def xcb_problem():
    """Check Qt's actual plugin dependencies before Qt can abort on load."""
    spec = importlib.util.find_spec("PySide6")
    if not spec or not spec.origin:
        return "Install Ambient with PySide6 Essentials."
    plugin = Path(spec.origin).parent / "Qt/plugins/platforms/libqxcb.so"
    if not plugin.is_file():
        return "Qt's xcb plugin is missing. Reinstall PySide6 Essentials."
    try:
        ctypes.CDLL(str(plugin))
    except OSError as exc:
        return f"Check the Qt XCB runtime libraries ({exc})."
    return ""


def portaudio_available():
    try:
        ctypes.CDLL("libportaudio.so.2")
    except OSError:
        return False
    return True


def i3_available():
    from .desktop.actuation import i3

    try:
        return bool(i3("get_version"))
    except (OSError, RuntimeError, ValueError):
        return False


def doctor(config=None, profile=None):
    from .desktop.workers import cameras

    path = locate(config)
    root = models.directory()
    groups, problems = models.inventory(root)
    devices = cameras()
    readable = [d["path"] for d in devices if os.access(d["path"], os.R_OK)]
    configured = "defaults"
    camera = "auto"
    level = None
    try:
        text = STARTER
        if path.exists():
            text = path.read_text(encoding="utf-8")
            configured = "valid"
        router, _ = Config(text).select(profile)
        level = router.level
        camera = router.settings.desktop.camera
    except (OSError, ValueError, TypeError):
        configured = "invalid"
    session = desktop_session()
    i3_msg = bool(shutil.which("i3-msg"))
    return {
        "version": version(),
        "python": platform.python_version(),
        "session": session,
        "qt_problem": xcb_problem(),
        "config": str(path),
        "settings": configured,
        "level": level,
        "model_directory": str(root),
        "models": groups,
        "model_problems": problems,
        "camera": readable,
        "camera_nodes": len(devices),
        "selected_camera": any(
            d["path"] in readable and camera in ("auto", d["id"], d["path"])
            for d in devices
        ),
        "capture_nodes": [
            str(p) for p in Path("/dev/snd").glob("pcm*c") if os.access(p, os.R_OK)
        ],
        "uinput": os.access("/dev/uinput", os.W_OK),
        "i3_socket": bool(
            os.getenv("I3SOCK") and Path(os.environ["I3SOCK"]).is_socket()
        ),
        "i3_msg": i3_msg,
        "i3_running": session == "x11" and i3_msg and i3_available(),
        "portaudio": portaudio_available(),
        "audio_player": bool(shutil.which("paplay") or shutil.which("aplay")),
        "espeak_ng": bool(shutil.which("espeak-ng")),
        "playerctl": bool(shutil.which("playerctl")),
    }


def report(checks):
    yield f"Ambient {checks['version']}  ·  Python {checks['python']}"
    yield "Local checks only. Camera and microphone were left closed."
    yield ""
    if checks["settings"] == "invalid":
        yield f"Settings    Check the file and profile with ambient config check ({checks['config']})."
    elif checks["settings"] == "defaults":
        yield "Settings    Using defaults. The first edit creates your file."
    else:
        yield "Settings    Valid"
    yield "Qt X11      " + (checks["qt_problem"] or "Plugin available")
    yield (
        "Desktop     "
        + {
            "x11": "X11 display configured",
            "wayland": "Wayland detected. Sign in to X11 for desktop control.",
            "headless": "No display. Start the app from a graphical session.",
        }[checks["session"]]
    )
    if checks["i3_running"]:
        yield "Windows     i3 is responding"
    elif checks["i3_msg"]:
        yield "Windows     Run i3 on X11 for window and workspace actions."
    else:
        yield "Windows     Install i3 with i3-msg for window and workspace actions."
    if checks["level"] in (0, 1):
        yield "Tracking    Choose Watching or Attentive in Settings → Tracking for gaze."
    if checks["selected_camera"]:
        yield "Camera      Readable video nodes found. Check the mirror in Calibration."
    elif not checks["camera_nodes"]:
        yield "Camera      Connect a V4L2 camera for gaze. Notes and whistle practice work without it."
    elif not checks["camera"]:
        yield "Camera      No readable video nodes. Check camera permissions."
    else:
        yield "Camera      Choose a connected camera in Settings → Devices."
    yield "Microphone  " + (
        "PortAudio available. Refresh inputs in Settings → Devices."
        if checks["portaudio"]
        else "Install PortAudio for voice, dictation and whistles."
    )
    yield "Read aloud  " + (
        "System voice and player available"
        if checks["espeak_ng"] and checks["audio_player"]
        else "Install eSpeak NG and either paplay or aplay."
    )
    yield "Media       " + (
        "playerctl available"
        if checks["playerctl"]
        else "Install playerctl for play and pause."
    )
    yield ""
    yield f"Models in {checks['model_directory']}"
    for group, status in checks["models"].items():
        label = (
            group.capitalize()
            if group == "gaze"
            else f"{group.capitalize()} (optional)"
        )
        if status == "ready":
            hint = "Verified"
        elif status == "missing":
            hint = f"Missing · ambient models get {group}"
        else:
            hint = f"{status.capitalize()} · ambient models check {group}"
        yield f"{label:<20}{hint}"
