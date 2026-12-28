"""Drive the actual QML with synthetic inputs shared by GUI tests."""

from PySide6.QtGui import QGuiApplication
from PySide6.QtTest import QTest


def mock_calibration(bridge):
    from ambient.desktop.mapping import Fixation, GazeMap
    from ambient.desktop.preferences import calibration_path, store_map
    from ambient.desktop.tracking import CHECKS, NINE

    (screen,) = bridge.screens

    def fixations(positions):
        return [
            Fixation(screen, u, v, (u * 20, v * 20, u * 0.2, v * 0.2, *([0.1] * 9)))
            for u, v in positions
        ]

    model = GazeMap.fit(fixations(NINE)).validate(fixations(CHECKS))
    camera = ("example camera", 1280, 720, "wide")
    path = calibration_path(bridge.prefs.path, bridge.screens, camera)
    store_map(path, model)
    bridge.devices.camera = camera
    bridge.handle("camera", camera)
    bridge.navigate.emit("Calibration")
    bridge.refresh_live()
    QTest.qWait(40)
    return screen


def item(window, name):
    def find(obj):
        if obj.objectName() == name:
            return obj
        for child in obj.childItems():
            if match := find(child):
                return match

    obj = find(window.contentItem())
    assert obj and obj.isVisible() and obj.isEnabled(), name
    return obj


class StubWorker:
    def __init__(self, *events):
        self.messages = []
        self.events_to_send = list(events)
        self.closed = False

    def events(self, timeout):
        while self.events_to_send:
            yield self.events_to_send.pop(0)

    def send(self, message):
        self.messages.append(message)

    def close(self):
        self.closed = True


def fake_mic(desk, monkeypatch):
    from ambient.desktop import workers
    from ambient.desktop.whistles import demonstrate

    def microphone(target, root, settings, mode, deadline):
        assert target is workers.mic
        worker = StubWorker(("microphone", "Example mic"))
        if mode == "practice":
            assert deadline
            worker.events_to_send.append(
                ("whistle_test", demonstrate("up-down", settings.whistle))
            )
        return worker

    monkeypatch.setattr(workers, "Worker", microphone)


def feed_hands(desk, stamp, hands):
    payload = (stamp, hands)
    if desk.hands.testing:
        picture = (16, 9, bytes(16 * 9 * 3))
        payload += (picture, desk.hands.preview_serial)
    desk.handle("hand", payload)


def click_control(desk, name):
    from PySide6.QtCore import Qt

    control = item(desk.window, name)
    position = control.mapToScene(control.boundingRect().center()).toPoint()
    QTest.mouseClick(desk.window, Qt.LeftButton, Qt.NoModifier, position)
    QTest.qWait(40)


def overlay(name):
    return next(w for w in QGuiApplication.topLevelWindows() if w.objectName() == name)
