"""Native application entry point. Import Qt only when starting the desktop."""

import os
from pathlib import Path

from PySide6.QtCore import QCoreApplication, QEvent, QUrl
from PySide6.QtGui import QGuiApplication, QIcon
from PySide6.QtQml import QQmlApplicationEngine
from PySide6.QtQuickControls2 import QQuickStyle

from .bridge import Bridge
from .controls import ControlSocket
from .displays import Images

UI = Path(__file__).resolve().parent.parent / "ui"


def launch(path, profile, *, compact=False):
    if not any(
        os.environ.get(k) for k in ("DISPLAY", "WAYLAND_DISPLAY", "QT_QPA_PLATFORM")
    ):
        raise RuntimeError(
            "Open Ambient in a graphical session. Use ambient --help for terminal commands."
        )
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
    bridge.compact = compact and not bridge.settings_error
    try:
        controls = ControlSocket(bridge.control)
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
