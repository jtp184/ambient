"""Exercise actual QML, one spawned desk worker and simulated camera boundaries."""

import time
from dataclasses import replace

import pytest
from PySide6.QtCore import QPoint, QPointF, QSize, Qt
from PySide6.QtTest import QTest

from ambient.desktop import splats, workers
from tests.qt_helpers import StubWorker, click_control, item, mock_calibration, overlay
from tests.test_desktop import POINT
from tests.test_hands import LEFT

SAMPLE = ((4, 2, bytes([0, 120, 248]) * 8), {"Eyes": [(0.20, 0.6), (0.30, 0.6)]})
ANCHORS = [{"label": "Eyes", "x": 0.25, "y": 0.6, "near": 0.85}]


def wait_for_render(d):
    deadline = time.monotonic() + 10
    QTest.qWait(50)
    while d.scene.phase and time.monotonic() < deadline:
        QTest.qWait(15)
    assert not d.scene.phase and not d.scene.problem, d.scene.state
    assert d.images.scene and d.scene.state["frame"]
    assert not d.scene.clock.isActive()
    QTest.qWait(35)


def test_desk_real_worker_no_camera_and_keyboard_navigation(workspace):
    d = workspace
    screen = mock_calibration(d)
    d.navigate.emit("Workspace")
    d.stop()
    d.window.requestActivate()
    QTest.qWait(50)
    click_control(d, "workspaceScene")
    wait_for_render(d)
    assert not d.devices.active and not d.devices.root.exists()
    assert d.scene.source == "desk" and d.scene.count > 0
    assert d.images.scene.width() <= 1120 and d.images.scene.height() <= 760
    assert d.scene.state["frame"] and d.scene.quads[screen.name]
    stage = item(d.window, "sceneStage")
    monitors = item(d.window, "sceneDisplays")
    QTest.mouseMove(d.window, QPoint(3, 3))
    QTest.keyClick(d.window, Qt.Key_Space)
    QTest.qWait(25)
    assert monitors.property("pinned") == screen.name
    assert "5/5 hits" in item(d.window, "sceneHint").property("text")
    QTest.keyClick(d.window, Qt.Key_Right)
    QTest.keyClick(d.window, Qt.Key_Plus)
    wait_for_render(d)
    assert d.scene.sent[3:] == (-14, 21, 1.1)
    click_control(d, "scene-depth")
    wait_for_render(d)
    assert d.scene.sent[0] == "depth"
    QTest.keyClick(d.window, Qt.Key_Home)
    wait_for_render(d)
    assert d.scene.sent[3:] == (-18, 21, 1) and not monitors.property("pinned")
    corners = d.scene.quads[screen.name]
    pos = monitors.mapToScene(
        QPointF(
            sum(c[0] for c in corners) / 4 * monitors.width(),
            sum(c[1] for c in corners) / 4 * monitors.height(),
        )
    ).toPoint()
    QTest.mouseClick(d.window, Qt.LeftButton, Qt.NoModifier, pos)
    QTest.mouseMove(d.window, QPoint(3, 3))
    assert monitors.property("pinned") == screen.name
    center = stage.mapToScene(stage.boundingRect().center()).toPoint()
    QTest.mousePress(d.window, Qt.LeftButton, Qt.NoModifier, center)
    QTest.mouseMove(d.window, center - QPoint(130, 35))
    QTest.mouseRelease(d.window, Qt.LeftButton, Qt.NoModifier, center - QPoint(130, 35))
    wait_for_render(d)
    assert d.scene.sent[3] > -18 and d.scene.sent[4] < 21
    assert monitors.property("pinned") == screen.name
    d.window.resize(480, 340)
    wait_for_render(d)
    assert stage.height() > 90
    version = d.scene.state["frame"]
    QTest.keyClick(d.window, Qt.Key_Escape)
    QTest.qWait(40)
    assert not d.scene.source and not d.scene.worker and not d.images.scene
    assert d.images.requestImage(f"scene/{version}", QSize(), QSize()).isNull()
    assert not d.devices.active and not d.devices.root.exists()


