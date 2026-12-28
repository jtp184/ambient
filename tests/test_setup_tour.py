"""Exercise the walkthrough with and without a functioning camera."""

from dataclasses import replace

import pytest
from PySide6.QtCore import Qt
from PySide6.QtTest import QTest

from ambient.desktop import actuation, bridge, workers
from tests.qt_helpers import StubWorker, click_control, item, mock_calibration
from tests.test_calibration import finish
from tests.test_desktop import POINT


def title(d):
    return item(d.window, "tourTitle").property("text")


def cue(d, name):
    # The highlighted control has to be reachable in the current viewport,
    # including when its page is taller than the floating panel.
    assert d.window.property("tourTarget") == name
    item(d.window, "cue-" + name)
    button = item(d.window, name)
    center = button.mapToScene(button.boundingRect().center())
    assert 0 < center.y() < d.window.height() - 40
    assert 0 < center.x() < d.window.width()


@pytest.mark.parametrize("workspace", ["first-visit"], indirect=True)
def test_demo_works_with_inputs_off_and_cannot_approve_an_action(
    workspace, monkeypatch
):
    d = workspace
    d.window.resize(683, 384)
    d.window.requestActivate()
    QTest.qWait(40)
    monkeypatch.setattr(workers, "Worker", lambda *_: pytest.fail("opened input"))
    monkeypatch.setattr(actuation, "execute", lambda *_: pytest.fail("executed"))
    d.session.warp = lambda *_: pytest.fail("moved pointer")
    assert item(d.window, "nextTour").property("text") == "Try demo"
    click_control(d, "nextTour")
    demo = item(d.window, "tourDemo")
    click_control(d, "demoPoint")
    assert demo.property("aiming")
    QTest.keyClick(d.window, Qt.Key_Return)
    assert not demo.property("confirming")
    QTest.keyClick(d.window, Qt.Key_Escape)
    assert demo.property("phase") == "cancelled"
    assert title(d) == "Move cancelled"
    assert d.window.property("touring")
    click_control(d, "demoPoint")
    QTest.qWait(1650)
    assert demo.property("ready")
    assert item(d.window, "demoReticle").property("progress") == 1
    QTest.keyClick(d.window, Qt.Key_Return)
    assert demo.property("confirming") and not d.session.pending
    assert "confirm" in title(d)
    QTest.keyClick(d.window, Qt.Key_Return)
    assert demo.property("done")
    assert title(d) == "Demo complete"
    assert not d.window.property("demoPending")
    assert not d.devices.active and not d.session.enabled and not d.prefs.path.exists()
    click_control(d, "nextTour")
    assert not demo.property("playing") and not demo.property("done")
    assert "Get gaze model" in item(d.window, "tourDetail").property("text")
    cue(d, "align")
    d.devices.models["gaze"] = "ready"
    d.stateChanged.emit()
    assert "Connect" in title(d)
    click_control(d, "nextTour")
    cue(d, "rehearse")
    click_control(d, "rehearse")
    assert d.window.property("guided") and d.window.property("calibrationIndex") == 0
    click_control(d, "skipTour")
    click_control(d, "navWorkspace")
    click_control(d, "workspaceTour")
    assert title(d) == "Welcome to Ambient"
    assert not d.devices.active and not d.prefs.path.exists()


