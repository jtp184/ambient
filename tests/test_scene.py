"""Exercise the camera scene in the actual Workspace and calibration panes."""

from dataclasses import replace

import pytest
from PySide6.QtCore import QPoint, QSize, Qt
from PySide6.QtTest import QTest

from ambient.desktop import splats, workers
from tests.qt_helpers import StubWorker, click_control, item, mock_calibration, overlay
from tests.test_desktop import POINT
from tests.test_hands import LEFT

SAMPLE = ((4, 2, bytes([0, 120, 248]) * 8), {"Eyes": [(0.20, 0.6), (0.30, 0.6)]})
EYES = {
    "label": "Eyes",
    "kind": "eyes",
    "x": 0.25,
    "y": 0.6,
    "near": 0.85,
    "points": [[0.2, 0.6, 0.85], [0.3, 0.6, 0.84]],
}
PALM = {
    "label": "Left palm",
    "kind": "hand",
    "x": 0.5,
    "y": 0.4,
    "near": 0.85,
    "points": [[0.5, 0.4, 0.85]] * 20 + [None],
}


def center(control):
    return control.mapToScene(control.boundingRect().center()).toPoint()


class Renderer(StubWorker):
    def events(self, timeout=15000):
        for event in super().events(timeout):
            if event[0] == "error":
                raise RuntimeError(event[1])
            yield event

    def close(self, *, immediate=False):
        assert immediate
        super().close()

    def built(self, scene):
        self.events_to_send.append(("estimated", scene.serial))
        scene.poll()

    def rendered(self, scene, *, marks=(), focus=None):
        assert self.messages[-1][0] == "render"
        _, serial, view, _ = self.messages[-1]
        width, height = 200, 100
        picture = (width, height, bytes([serial, 75, 150, 255]) * (width * height))
        count = 38000 if view[0] == "splats" else 0
        self.events_to_send.append(
            ("rendered", serial, picture, list(marks), count, focus)
        )
        scene.poll()


@pytest.fixture
def camera(workspace, monkeypatch):
    d = workspace
    mock_calibration(d)
    d.navigate.emit("Workspace")
    d.devices.active["camera"] = StubWorker()
    d.devices.models.update(gaze="ready", hands="ready", depth="ready")
    d.devices.hands = True
    d.stateChanged.emit()
    d.window.requestActivate()
    QTest.qWait(35)

    def start(target, directory):
        assert target is splats.preview and directory == d.devices.root
        return Renderer(("ready",))

    monkeypatch.setattr(workers, "Worker", start)
    return d


def open_camera_scene(d):
    click_control(d, "workspaceScene")
    scene = d.scene
    assert scene.source == "camera" and scene.phase == "camera"
    assert scene.live.isActive()
    # Advance live updates explicitly to avoid depending on wall-clock speed.
    scene.live.setInterval(60000)
    scene.accept(scene.serial, workers.now_ms(), SAMPLE)
    worker = scene.worker
    assert worker.messages == [("estimate", scene.serial, None, SAMPLE, True)]
    worker.built(scene)
    assert scene.sent[0] == "splats"
    worker.rendered(scene, marks=[EYES, PALM])
    QTest.qWait(30)
    assert scene.current == scene.serial and not scene.phase
    assert scene.count and not scene.clock.isActive()
    return worker


