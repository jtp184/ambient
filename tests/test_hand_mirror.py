"""Continuously track hands, but only send and display pixels on request."""

from dataclasses import replace
from types import SimpleNamespace

import numpy as np
import pytest
from PySide6.QtCore import QPointF
from PySide6.QtTest import QTest

from ambient.desktop import bridge, workers
from ambient.gestures import HandFilter, smooth_rig
from ambient.settings import Controls
from tests.qt_helpers import StubWorker, click_control, item, mock_calibration
from tests.test_hands import LEFT, RIGHT, result


def test_hand_reader_uses_video_with_two_candidate_pairs(monkeypatch, tmp_path):
    import mediapipe as mp

    vision = mp.tasks.vision
    monkeypatch.setattr(workers, "require_models", lambda *_: None)
    monkeypatch.setattr(
        vision.GestureRecognizer, "create_from_options", lambda cfg: cfg
    )
    opts = workers.hand_reader(tmp_path)
    assert opts.running_mode == vision.RunningMode.VIDEO
    assert opts.num_hands == 4
    assert opts.min_tracking_confidence == 0.30
    assert opts.min_hand_detection_confidence >= 0.5
    assert opts.min_hand_presence_confidence >= 0.5


def test_worker_tracks_each_frame_and_only_sends_full_mirror_in_preview(monkeypatch):
    # At 20 fps the old independent hand timer skipped every second frame.
    times = iter([0, 50, 100, 150, 200, 250])
    monkeypatch.setattr(workers, "now_ms", lambda: next(times))
    frame = np.zeros((90, 160, 3), dtype=np.uint8)
    visits = []
    messages = []
    commands = []
    actions = {
        0: ("hand-preview", 7),
        100: ("hand-preview", 0),
        150: "preview",
        200: "hide",
        250: "stop",
    }

    def send(msg):
        messages.append(msg)
        if msg[0] == "hand" and msg[1] in actions:
            commands.append(actions[msg[1]])

    def retrieve():
        frame[:, :8] = (10, 20, len(visits))
        return True, frame

    def recognize(image, ms):
        assert image.numpy_view().shape == frame.shape
        visits.append(ms)
        return result(("Left", "Open_Palm", 1)) if ms != 100 else result()

    def face(rgb):
        assert rgb.shape == (63, 63, 3)  # Close applies to gaze only.
        return None, "No face"

    pipe = SimpleNamespace(
        send=send, poll=lambda: bool(commands), recv=lambda: commands.pop(0)
    )
    workers.stream_camera(
        pipe,
        SimpleNamespace(grab=lambda: True, retrieve=retrieve),
        {"id": "example"},
        20,
        face,
        SimpleNamespace(recognize_for_video=recognize),
        "close",
    )
    assert visits == [0, 50, 100, 150, 200, 250]
    frames = [m for m in messages if m[0] == "frame"]
    assert [m[1] for m in frames] == [0, 150, 200, 250]
    assert [m[1] for m in frames if m[-1]] == [200]
    hands = [m for m in messages if m[0] == "hand"]
    assert [m[1] for m in hands if len(m) > 3] == [50, 100]
    assert hands[1][2][0].wire[0][0] == pytest.approx(160 / 90)
    assert not hands[2][2]  # Still see the frame when the hand leaves.
    for i in (1, 2):
        width, height, data = hands[i][3]
        assert hands[i][4] == 7
        assert (width, height) == (160, 90)
        pixels = np.frombuffer(data, np.uint8).reshape(height, width, 3)
        assert tuple(pixels[0, -1]) == (i, 20, 10)
        assert not pixels[0, 0].any()


def test_hand_thumbnail_bounded_and_uncropped():
    frame = np.zeros((1080, 1920, 3), np.uint8)
    frame[:, :20, 2] = 255
    frame[:, -20:, 0] = 255
    w, h, data = workers.hand_frame(frame)
    assert (w, h) == (768, 432)
    assert data[:3] == bytes([255, 0, 0])
    assert data[-3:] == bytes([0, 0, 255])


