"""Exercise the shipped QML on an isolated software display, without devices."""

import pytest
from PySide6.QtCore import QCoreApplication, QEvent, QUrl
from PySide6.QtGui import QGuiApplication
from PySide6.QtQuick import QQuickView
from PySide6.QtQuickControls2 import QQuickStyle
from PySide6.QtTest import QTest

from ambient.desktop.app import UI


@pytest.fixture(scope="module")
def desktop():
    with pytest.MonkeyPatch.context() as env:
        for key in ("DISPLAY", "WAYLAND_DISPLAY", "I3SOCK", "QT_SCREEN_SCALE_FACTORS"):
            env.delenv(key, raising=False)
        env.setenv("QT_QPA_PLATFORM", "offscreen")
        env.setenv("QT_QUICK_BACKEND", "software")
        env.setenv("QT_SCALE_FACTOR", "1")
        QQuickStyle.setStyle("Basic")
        app = QGuiApplication(["ambient-tests"])
        yield app
        QCoreApplication.sendPostedEvents(None, QEvent.DeferredDelete)


def test_gaze_ring_distinguishes_readiness_by_shape_and_leaves_center_clear(desktop):
    view = QQuickView()
    view.setColor("black")
    view.setSource(QUrl.fromLocalFile(str(UI / "GazeRing.qml")))
    view.show()
    try:
        ring = view.rootObject()
        for settled in (False, True, False):
            ring.setProperty("settled", settled)
            QTest.qWait(70)
            image = view.grabWindow()
            assert image.width() == image.height() == 38

            def bright(x, y, image=image):
                return image.pixelColor(x, y).lightness() > 100

            # The diagonal strokes remain. Gaps at the cardinal directions
            # close only on readiness, independent of the hue of the stroke.
            assert bright(29, 29)
            assert bright(19, 4) is settled
            assert bright(33, 19) is settled
            assert image.pixelColor(19, 19).name() == "#000000"
    finally:
        view.close()