@pytest.mark.parametrize("size", [(480, 340), (540, 960), (1112, 820)])
def test_same_workspace_toggle_opens_live_splats_and_restores_map(camera, size):
    d = camera
    d.window.resize(*size)
    QTest.qWait(45)
    toggle = item(d.window, "workspaceScene")
    monitor = item(d.window, "monitor-" + d.screens[0].name)
    assert toggle.property("checkable") and not toggle.property("checked")
    at = center(toggle)
    worker = open_camera_scene(d)
    assert item(d.window, "workspaceScene") == toggle and toggle.property("checked")
    assert center(toggle) == at and not monitor.isVisible()
    assert item(d.window, "sceneStage").height() > 90
    assert item(d.window, "scene-splats").property("selected")
    assert item(d.window, "sceneLive").property("text") == "Pause"
    assert item(d.window, "sceneLandmarks").property("tracks") == [EYES, PALM]
    live = item(d.window, "sceneLive")
    pause_at = center(live)
    click_control(d, "sceneLive")
    assert live.property("text") == "Live" and center(live) == pause_at
    assert center(item(d.window, "sceneRefresh")).x() < pause_at.x()
    version = d.images.scene_version
    QTest.mouseClick(d.window, Qt.LeftButton, Qt.NoModifier, at)
    QTest.qWait(30)
    assert not toggle.property("checked") and monitor.isVisible()
    assert not d.scene.source and worker.closed and not d.images.scene
    assert not d.scene.live.isActive() and not d.scene.clock.isActive()
    assert d.images.requestImage(f"scene/{version}", QSize(), QSize()).isNull()
    assert d.devices.camera and not d.devices.active["camera"].closed
    assert d.can_request and not d.session.history


def test_scene_suspends_action_evidence_and_desktop_reticle(camera, monkeypatch):
    d = camera
    open_camera_scene(d)
    (screen,) = d.screens
    now = workers.now_ms()
    point = replace(
        POINT, screen=screen, ms=now, x=screen.width / 2, y=screen.height / 2
    )
    d.tracker.point = point
    d.refresh_live()
    assert not overlay("marker").isVisible() and not d.can_request
    monkeypatch.setattr(d.tracker, "push", lambda *args: point)
    monkeypatch.setattr(d.session, "hand_command", lambda *args: pytest.fail("command"))
    d.ignore_until = 0
    d.frame(now, (0.5,) * 13, "", None)
    d.handle("hand", (now, [LEFT]))
    assert not d.session.history
    for action in ("control", "mic", "lens", "point", "arm", "calibrate"):
        d.action(action)
    assert not d.session.enabled and not d.session.armed and not d.guide and not d.lens
    assert list(d.devices.active) == ["camera"]
    assert d.devices.active["camera"].messages == [("scene", 1)]
    d.scene.close()
    assert not d.live["marker"] and not d.session.history
    assert d.ignore_until > now


def test_orbit_zoom_and_live_modes_keep_the_same_camera(camera):
    d, scene = camera, camera.scene
    worker = open_camera_scene(d)
    stage = item(d.window, "sceneStage")
    stage.forceActiveFocus()
    assert scene.sent[3:] == (-3, 1.5, 1)
    QTest.keyClick(d.window, Qt.Key_Right)
    QTest.keyClick(d.window, Qt.Key_Plus)
    QTest.qWait(25)
    assert scene.view[3:] == (1, 1.5, 1.1)
    worker.rendered(scene)
    if scene.drawing:
        worker.rendered(scene)
    assert scene.presented == scene.view
    QTest.keyClick(d.window, Qt.Key_Home)
    QTest.qWait(25)
    assert scene.sent[3:] == (0, 0, 1)
    worker.rendered(scene)
    pos = center(stage)
    QTest.mousePress(d.window, Qt.LeftButton, Qt.NoModifier, pos)
    QTest.mouseMove(d.window, pos - QPoint(95, 35))
    QTest.mouseRelease(d.window, Qt.LeftButton, Qt.NoModifier, pos - QPoint(95, 35))
    QTest.qWait(30)
    assert scene.sent[3] > 0 and scene.sent[4] < 0
    worker.rendered(scene)
    for mode in ("depth", "color", "splats"):
        click_control(d, "scene-" + mode)
        assert scene.sent[0] == mode
        worker.rendered(scene)
        assert scene.worker is worker and scene.live.isActive()
    assert d.devices.active["camera"].messages == [("scene", 1)]
    QTest.keyClick(d.window, Qt.Key_Space)
    assert not scene.live.isActive()
    QTest.keyClick(d.window, Qt.Key_Escape)
    assert worker.closed and not scene.source and not d.images.scene