def test_rig_smoothing_tracks_each_side_without_changing_pose_evidence():
    moving = replace(LEFT, wire=[[x + 0.002, y] for x, y in LEFT.wire])
    moving.wire[4] = [0.8, 0.9]  # One fingertip moved deliberately.
    filtered = smooth_rig(moving, [RIGHT, LEFT], 35)
    assert 0 < filtered.wire[0][0] < 0.001
    assert filtered.wire[4] == moving.wire[4]
    assert moving.wire[0][0] == 0.002
    assert filtered.label == moving.label and filtered.shape == moving.shape
    assert smooth_rig(moving, [LEFT], 100).wire[0][0] > filtered.wire[0][0]
    assert smooth_rig(moving, [RIGHT], 35) == moving
    assert smooth_rig(moving, [], 35) == moving
    uncertain = replace(moving, side="")
    assert smooth_rig(uncertain, [replace(LEFT, side="")], 35) == uncertain


def test_moving_rig_stays_close_to_fingers_during_a_sweep():
    # A 100-pixel palm in a 540-pixel frame. Even at 30 fps the smoothed
    # joints should stay within four pixels as the hand gains speed.
    hand = replace(LEFT, wire=[[0, i * 100 / (9 * 540)] for i in range(21)])
    previous = [hand]
    x = 0.0
    for speed in range(1, 25):
        x += speed / 540
        current = replace(hand, wire=[[x, y] for _, y in hand.wire])
        rig = smooth_rig(current, previous, 33)
        assert all(0 <= (x - u) * 540 < 4 for u, _ in rig.wire)
        previous = [rig]


def test_fast_detection_preserves_deliberate_release_and_hold():
    f = HandFilter(Controls(), hold_ms=600, sample_ms=100)
    assert not any(f.observe(t, "None") for t in [0, 34, 67, 99])
    assert not f.neutral
    assert f.observe(100, "None") == "None"
    for stamp in range(150, 750, 30):
        assert not f.observe(stamp, "Open_Palm", "left")
    assert f.observe(750, "Open_Palm", "left") == "Open_Palm"
    # Two dropped frames are too short to rearm a held gesture.
    f.observe(800, "None")
    f.observe(834, "None")
    assert not any(f.observe(t, "Open_Palm", "left") for t in range(868, 2000, 34))


@pytest.fixture
def mirror(workspace, monkeypatch):
    d = workspace
    clock = SimpleNamespace(now=10000)
    monkeypatch.setattr(bridge, "now_ms", lambda: clock.now)
    monkeypatch.setattr(
        workers,
        "cameras",
        lambda: [{"id": "cam", "path": "/dev/video0", "label": "Example"}],
    )
    worker = StubWorker(("hands", 0, True, ""), ("camera", "cam", 1280, 720, "close"))
    monkeypatch.setattr(workers, "Worker", lambda *_: worker)
    d.devices.models.update(gaze="ready", hands="ready")
    d.detectCameras()
    d.stateChanged.emit()
    click_control(d, "navCalibration")
    click_control(d, "calibrateHands")
    click_control(d, "previewHands")
    d.pump()
    d.timer.stop()
    assert d.hands.testing and not d.session.enabled and not d.mirror
    assert worker.messages == [("hand-preview", d.hands.preview_serial)]

    def feed(hands, *, step=50, age=0, serial=None, value=64):
        clock.now += step
        picture = (320, 180, bytes([value, 15, 9]) * (320 * 180))
        worker.events_to_send.append(
            ("hand", clock.now - age, hands, picture, serial or d.hands.preview_serial)
        )
        d.pump()
        return d.hands.preview

    return d, worker, feed


