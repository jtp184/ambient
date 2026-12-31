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
    assert d.window.flags() & Qt.FramelessWindowHint
    item(d.window, "panelMove")
    item(d.window, "closePanel")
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
    path, saved = preview_map(d.prefs, d.screens, [])
    assert path == d.map_path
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


def test_dock_corrects_i3_offset_on_each_restore(workspace):
    d = workspace
    d.i3 = True
    origin = QPoint(227, 144)
    d.window.setPosition(origin)
    QTest.qWait(40)
    for _ in range(2):
        d.action("hide")
        assert not d.window.isVisible()
        # Simulate i3 applying its decoration offset when mapping a dialog.
        d.window.setPosition(origin + QPoint(2, 20))
        d.action("show")
        QTest.qWait(50)
        assert d.window.isVisible() and d.window.position() == origin


def test_ring_moves_between_camera_frames_without_feeding_back_into_targets(
    workspace, monkeypatch
):
    d = workspace
    screen = mock_calibration(d)
    d.navigate.emit("Workspace")
    now = 5000
    monkeypatch.setattr(bridge, "now_ms", lambda: now)
    monkeypatch.setattr(d.model.__class__, "in_range", lambda self, xy: True)
    monkeypatch.setattr(d.model.__class__, "estimate", lambda self, xy: xy)
    d.ignore_until = 0
    for x in (120, 120, 120, 120, 120, 580, 580):
        d.frame(now, (x, 320), "", None)
        d.refresh_live()
        now += 50
    assert d.live["x"] == 580 and not d.live["ready"]
    history = list(d.session.history)
    window = overlay("marker")
    ring = item(d.window, "mapReticle-" + screen.name)
    start = d.live["marker"]["x"]
    map_start = ring.x()
    now -= 34
    d.refresh_live()
    moving = d.live["marker"]["x"]
    assert 120 < start < moving < 580
    assert window.x() == moving - window.width() // 2
    assert ring.x() > map_start
    assert 0.2 < ring.opacity() < 0.4
    assert ring.opacity() == item(window, "desktopReticle").opacity()
    assert d.live["x"] == 580 and not d.session.point(now)
    assert list(d.session.history) == history
    d.frame(now, None, "Blink", None)
    d.refresh_live()
    assert d.live["marker"]["status"] == "lost"
    assert d.live["marker"]["x"] == moving
    assert ring.opacity() == 1
    now += 50
    d.frame(now, (360, 240), "", None)
    d.refresh_live()
    assert d.live["marker"]["x"] == 360
    assert not d.live["ready"]


def test_offline_scores_and_removal_use_the_saved_stream_without_enabling_actions(
    workspace,
):
    from ambient.desktop.preferences import calibration_path, preview_path

    d = workspace
    mock_calibration(d)
    d.timer.stop()
    saved = d.map_path
    alternate = calibration_path(d.prefs.path, d.screens, ("other", 1280, 720, "wide"))
    store_map(alternate, d.model)
    d.stop()
    # Simulate a fresh launch with the last camera unplugged. Its delivered
    # resolution differed from the requested resolution.
    d.map_path = d.model = None
    d.load_preview()
    d.stateChanged.emit()
    QTest.qWait(40)
    assert d.idle_path == saved and not d.can_request and not d.tracker
    assert d.state["accuracy"] == d.state["idleAccuracy"]
    assert d.state["accuracy"][0]["hits"] == 5
    assert item(d.window, "savedGazeTitle").property("text") == "Saved gaze accuracy"
    for name in (
        "gazeIntro",
        "beginCalibration",
        "newCalibration",
        "checkMap",
        "recenter",
    ):
        with pytest.raises(AssertionError):
            item(d.window, name)
    item(d.window, "gazeScores")
    item(d.window, "desktop.smoothing_ms")
    remove = item(d.window, "removeMap")
    peers = {b.objectName(): b for b in remove.parentItem().childItems()}
    assert peers.keys() >= {"checkMap", "recenter", "removeMap"}
    assert all(
        peers[key].isVisible() and not peers[key].isEnabled()
        for key in ("checkMap", "recenter")
    )
    click_control(d, "removeMap")
    click_control(d, "keepMap")
    assert saved.is_file()
    click_control(d, "removeMap")
    # A newly discovered device can change the displayed map. Never apply
    # a pending delete to another camera even when its scores are identical.
    preview_path(d.prefs, d.screens).write_text(alternate.stem)
    d.load_preview()
    d.stateChanged.emit()
    assert d.idle_path == alternate
    with pytest.raises(AssertionError):
        item(d.window, "deleteMap")
    preview_path(d.prefs, d.screens).write_text(saved.stem)
    d.load_preview()
    d.stateChanged.emit()
    click_control(d, "removeMap")
    click_control(d, "deleteMap")
    assert not saved.exists() and alternate.is_file()
    assert not preview_path(d.prefs, d.screens).exists() and not d.state["accuracy"]
    assert not d.devices.active and not d.can_request
    assert item(d.window, "gazeIntro").property("heading") == "Calibrate Gaze"
    for name in (
        "savedGazeTitle",
        "desktop.smoothing_ms",
        "newCalibration",
        "removeMap",
    ):
        with pytest.raises(AssertionError):
            item(d.window, name)


def test_new_calibration_preserves_the_previous_map_through_cancel(workspace):
    d = workspace
    mock_calibration(d)
    d.timer.stop()
    before = d.map_path.read_bytes()
    original = d.model
    assert item(d.window, "newCalibration").property("text") == "New Calibration"
    click_control(d, "newCalibration")
    assert d.guide and not d.guide.previous and not d.tracker
    d.action("cancel")
    QTest.qWait(40)
    assert d.model is original and d.tracker.model is original
    assert d.map_path.read_bytes() == before
    for name in ("newCalibration", "checkMap", "recenter", "removeMap", "markerMode"):
        item(d.window, name)