def test_focus_freezes_the_displayed_frame_and_live_updates_clear_it(camera):
    d, scene = camera, camera.scene
    cam = d.devices.active["camera"]
    render = open_camera_scene(d)
    click_control(d, "focus-Eyes")
    assert not scene.live.isActive() and render.messages[-1][-1] == 0.85
    render.rendered(scene, marks=[EYES], focus=0.85)
    QTest.qWait(30)
    assert "Near" in item(d.window, "sceneHint").property("text")
    click_control(d, "sceneLive")
    assert scene.state["live"] and cam.messages[-1] == ("scene", 2)
    for _ in range(5):
        scene.live.timeout.emit()
    assert len(cam.messages) == 2
    d.handle("scene", (1, workers.now_ms(), SAMPLE))
    assert scene.phase == "camera"
    d.handle("scene", (2, workers.now_ms(), SAMPLE))
    assert render.messages[-1] == ("estimate", 2, 1, SAMPLE, True)
    scene.live.timeout.emit()
    assert len(cam.messages) == 2
    render.built(scene)
    render.rendered(scene)
    assert scene.current == 2 and scene.focus is None and not scene.anchors
    stage = item(d.window, "sceneStage")
    QTest.mouseClick(d.window, Qt.LeftButton, Qt.NoModifier, center(stage))
    assert not scene.live.isActive()
    assert render.messages[-1][-1][0] == scene.presented
    assert render.messages[-1][-1][1:] == pytest.approx((0.5, 0.5), abs=0.01)
    render.rendered(scene, focus=0.25)
    click_control(d, "clearSceneFocus")
    assert render.messages[-1][-1] == -1
    render.rendered(scene)
    click_control(d, "sceneRefresh")
    assert cam.messages[-1] == ("scene", 3)
    d.action("stop")
    assert cam.closed and not scene.worker and not scene.clock.isActive()


@pytest.mark.parametrize("during", ["camera", "estimating", "drawing"])
def test_pause_excludes_a_late_replacement_and_orbit_still_works(camera, during):
    d, scene = camera, camera.scene
    worker = open_camera_scene(d)
    scene.refresh()
    if during != "camera":
        scene.accept(2, workers.now_ms(), SAMPLE)
    if during == "drawing":
        worker.built(scene)
    assert scene.phase == during
    click_control(d, "sceneLive")
    assert not scene.live.isActive()
    if during == "camera":
        assert d.devices.active["camera"].messages[-1] == ("scene",)
        scene.accept(2, workers.now_ms(), SAMPLE)
    if during == "estimating":
        scene.configure("splats", 300, 200, 8, 1, 1)
        assert scene.drawing and worker.messages[-1][1] == 1
        worker.rendered(scene, marks=[EYES])
        worker.built(scene)
    if during == "drawing":
        version = d.images.scene_version
        worker.rendered(scene, marks=[PALM])
        assert d.images.scene_version == version
    assert scene.current == 1 and d.images.scene.pixelColor(0, 0).red() == 1
    assert scene.anchors[0] == EYES and not scene.clock.isActive()
    click_control(d, "sceneLive")
    assert d.devices.active["camera"].messages[-1] == ("scene", 3)


def test_live_caps_the_request_rate_and_never_queues_inference(camera, monkeypatch):
    d, scene = camera, camera.scene
    now = workers.now_ms()
    monkeypatch.setattr(workers, "now_ms", lambda: now)
    worker = open_camera_scene(d)
    now += 329
    scene.live.timeout.emit()
    assert scene.serial == 1
    now += 1
    scene.live.timeout.emit()
    assert scene.serial == 2
    scene.accept(2, now, SAMPLE)
    now += 350
    scene.live.timeout.emit()
    assert scene.serial == 2
    worker.built(scene)
    scene.live.timeout.emit()
    assert scene.serial == 2
    worker.rendered(scene)
    scene.live.timeout.emit()
    assert scene.serial == 3