def test_camera_and_rig_match_in_the_painted_image_at_different_sizes(mirror):
    d, worker, feed = mirror
    wire = [[(0.24 + x * 0.2) * 16 / 9, 0.68 - y] for x, y in LEFT.wire]
    left = replace(LEFT, wire=wire)
    feed([left, RIGHT])
    assert d.images.hands.pixelColor(0, 0).getRgb() == (64, 15, 9, 255)
    assert d.images.preview is None
    for width, height in [(1112, 820), (540, 960), (960, 540)]:
        d.window.resize(width, height)
        QTest.qWait(65)
        photo = item(d.window, "handMirror")
        rig = item(d.window, "leftHandView")
        assert rig.width() == pytest.approx(photo.property("paintedWidth"))
        assert rig.height() == pytest.approx(photo.property("paintedHeight"))
        center = photo.boundingRect().center()
        target = photo.mapToScene(
            center + QPointF(-0.26 * rig.width(), 0.18 * rig.height())
        )
        x, y = rig.property("points").toVariant()[0]
        assert (rig.mapToScene(QPointF(x, y)) - target).manhattanLength() < 1
        # Check the actual white wrist on the dark test image, too.
        pixels = d.window.grabWindow()
        assert pixels.pixelColor(target.toPoint()).green() > 160
    assert worker.messages[-1][0] == "hand-preview"
    assert not feed([])["panels"]
    assert d.images.hands
    QTest.qWait(40)
    with pytest.raises(AssertionError):
        item(d.window, "leftHandWire")
    d.hands.expire(d.hands.last + 351)
    assert d.images.hands is None and not d.hands.preview["frame"]


def test_capture_needs_time_and_freezes_the_corresponding_frame(mirror):
    d, _, feed = mirror
    feed([LEFT])
    d.hands.record("auto")
    for _ in range(12):
        state = feed([LEFT, RIGHT])
        assert not state["captured"]
    assert state["progress"] < 1
    saved = feed([RIGHT, LEFT], value=117)
    assert saved["captured"] and d.hands.captured == LEFT.shape + RIGHT.shape
    assert feed([], value=42) == saved
    assert d.images.hands.pixelColor(0, 0).red() == 117
    d.hands.record("auto")
    assert feed([], value=42)["frame"] > saved["frame"]
    assert d.images.hands.pixelColor(0, 0).red() == 42
    d.stop()
    assert d.images.hands is None and not d.hands.testing


def test_stale_preview_cannot_reappear_or_supply_a_command(mirror):
    d, worker, feed = mirror
    original = d.hands.preview_serial
    state = feed([LEFT])
    assert feed([RIGHT], age=400) == state
    # A live packet already in the pipe when preview started has no pixels.
    # It cannot move the rig off the still-visible preview or seed capture.
    d.handle("hand", (d.hands.last + 1, [RIGHT]))
    d.handle("frame", (d.hands.last, None, "No face", None))
    assert d.hands.preview == state and list(d.frame_times) == [d.hands.last]
    assert feed([RIGHT], age=100) == state
    click_control(d, "calibrateGaze")
    assert worker.messages[-1] == ("hand-preview", 0)
    assert d.devices.camera and not d.hands.testing and d.images.hands is None
    feed([], serial=original)
    feed([], step=100, serial=original)
    assert not d.session.hand.neutral
    click_control(d, "calibrateHands")
    click_control(d, "previewHands")
    assert worker.messages[-1] == ("hand-preview", d.hands.preview_serial)
    assert not feed([LEFT], serial=original)["frame"]
    assert "right" in feed([RIGHT])["panels"]
    click_control(d, "previewHands")
    assert d.images.hands is None


def test_mirror_reports_the_processed_hand_rate_and_resets_it_on_exit(mirror):
    d, _, feed = mirror
    for _ in range(12):
        feed([LEFT], step=50)
    assert item(d.window, "handRate").property("text") == "20 fps"
    click_control(d, "previewHands")
    assert not d.frame_times and d.live["fps"] == 0


def test_camera_unplugged_at_start_leaves_hand_preview(workspace, monkeypatch):
    d = workspace
    d.devices.cameras = [{"id": "cam", "path": "/dev/video0", "label": "Test"}]
    d.devices.models.update(gaze="ready", hands="ready")
    d.stateChanged.emit()
    click_control(d, "navCalibration")
    click_control(d, "calibrateHands")
    assert item(d.window, "previewHands").property("text") == "Preview hands"
    monkeypatch.setattr(workers, "cameras", list)
    click_control(d, "previewHands")
    assert not d.hands.testing and not d.devices.active
    assert d.message["kind"] == "error"
    assert item(d.window, "previewHands").property("text") == "Refresh devices"


def test_hand_reader_failure_exits_preview_and_clears_image(mirror):
    d, worker, feed = mirror
    feed([LEFT])
    worker.events_to_send.append(("hands", 0, False, "Check the hand model."))
    d.pump()
    assert not d.hands.testing and d.images.hands is None
    assert d.devices.camera and not d.devices.hands
    assert d.message["text"] == "Check the hand model."
    assert worker.messages[-1] == "hand-camera" and d.mirror