class Renderer(StubWorker):
    def events(self, timeout=15000):
        for event in super().events(timeout):
            if event[0] == "error":
                raise RuntimeError(event[1])
            yield event

    def close(self, *, immediate=False):
        assert immediate
        super().close()

    def rendered(self, scene, *, quads=None, marks=(), focus=None):
        width, height = 200, 100
        picture = (width, height, bytes([15, 75, 150, 255]) * (width * height))
        self.events_to_send.append(
            ("rendered", picture, quads or {}, list(marks), 38000, focus)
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
    QTest.qWait(35)

    def start(target, directory, screens):
        assert target is splats.preview and directory == d.devices.root
        assert screens == (d.screens if d.scene.source == "desk" else [])
        return Renderer(("ready",))

    monkeypatch.setattr(workers, "Worker", start)
    return d


def test_camera_view_suspends_control_and_only_projects_gaze_into_the_diagram(
    camera, monkeypatch
):
    d = camera
    (screen,) = d.screens
    d.scene.open("desk")
    d.scene.poll()
    quads = {
        screen.name: [[0.1, 0.2, 2], [0.85, 0.3, 1], [0.1, 0.8, 2], [0.85, 0.7, 1]]
    }
    d.scene.worker.rendered(d.scene, quads=quads)
    now = workers.now_ms()
    point = replace(
        POINT, screen=screen, ms=now, x=screen.width / 2, y=screen.height / 2
    )
    d.tracker.point = point
    d.refresh_live()
    QTest.qWait(30)
    ring = item(d.window, "sceneReticle")
    center = ring.property("center")
    assert center.x() == pytest.approx(ring.parentItem().width() * 0.35)
    assert center.y() == pytest.approx(ring.parentItem().height() * 0.5)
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
    assert (
        list(d.devices.active) == ["camera"] and not d.devices.active["camera"].messages
    )
    d.scene.close()
    assert not d.live["marker"] and not d.session.history
    assert d.ignore_until > now


def test_head_parallax_is_opt_in_bounded_and_coalesces_slow_renders(camera):
    d, scene = camera, camera.scene
    click_control(d, "workspaceScene")
    render = scene.worker
    render.rendered(scene)
    assert scene.sent[3:] == (-18, 21, 1)
    assert len(render.messages) == 1 and not scene.following

    def move(stamp, x, y):
        d.frame(stamp, (0, 0, 0, 0, x, y, *([0.1] * 7)), "", None)

    now = workers.now_ms()
    move(now, 0.1, 0.8)
    assert not scene.origin and len(render.messages) == 1
    click_control(d, "sceneFollow")
    assert scene.following
    move(now + 60, 0.5, 0.5)
    move(now + 95, 0.499, 0.501)
    assert len(render.messages) == 1
    move(now + 125, 0.25, 1)
    assert scene.phase == "drawing" and len(render.messages) == 2
    for i in range(1, 18):
        move(now + 125 + i * 40, 0.15, 1)
    assert len(render.messages) == 2
    render.rendered(scene)
    assert scene.sent[3:] == (-6, 13, 1)
    render.rendered(scene)
    assert not scene.phase
    d.frame(now + 950, None, "Blink", None)
    assert scene.origin
    d.frame(now + 1650, None, "No face", None)
    assert scene.following and scene.origin is None and scene.sent[3:] == (-18, 21, 1)
    scene.pause()
    assert not scene.following and not d.devices.active["camera"].messages


def test_still_focus_live_pause_and_switching_to_another_mode(camera):
    d, scene = camera, camera.scene
    cam = d.devices.active["camera"]
    scene.open("camera")
    scene.poll()
    render = scene.worker
    assert cam.messages == [("scene", 1)]
    assert scene.phase == "camera"
    scene.refresh()
    d.handle("scene", (0, workers.now_ms(), SAMPLE))
    assert not render.messages and len(cam.messages) == 1
    d.handle("scene", (1, workers.now_ms(), SAMPLE))
    assert scene.phase == "estimating" and render.messages[-1][1] == SAMPLE
    render.rendered(scene, marks=ANCHORS)
    QTest.qWait(30)
    assert not scene.state["live"]
    click_control(d, "focus-Eyes")
    assert render.messages[-1][2] == 0.85
    render.rendered(scene, marks=ANCHORS, focus=0.85)
    QTest.qWait(30)
    assert "Near" in item(d.window, "sceneHint").property("text")
    click_control(d, "sceneLive")
    assert scene.state["live"] and cam.messages[-1] == ("scene", 2)
    for _ in range(5):
        scene.live.timeout.emit()
        scene.pick(0.1, 0.1)
    assert len(cam.messages) == 2
    d.handle("scene", (2, workers.now_ms(), SAMPLE))
    scene.live.timeout.emit()
    assert len(cam.messages) == 2
    click_control(d, "sceneLive")
    render.rendered(scene, marks=ANCHORS)
    assert not scene.live.isActive() and scene.focus is None
    click_control(d, "sceneLive")
    assert cam.messages[-1] == ("scene", 3)
    click_control(d, "scene-splats")
    assert not scene.state["live"] and scene.phase == "camera"
    d.handle("scene", (3, workers.now_ms(), SAMPLE))
    assert render.messages[-1][0][0] == "splats"
    assert len(cam.messages) == 3
    render.rendered(scene)
    click_control(d, "sceneDesk")
    assert render.closed and not d.images.scene and scene.source == "desk"
    assert not scene.anchors and scene.focus is None and not cam.closed
    d.action("stop")
    assert cam.closed and not scene.worker and not scene.clock.isActive()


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
    d.scene.open("camera")
    assert not d.scene.source and not starts
    click_control(d, "workspaceScene")
    assert len(starts) == 1 and starts[0][0] is splats.preview
    click_control(d, "sceneCamera")
    assert len(starts) == 1 and not d.devices.active
    assert "27.3 MB" in item(d.window, "allowDownload").property("text")
    click_control(d, "allowDownload")
    assert starts[-1] == (workers.fetch, (d.devices.root, "depth"))
    assert d.devices.download == "depth" and list(d.devices.active) == ["models"]
    click_control(d, "sceneCamera")
    assert not d.devices.download and not d.devices.active
    click_control(d, "navSettings")
    assert not d.scene.source and not d.scene.worker


def test_inspection_rejects_mic_control_and_inactive_mirrors(camera):
    d = camera
    d.devices.active["mic"] = StubWorker()
    d.scene.open("desk")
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
    assert not d.scene.source and not d.devices.active["camera"].messages


@pytest.mark.parametrize("frozen", [True, False])
def test_hand_inspector_copies_exact_rgb_and_palm_at_click_even_while_loading(
    camera, frozen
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
    QTest.mouseClick(d.window, Qt.LeftButton, Qt.NoModifier, pos)
    render = scene.worker
    assert scene.source == "hands" and scene.phase == "loading"
    # After the click, the hand may leave the frame while the model starts.
    stamp += 50
    d.hands.observe(stamp, stamp, [], (w, h, bytes(w * h * 3)), d.hands.preview_serial)
    scene.poll()
    assert scene.phase == "estimating"
    frame, marks = render.messages[-1][1]
    assert frame == (w, h, rows)
    assert len(marks["Left palm"]) == 21
    assert marks["Left palm"][0] == pytest.approx((0.48, 0.36))
    assert marks["Left palm"][9] == pytest.approx((0.52, 0.44))
    assert all(m[0] != "scene" for m in cam.messages)
    render.rendered(scene, marks=[dict(ANCHORS[0], label="Left palm")])
    QTest.qWait(30)
    click_control(d, "focus-Left palm")
    assert render.messages[-1][2] == 0.85
    render.rendered(scene, focus=0.85)
    scene.setLive(True)
    assert scene.live.isActive() is not frozen
    if not frozen:
        assert render.messages[-1][1] == ((w, h, bytes(w * h * 3)), {})
    click_control(d, "exitScene")
    assert not scene.live.isActive() and d.hands.testing and not d.images.scene
    assert bool(d.hands.captured) is frozen
    assert d.images.hands.pixelColor(0, h - 1).red() == (255 if frozen else 0)


def test_last_view_wins_without_queuing_and_old_images_are_unavailable(camera):
    scene = camera.scene
    scene.open("camera")
    scene.poll()
    worker = scene.worker
    scene.accept(1, workers.now_ms(), SAMPLE)
    initial = scene.view
    scene.configure("splats", 1200, 900, 10, float("nan"), 1)
    scene.configure("unknown", 400, 800, 0, 0, 1)
    scene.configure("splats", 0, 10, 0, 0, 1)
    assert initial == scene.view
    for i in range(100):
        scene.configure("splats", i * 100, i * 100, i, -i, i)
    assert len(worker.messages) == 1
    worker.rendered(scene)
    version = scene.state["frame"]
    assert len(worker.messages) == 2 and scene.sent == (
        "splats",
        760,
        760,
        19,
        -14,
        2.5,
    )
    worker.rendered(scene)
    assert len(worker.messages) == 2 and not scene.clock.isActive()
    assert camera.images.requestImage(f"scene/{version}", QSize(), QSize()).isNull()
    assert not camera.images.requestImage(
        f"scene/{version + 1}", QSize(), QSize()
    ).isNull()