def test_continuous_orbit_yields_to_live_capture_between_redraws(camera, monkeypatch):
    scene = camera.scene
    worker = open_camera_scene(camera)
    scene.configure("splats", 600, 340, 6, -4, 1)
    scene.configure("splats", 600, 340, 7, -4, 1)
    now = scene.requested + 500
    monkeypatch.setattr(workers, "now_ms", lambda: now)
    scene.advance()
    assert scene.drawing and scene.serial == 1
    worker.rendered(scene)
    assert scene.task == "camera" and scene.serial == 2 and not scene.drawing
    scene.accept(2, now, SAMPLE)
    assert worker.messages[-1] == ("render", 1, scene.view, None)
    worker.built(scene)
    worker.rendered(scene)
    worker.rendered(scene)
    assert scene.current == 2 and scene.presented == scene.view


@pytest.mark.parametrize("cancel", [False, True])
def test_drag_during_capture_never_crosses_two_large_pipe_writes(camera, cancel):
    scene = camera.scene
    worker = open_camera_scene(camera)
    scene.refresh()
    assert scene.task == "camera"
    worker.messages.clear()
    for yaw in range(-18, 19):
        scene.configure("splats", 1050, 590, yaw, 5, 1.2)
    # The real worker would block sending RGBA, then the GUI would block
    # sending the camera exposure, leaving neither side free to read.
    assert not scene.drawing and not worker.messages
    if cancel:
        scene.pause()
    sample = ((768, 432, bytes(768 * 432 * 3)), {})
    scene.accept(scene.serial, workers.now_ms(), sample)
    if not cancel:
        assert worker.messages.pop(0) == ("estimate", 2, 1, sample, True)
    assert worker.messages == [("render", 1, scene.view, None)]
    worker.rendered(scene)
    assert scene.presented == scene.view
    if not cancel:
        worker.built(scene)
        worker.rendered(scene)
    assert scene.current == (1 if cancel else 2) and not scene.phase


def test_pick_during_redraw_uses_the_visible_pose_even_if_the_next_frame_is_ready(
    camera,
):
    d, scene = camera, camera.scene
    worker = open_camera_scene(d)
    displayed = scene.presented
    scene.refresh()
    scene.accept(2, workers.now_ms(), SAMPLE)
    scene.configure("splats", 450, 300, 12, -1, 1.2)
    worker.built(scene)
    assert scene.wanted == 2 and scene.drawing
    scene.pick(0.6, 0.35)
    assert not scene.live.isActive() and scene.wanted == 1
    worker.rendered(scene)
    assert worker.messages[-1] == ("render", 1, scene.view, (displayed, 0.6, 0.35))
    worker.rendered(scene, focus=0.75)
    assert scene.focus == 0.75 and scene.presented == scene.view
    assert not scene.clock.isActive()


def test_mirror_crop_late_requests_and_worker_loss_are_recoverable(camera):
    d, scene = camera, camera.scene
    cam = d.devices.active["camera"]
    d.navigate.emit("Calibration")
    d.set_mirror(True)
    d.frame(workers.now_ms(), (0.5,) * 13, "", SAMPLE[0])
    d.refresh_live()
    QTest.qWait(40)
    d.window.showGazeStep()
    QTest.qWait(30)
    click_control(d, "gazeDepth")
    assert d.mirror and cam.messages[-1] == ("scene", 1)
    render = scene.worker
    scene.accept(1, scene.requested - 1, SAMPLE)
    assert (
        render.closed and "expired" in scene.problem and cam.messages[-1] == ("scene",)
    )
    assert not scene.worker and not d.images.scene and not scene.clock.isActive()
    QTest.qWait(40)
    click_control(d, "sceneRetry")
    assert cam.messages[-1] == ("scene", 2)
    scene.accept(1, workers.now_ms(), SAMPLE)
    assert scene.phase == "camera" and not scene.worker.messages
    scene.requested -= 3000
    scene.poll()
    assert "No camera frame" in scene.problem
    scene.refresh()
    scene.poll()
    scene.accept(3, workers.now_ms(), SAMPLE)
    scene.worker.events_to_send.append(("error", "Check the depth model"))
    scene.poll()
    assert "depth model" in scene.problem and d.mirror
    assert not scene.worker and not d.images.scene
    scene.refresh()
    scene.poll()
    d.set_mirror(False)
    assert not scene.source and cam.messages[-2:] == [("scene",), "hide"]
    d.handle("scene", (4, workers.now_ms(), SAMPLE))
    assert not scene.worker and not d.images.scene and not d.images.preview