@pytest.mark.parametrize("workspace", ["first-visit"], indirect=True)
def test_tour_follows_real_camera_review_save_and_practice(workspace, monkeypatch):
    d = workspace
    d.window.resize(960, 540)
    now = 20000
    monkeypatch.setattr(bridge, "now_ms", lambda: now)
    monkeypatch.setattr(actuation, "execute", lambda *_: pytest.fail("acted"))
    monkeypatch.setattr(actuation, "current_window", lambda _: None)
    monkeypatch.setattr(
        workers,
        "cameras",
        lambda: [{"id": "cam", "path": "/dev/video0", "label": "Example"}],
    )
    worker = StubWorker(("camera", "cam", 1280, 720, "center"))
    monkeypatch.setattr(workers, "Worker", lambda *_: worker)
    d.devices.models["gaze"] = "ready"
    d.detectCameras()
    QTest.qWait(40)
    # Take the real device path directly from the first pane.
    click_control(d, "cameraDock")
    d.pump()
    d.timer.stop()
    assert d.mirror and d.window.property("guided")
    assert "Line up" in title(d)
    d.frame(now, (1,) * 13, "", (16, 16, bytes(16 * 16 * 3)))
    d.refresh_live()
    assert "Both eyes" in title(d)
    d.frame(now + 1, None, "Waiting for open eyes", None)
    d.refresh_live()
    assert "Both eyes" in title(d)  # A blink shouldn't jump back a step.
    now += 900
    d.refresh_live()
    assert "Line up" in title(d)
    d.frame(now, (1,) * 13, "", (16, 16, bytes(16 * 16 * 3)))
    d.refresh_live()
    QTest.qWait(60)
    click_control(d, "showTourStep")
    cue(d, "beginCalibration")
    click_control(d, "beginCalibration")
    assert d.guide and not d.window.property("guided")
    d.proposal = finish(d.guide)
    d.finish_setup()
    QTest.qWait(60)
    assert "before saving" in title(d)
    click_control(d, "showTourStep")
    cue(d, "saveMap")
    click_control(d, "saveMap")
    assert title(d) == "Calibration saved"
    assert d.window.property("page") == "Workspace"
    click_control(d, "nextTour")
    cue(d, "rehearse")
    click_control(d, "rehearse")
    cue(d, "practice-point")
    d.window.requestActivate()
    QTest.qWait(40)
    click_control(d, "practice-point")
    now += 500
    d.session.observe(now, replace(POINT, ms=now, screen=d.screens[0], x=280, y=280))
    QTest.keyClick(d.window, Qt.Key_Return)
    assert d.session.pending
    d.window.requestActivate()
    QTest.qWait(40)
    QTest.keyClick(d.window, Qt.Key_Return)
    assert title(d) == "Practice complete" and not d.session.enabled
    d.clear_message()
    assert title(d) == "Practice complete"
    click_control(d, "nextTour")
    assert not d.session.rehearsing
    click_control(d, "tabHands")
    cue(d, "addPose")
    click_control(d, "addPose")
    cue(d, "previewHands")
    assert "optional hand model" in item(d.window, "tourDetail").property("text")
    d.devices.models["hands"] = "ready"
    d.stateChanged.emit()
    assert "fingertips" in item(d.window, "tourDetail").property("text")
    click_control(d, "nextTour")
    assert "Stop all" in item(d.window, "tourDetail").property("text")
    click_control(d, "nextTour")
    assert not d.window.property("touring") and d.window.property("page") == "Workspace"
    assert d.devices.camera and not d.devices.mic and not d.session.enabled


@pytest.mark.parametrize("workspace", ["first-visit"], indirect=True)
def test_tour_recommends_keeping_better_saved_map_and_retrying_failed_checks(workspace):
    d = workspace
    d.window.resize(683, 384)
    screen = mock_calibration(d)
    saved = d.model
    assert "saved calibration" in title(d)
    click_control(d, "showTourStep")
    cue(d, "checkMap")
    failed = replace(saved.checks[screen.name], hits=0)
    d.proposal = replace(saved, checks={screen.name: failed})
    d.stateChanged.emit()
    QTest.qWait(60)
    click_control(d, "showTourStep")
    cue(d, "discardMap")
    assert "Keep previous" in item(d.window, "tourDetail").property("text")
    click_control(d, "discardMap")
    assert d.model is saved and not d.proposal
    d.model = None
    d.proposal = replace(saved, checks={screen.name: failed})
    d.stateChanged.emit()
    QTest.qWait(60)
    click_control(d, "showTourStep")
    cue(d, "retryMap")
    assert "Preview only" in item(d.window, "tourDetail").property("text")
