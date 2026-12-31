"""Only tests using the desktop fixtures need Qt and an isolated display."""

import pytest


@pytest.fixture
def desktop(monkeypatch, qt_app):
    isolate_display(monkeypatch)
    return qt_app


def isolate_display(env):
    for key in ("DISPLAY", "WAYLAND_DISPLAY", "I3SOCK", "QT_SCREEN_SCALE_FACTORS"):
        env.delenv(key, raising=False)
    env.setenv("QT_QPA_PLATFORM", "offscreen")
    env.setenv("QT_QUICK_BACKEND", "software")
    env.setenv("QT_SCALE_FACTOR", "1")


@pytest.fixture(scope="session")
def qt_app():
    from PySide6.QtCore import QCoreApplication, QEvent
    from PySide6.QtGui import QGuiApplication
    from PySide6.QtQuickControls2 import QQuickStyle

    with pytest.MonkeyPatch.context() as env:
        isolate_display(env)
        QQuickStyle.setStyle("Basic")
        app = QGuiApplication(["ambient-tests"])
    yield app
    QCoreApplication.sendPostedEvents(None, QEvent.DeferredDelete)


@pytest.fixture
def workspace(desktop, tmp_path, monkeypatch, request):
    from PySide6.QtCore import QCoreApplication, QEvent, QUrl
    from PySide6.QtQml import QQmlApplicationEngine
    from PySide6.QtTest import QTest

    from ambient.desktop import workers
    from ambient.desktop.app import UI, Bridge, Images

    monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path))
    monkeypatch.setenv("AMBIENT_MODELS", str(tmp_path / "models"))
    monkeypatch.setattr(workers, "cameras", list)
    engine = QQmlApplicationEngine()
    images = Images()
    engine.addImageProvider("session", images)
    bridge = Bridge(tmp_path / "prefs.toml", None, images)
    # Device-free journeys never play on the developer's speakers. Audio
    # tests select an explicit stub player or a private recording sink.
    bridge.playback.player = None
    # Most journeys start after onboarding. Exercise first launch separately.
    if getattr(request, "param", None) != "first-visit":
        bridge.setup_pending = False
    bridge.timer.stop()
    engine.rootContext().setContextProperty("desk", bridge)
    engine.load(QUrl.fromLocalFile(str(UI / "Main.qml")))
    (bridge.window,) = engine.rootObjects()
    # The offscreen plugin's virtual desktop is an 800 px square. Use a
    # typical expanded panel for journeys that don't specify their own size.
    bridge.window.resize(800, 748)
    try:
        QTest.qWait(40)
        yield bridge
    finally:
        bridge.shutdown()
        engine.deleteLater()
        QCoreApplication.sendPostedEvents(None, QEvent.DeferredDelete)
        bridge.deleteLater()
        QCoreApplication.sendPostedEvents(None, QEvent.DeferredDelete)