@pytest.mark.parametrize("action", ["stop", "hide", "cancel", "toggle"])
def test_stop_and_hide_cancel_a_pending_frame(camera, action):
    d, scene = camera, camera.scene
    cam = d.devices.active["camera"]
    scene.open("camera")
    scene.poll()
    render = scene.worker
    d.action(action)
    assert render.closed and cam.messages[-1] == ("scene",)
    assert not scene.source and not scene.worker and not scene.live.isActive()
    assert not scene.clock.isActive()
    scene.accept(1, workers.now_ms(), SAMPLE)
    assert not render.messages and not d.images.scene


def test_no_download_or_input_activation_without_separate_consent(
    workspace, monkeypatch
):
    d = workspace
    starts = []

    def start(target, *args):
        starts.append((target, args))
        return Renderer(("ready",)) if target is splats.preview else StubWorker()

    monkeypatch.setattr(workers, "Worker", start)
    click_control(d, "workspaceScene")
    assert d.scene.source == "camera" and not d.scene.worker and not starts
    assert item(d.window, "sceneSetup")
    click_control(d, "workspaceScene")
    assert not d.scene.source and not starts and not d.devices.root.exists()
    click_control(d, "workspaceScene")
    click_control(d, "sceneGetModel")
    assert not starts and not d.devices.active
    assert "27.3 MB" in item(d.window, "allowDownload").property("text")
    click_control(d, "allowDownload")
    assert starts[-1] == (workers.fetch, (d.devices.root, "depth"))
    assert d.devices.download == "depth" and list(d.devices.active) == ["models"]
    click_control(d, "sceneGetModel")
    assert not d.devices.download and not d.devices.active
    click_control(d, "navSettings")
    assert not d.scene.source and not d.scene.worker


def test_ready_model_starts_in_place_and_respects_pause_during_setup(camera):
    d = camera
    d.devices.models["depth"] = "missing"
    d.stateChanged.emit()
    click_control(d, "workspaceScene")
    assert not d.scene.worker and item(d.window, "sceneGetModel")
    d.scene.pause()  # The window lost focus during the download.
    d.devices.models["depth"] = "ready"
    d.handle("installed", ("depth",))
    QTest.qWait(45)
    assert d.scene.worker and d.scene.phase == "camera"
    assert item(d.window, "workspaceScene").property("checked")
    assert not d.scene.live.isActive()
    click_control(d, "workspaceScene")
    assert d.devices.active["camera"].messages == [("scene", 1), ("scene",)]


def test_inspection_rejects_mic_control_and_inactive_mirrors(camera):
    d = camera
    d.devices.active["mic"] = StubWorker()
    d.scene.open("camera")
    assert not d.scene.source
    d.devices.stop("mic")
    d.session.enabled = True
    d.scene.open("camera")
    assert not d.scene.source
    d.session.enabled = False
    d.scene.open("gaze")
    assert not d.scene.source  # No alignment mirror open.
    d.scene.open("hands")
    assert not d.scene.source  # No hand preview open.
    d.devices.models["depth"] = "mismatch"
    d.scene.open("camera")
    assert not d.scene.worker and not d.devices.active["camera"].messages


