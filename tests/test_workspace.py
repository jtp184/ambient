"""Panel placement, saved check locations and live reticle transitions."""

from dataclasses import replace

import pytest
from PySide6.QtCore import QPoint, Qt
from PySide6.QtTest import QTest

from ambient.desktop import bridge, displays, workers
from ambient.desktop.mapping import Screen
from ambient.desktop.preferences import preview_map, store_map
from tests.qt_helpers import StubWorker, click_control, item, mock_calibration, overlay
from tests.test_desktop import POINT


def test_panel_starts_on_focused_i3_output_or_pointer(desktop, monkeypatch):
    left = Screen("left", -1080, -420, 1080, 1920)
    right = Screen("right", 0, 0, 3440, 1440)
    monkeypatch.setattr(displays, "i3", lambda _: [{"focused": True, "output": "left"}])
    monkeypatch.setattr(displays.QCursor, "pos", lambda: QPoint(50, 50))
    assert displays.panel_geometry([left, right], True) == {
        "width": 540,
        "height": 960,
        "x": -810,
        "y": 60,
    }
    assert displays.panel_geometry([left, right], False) == {
        "width": 1720,
        "height": 720,
        "x": 860,
        "y": 360,
    }


def test_camera_action_lives_in_omnibar_even_away_from_workspace(
    workspace, monkeypatch
):
    d = workspace
    camera = {"id": "test", "path": "/dev/video0", "label": "Example"}
    monkeypatch.setattr(workers, "cameras", lambda: [camera])
    worker = StubWorker(("camera", "test", 1920, 1080, "center"))
    monkeypatch.setattr(workers, "Worker", lambda *_: worker)
    d.devices.models["gaze"] = "ready"
    d.detectCameras()
    assert d.window.flags() & Qt.Dialog
    for name in ("next", "nextDetail"):
        with pytest.raises(AssertionError):
            item(d.window, name)
    button = item(d.window, "cameraDock")
    assert button.property("text") == "Start camera"
    assert button.parentItem() == item(d.window, "hidePanel").parentItem()
    click_control(d, "navCommands")
    click_control(d, "cameraDock")
    d.pump()
    assert d.devices.camera and button.property("text") == "Stop camera"
    click_control(d, "cameraDock")
    assert worker.closed and not d.devices.camera


def test_idle_hover_shows_measured_checks_without_opening_camera(workspace):
    d = workspace
    screen = mock_calibration(d)
    d.navigate.emit("Workspace")
    d.stop()
    QTest.qWait(50)
    name = "savedMap-" + screen.name
    monitor = item(d.window, "monitor-" + screen.name)
    center = monitor.mapToScene(monitor.boundingRect().center()).toPoint()
    QTest.mouseMove(d.window, center)
    QTest.qWait(30)
    assert len(item(d.window, name).property("targets")) == 5
    assert "5/5" in item(d.window, "mapSummary").property("text")
    assert not d.can_request and not d.devices.active
    saved = preview_map(d.prefs, d.screens, [])
    assert saved.targets == d.model.targets
    d.model = None
    d.load_preview()
    d.stateChanged.emit()
    QTest.qWait(30)
    assert not d.state["calibrated"] and d.state["idleAccuracy"]
    assert not d.tracker and not d.can_request

    # Existing files supply aggregate scores only.
    store_map(d.map_path, replace(saved, targets={}))
    d.load_preview()
    d.stateChanged.emit()
    QTest.mouseMove(d.window, QPoint(10, 10))
    QTest.mouseMove(d.window, center)
    QTest.qWait(30)
    assert not item(d.window, name).property("targets")
    assert "5/5" in item(d.window, "mapSummary").property("text")
    d.edit("desktop.framing", "close")
    assert not d.state["idleAccuracy"]
    d.edit("desktop.framing", "center")
    assert d.state["idleAccuracy"]
    mock_calibration(d)
    d.navigate.emit("Workspace")
    QTest.mouseMove(d.window, center)
    QTest.qWait(40)
    with pytest.raises(AssertionError):
        item(d.window, name)
    d.action("forget")
    d.stop()
    assert not d.state["idleAccuracy"] and not preview_map(d.prefs, d.screens, [])


def test_marker_loss_is_visual_only_and_expires(workspace, monkeypatch):
    d = workspace
    screen = mock_calibration(d)
    now = 3000
    monkeypatch.setattr(bridge, "now_ms", lambda: now)
    d.navigate.emit("Workspace")
    marker = overlay("marker")
    for progress, expected in [(0, "aim"), (0.5, "hold"), (1, "hold")]:
        point = replace(POINT, ms=now, screen=screen, x=350, y=280, progress=progress)
        d.tracker.point = point
        d.session.observe(now, point)
        d.refresh_live()
        for w, name in [
            (marker, "desktopReticle"),
            (d.window, "mapReticle-" + screen.name),
        ]:
            dot = item(w, name)
            assert dot.property("status") == expected
            assert dot.property("progress") == progress
        assert d.live["ready"] == (progress == 1)
        now += 40
    d.frame(now, None, "Blink", None)
    d.refresh_live()
    assert not d.live["valid"] and not d.live["ready"] and not d.session.point(now)
    assert item(marker, "desktopReticle").property("status") == "lost"
    assert marker.x() == 331 and marker.y() == 261
    now += 400
    d.refresh_live()
    assert not marker.isVisible() and not d.live["marker"]


def test_dock_remembers_i3_position_before_window_loses_its_frame(
    workspace, monkeypatch
):
    d = workspace
    d.i3 = True
    origin = QPoint(227, 144)
    writes = []
    # i3 removes the title bar when the window is unmapped. The first
    # framePosition() query must happen while the title bar is present.
    monkeypatch.setattr(
        d.window,
        "framePosition",
        lambda: origin if d.window.isVisible() else origin + QPoint(2, 20),
    )
    monkeypatch.setattr(d.window, "setPosition", writes.append)
    for _ in range(2):
        d.action("hide")
        assert not d.window.isVisible()
        d.action("show")
        assert d.window.isVisible()
    assert writes == [origin, origin]
