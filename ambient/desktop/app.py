"""Native application entry point. Import Qt only when starting the desktop."""

import ctypes
import os
from pathlib import Path

from PySide6.QtCore import QCoreApplication, QEvent, QUrl
from PySide6.QtGui import QGuiApplication, QIcon
from PySide6.QtQml import QQmlApplicationEngine
from PySide6.QtQuickControls2 import QQuickStyle

from ..diagnostics import desktop_session, xcb_problem
from .bridge import Bridge
from .controls import ControlSocket
from .displays import Images

UI = Path(__file__).resolve().parent.parent / "ui"


def check_x11():
    """Report missing libraries and stale X connections before Qt aborts."""
    if problem := xcb_problem():
        raise RuntimeError(f"{problem} Run ambient doctor for details.")
    xcb = ctypes.CDLL("libxcb.so.1")
    xcb.xcb_connect.argtypes = (ctypes.c_char_p, ctypes.c_void_p)
    xcb.xcb_connect.restype = ctypes.c_void_p
    xcb.xcb_connection_has_error.argtypes = (ctypes.c_void_p,)
    xcb.xcb_disconnect.argtypes = (ctypes.c_void_p,)
    xcb.xcb_disconnect.restype = None
    connection = xcb.xcb_connect(None, None)
    try:
        if not connection or xcb.xcb_connection_has_error(connection):
            raise RuntimeError(
                "Cannot connect to X11. Start Ambient from the desktop session "
                "and check DISPLAY and XAUTHORITY."
            )
    finally:
        if connection:
            xcb.xcb_disconnect(connection)


def launch(path, profile, *, compact=False):
    if not any(
        os.environ.get(k) for k in ("DISPLAY", "WAYLAND_DISPLAY", "QT_QPA_PLATFORM")
    ):
        raise RuntimeError(
            "Open Ambient in a graphical session. Use ambient --help for terminal commands."
        )
    backend = os.getenv("QT_QPA_PLATFORM", "").split(":")[0]
    if backend == "xcb" or (not backend and desktop_session() == "x11"):
        check_x11()
    QQuickStyle.setStyle("Basic")
    app = QGuiApplication(["ambient"])
    app.setQuitOnLastWindowClosed(False)
    app.setApplicationName("Ambient")
    app.setDesktopFileName("ambient")
    app.setWindowIcon(QIcon(str(UI / "ambient.svg")))
    engine = QQmlApplicationEngine()
    images = Images()
    engine.addImageProvider("session", images)
    bridge = Bridge(path, profile, images)
    bridge.compact = compact and not (bridge.settings_error or bridge.setup_pending)
    try:
        controls = ControlSocket(bridge.control, compact=compact)
    except FileExistsError:
        return 0
    try:
        engine.rootContext().setContextProperty("desk", bridge)
        engine.load(QUrl.fromLocalFile(str(UI / "Main.qml")))
        if not engine.rootObjects():
            raise RuntimeError("Could not load the Ambient desktop interface.")
        bridge.window = engine.rootObjects()[0]
        return app.exec()
    finally:
        controls.close()
        bridge.shutdown()
        engine.deleteLater()
        QCoreApplication.sendPostedEvents(None, QEvent.DeferredDelete)