def test_installing_hand_model_during_gaze_uses_the_existing_camera(workspace):
    d = workspace
    d.edit("level", 3)
    mock_calibration(d)
    d.devices.active["camera"] = worker = StubWorker()
    click_control(d, "calibrateHands")
    assert item(d.window, "previewHands").property("text") == "Get hand model"
    d.devices.models["hands"] = "ready"
    d.handle("installed", ("hands",))
    click_control(d, "previewHands")
    serial = d.hands.preview_serial
    assert worker.messages == [
        "hand-camera",
        "hide",
        ("hands", 1, True),
        ("hand-preview", serial),
    ]
    worker.events_to_send.extend(
        [
            ("hands", 1, True, ""),
            ("hand", bridge.now_ms(), [LEFT], (16, 9, bytes(16 * 9 * 3)), serial),
        ]
    )
    d.pump()
    assert d.images.hands and d.hands.testing and not d.can_request
    click_control(d, "previewHands")
    assert d.can_request and not worker.closed and not d.images.hands


def test_idle_mirror_uses_full_view_without_starting_hands():
    frame = np.zeros((90, 160, 3), np.uint8)
    frame[:, :10, 2] = 255
    messages = []
    commands = ["hand-camera"]

    def send(packet):
        messages.append(packet)
        if packet[0] == "frame":
            commands.append("stop")

    def read_face(image):
        assert image.shape == (63, 63, 3)
        return None, "Waiting"

    workers.stream_camera(
        SimpleNamespace(
            send=send, poll=lambda: bool(commands), recv=lambda: commands.pop(0)
        ),
        SimpleNamespace(grab=lambda: True, retrieve=lambda: (True, frame)),
        {"id": "camera"},
        20,
        read_face,
        framing="close",
    )
    assert [m[0] for m in messages] == ["camera", "frame"]
    width, height, pixels = messages[-1][-1]
    assert (width, height) == (416, 234)
    assert pixels[-3:] == bytes([255, 0, 0])


def test_idle_page_never_starts_the_camera_and_drops_pixels_on_exit(workspace):
    d = workspace
    click_control(d, "navCalibration")
    click_control(d, "calibrateHands")
    assert item(d.window, "handCamera").isVisible()
    assert not d.devices.active and not d.mirror
    d.devices.active["camera"] = worker = StubWorker()
    d.devices.camera = ("cam", 1280, 720, "close")
    d.handle("camera", d.devices.camera)
    assert d.hands.on_page and worker.messages == ["hand-camera"]
    picture = (16, 9, bytes(16 * 9 * 3))
    d.frame(bridge.now_ms(), None, "", picture)
    assert d.images.preview and not d.hands.testing
    click_control(d, "handCameraToggle")
    assert not d.images.preview and worker.messages[-1] == "hide"
    click_control(d, "handCameraToggle")
    assert worker.messages[-1] == "hand-camera"
    d.frame(bridge.now_ms(), None, "", picture)
    click_control(d, "calibrateGaze")
    assert not d.hands.on_page and not d.mirror and not d.images.preview
    assert worker.messages[-1] == "hide"


def test_cards_identify_recognized_and_capturable_poses(mirror):
    d, _, feed = mirror
    feed([RIGHT])
    right = item(d.window, "rightPose")
    left = item(d.window, "leftPose")
    assert right.property("title") == "Closed fist"
    assert "Recognized" in right.property("status")
    assert left.property("status") == "Waiting"
    assert feed([LEFT])["capturable"] == ["auto", "either", "left"]
    assert left.property("status") == "Ready to capture"
    item(d.window, "poseHands").setProperty("currentIndex", 4)
    assert left.property("status") == "Check hand choice"
    assert feed([LEFT, RIGHT])["capturable"] == ["auto", "both"]
    assert left.property("title") == "Two-hand pose"
    assert left.property("status") == "Ready to capture"
    assert not feed([LEFT, replace(RIGHT, side="")])["capturable"]
    assert right.property("status") == "Side unclear"
    assert not feed([replace(LEFT, shape=[])])["capturable"]
    assert left.property("status") == "Show whole hand"