@pytest.mark.parametrize("frozen", [True, False])
def test_hand_inspector_copies_exact_rgb_and_palm_at_click_even_while_loading(
    camera, frozen, monkeypatch
):
    d, scene = camera, camera.scene
    cam = d.devices.active["camera"]
    d.navigate.emit("Calibration")
    QTest.qWait(30)
    click_control(d, "calibrateHands")
    click_control(d, "previewHands")
    assert d.hands.testing and d.devices.hands
    # Use a width with QImage row padding and an asymmetric pose in mirror coordinates.
    w, h = 161, 90
    wire = [[0.48 * 16 / 9, 0.36] for _ in range(21)]
    wire[9] = [0.52 * 16 / 9, 0.44]
    hand = replace(LEFT, wire=wire)
    rows = bytes([25, 75, 145]) * (w * (h - 1)) + bytes([255, 9, 78]) * w
    stamp = workers.now_ms()
    d.hands.observe(stamp, stamp, [hand], (w, h, rows), d.hands.preview_serial)
    if frozen:
        d.hands.record("auto")
        scene.open("hands")
        assert not scene.source
        for _ in range(13):
            stamp += 50
            d.hands.observe(stamp, stamp, [hand], (w, h, rows), d.hands.preview_serial)
        assert d.hands.captured
    QTest.qWait(30)
    control = item(d.window, "handDepth")
    pos = control.mapToScene(control.boundingRect().center()).toPoint()
    render = Renderer()
    monkeypatch.setattr(workers, "Worker", lambda *args: render)
    QTest.mouseClick(d.window, Qt.LeftButton, Qt.NoModifier, pos)
    assert scene.worker is render
    assert scene.source == "hands" and scene.phase == "loading"
    # After the click, the hand may leave the frame while the model starts.
    stamp += 50
    d.hands.observe(stamp, stamp, [], (w, h, bytes(w * h * 3)), d.hands.preview_serial)
    render.events_to_send.append(("ready",))
    scene.poll()
    assert scene.phase == "estimating"
    frame, marks = render.messages[-1][3]
    assert frame == (w, h, rows)
    assert len(marks["Left palm"]) == 21
    assert marks["Left palm"][0] == pytest.approx((0.48, 0.36))
    assert marks["Left palm"][9] == pytest.approx((0.52, 0.44))
    assert all(m[0] != "scene" for m in cam.messages)
    render.built(scene)
    render.rendered(scene, marks=[PALM])
    QTest.qWait(30)
    if scene.drawing:
        render.rendered(scene, marks=[PALM])
    assert scene.live.isActive() is not frozen
    assert scene.sent[0] == "splats"
    click_control(d, "focus-Left palm")
    assert render.messages[-1][-1] == 0.85
    render.rendered(scene, focus=0.85)
    scene.setLive(True)
    assert scene.live.isActive() is not frozen
    if not frozen:
        assert render.messages[-1][3] == ((w, h, bytes(w * h * 3)), {})
    click_control(d, "backToMirror")
    assert not scene.live.isActive() and d.hands.testing and not d.images.scene
    assert bool(d.hands.captured) is frozen
    assert d.images.hands.pixelColor(0, h - 1).red() == (255 if frozen else 0)


def test_last_view_wins_without_queuing_and_old_images_are_unavailable(camera):
    scene = camera.scene
    scene.open("camera")
    scene.poll()
    worker = scene.worker
    scene.accept(1, workers.now_ms(), SAMPLE)
    worker.built(scene)
    initial = scene.view
    scene.configure("splats", 1200, 900, 10, float("nan"), 1)
    scene.configure("unknown", 400, 800, 0, 0, 1)
    scene.configure("splats", 0, 10, 0, 0, 1)
    assert initial == scene.view
    for i in range(100):
        scene.configure("splats", i * 100, i * 100, i, -i, i)
    assert len(worker.messages) == 2
    worker.rendered(scene)
    version = scene.state["frame"]
    assert len(worker.messages) == 3 and scene.sent == (
        "splats",
        760,
        760,
        19,
        -14,
        2.5,
    )
    worker.rendered(scene)
    assert len(worker.messages) == 3 and not scene.clock.isActive()
    assert camera.images.requestImage(f"scene/{version}", QSize(), QSize()).isNull()
    assert not camera.images.requestImage(
        f"scene/{version + 1}", QSize(), QSize()
    ).isNull()
