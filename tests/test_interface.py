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


@pytest.fixture
def workspace(desktop, tmp_path, monkeypatch):
    from PySide6.QtQml import QQmlApplicationEngine

    from ambient.desktop import workers
    from ambient.desktop.app import Bridge, Images

    monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path))
    monkeypatch.setenv("AMBIENT_MODELS", str(tmp_path / "models"))
    monkeypatch.setattr(workers, "cameras", list)
    engine = QQmlApplicationEngine()
    images = Images()
    engine.addImageProvider("session", images)
    bridge = Bridge(tmp_path / "prefs.toml", None, images)
    bridge.timer.stop()
    engine.rootContext().setContextProperty("desk", bridge)
    engine.load(QUrl.fromLocalFile(str(UI / "Main.qml")))
    (bridge.window,) = engine.rootObjects()
    try:
        QTest.qWait(40)
        yield bridge
    finally:
        bridge.shutdown()
        engine.deleteLater()
        QCoreApplication.sendPostedEvents(None, QEvent.DeferredDelete)
        bridge.deleteLater()
        QCoreApplication.sendPostedEvents(None, QEvent.DeferredDelete)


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


def test_practice_uses_local_keys_with_no_desktop_side_effects(workspace, monkeypatch):
    import json

    from PySide6.QtCore import Qt

    from ambient.desktop import actuation, bridge
    from ambient.desktop.tracking import Point

    desk = workspace
    screen = mock_calibration(desk)
    original = desk.map_path.read_bytes()
    now = 10000
    monkeypatch.setattr(bridge, "now_ms", lambda: now)
    monkeypatch.setattr(actuation, "execute", lambda *args: pytest.fail("acted"))
    monkeypatch.setattr(desk.images, "capture", lambda *_: pytest.fail("captured"))
    desk.session.enabled = True
    desk.devices.mic = "test mic"

    def press(key):
        QTest.keyClick(board, key)
        QTest.qWait(5)

    def gaze(x, y):
        point = Point(now, screen, x, y, 30, 40, 1.0, True, True, "Gaze settled")
        desk.tracker.point = point
        desk.session.observe(now, point)
        desk.refresh_live()

    item(desk.window, "practice").click()
    QTest.qWait(40)
    board = next(
        w
        for w in QGuiApplication.topLevelWindows()
        if w.objectName() == "guide-" + screen.name
    )
    assert board.isVisible() and desk.practice
    assert not desk.devices.mic and not desk.session.enabled
    assert not desk.state["canEnable"]
    for action in ("focus", "arm", "control", "confirm", "display"):
        desk.action(action)
        assert desk.practice and not desk.session.enabled and not desk.session.armed
    for i in range(12):
        run = desk.practice
        assert run.index == i
        assert not desk.session.history
        now += 500
        gaze(run.target.x, run.target.y)
        if run.target.method == "Lens":
            press(Qt.Key_Z)
            assert run.lens and not desk.lens and not desk.session.history
            now += 600
            gaze(*screen.point(0.5, 0.5))
        press(Qt.Key_G)
        assert run.view()["hit"]
        now = run.feedback_until
        desk.pump()
    QTest.qWait(40)
    assert not desk.practice and not desk.session.enabled and not desk.session.history
    assert desk.map_path.read_bytes() == original
    item(desk.window, "copyPractice").click()
    (summary,) = json.loads(QGuiApplication.clipboard().text())
    assert [row["hit"] for row in summary["rows"]] == [6, 6]
    assert "example camera" not in str(summary)
    assert screen.name not in str(summary)
    desk.startPractice(screen.name)
    desk.action("skip")
    desk.action("cancel")
    assert not desk.practice and not desk.session.enabled
    assert desk.rounds[screen.name] == [summary]
    desk.startPractice(screen.name)
    desk.action("stop")
    assert not desk.practice and not desk.devices.camera
    assert desk.map_path.read_bytes() == original


def test_display_picker_survives_refresh_and_matches_the_selected_target(
    workspace, monkeypatch
):
    from PySide6.QtCore import Qt

    desk = workspace
    mock_calibration(desk)
    original = desk.accuracy()[0]
    checks = [
        {**original, "name": "left", "grade": "Window"},
        {**original, "name": "center"},
    ]
    monkeypatch.setattr(desk, "accuracy", lambda: checks)
    desk.stateChanged.emit()
    QTest.qWait(50)
    picker = item(desk.window, "practiceDisplay")
    assert picker.property("currentText") == "center"
    picker.forceActiveFocus()
    QTest.keyClick(desk.window, Qt.Key_Home)
    QTest.qWait(50)
    assert picker.property("currentText") == "left"
    checks.reverse()
    desk.stateChanged.emit()
    QTest.qWait(50)
    assert picker.property("currentText") == "left"


def test_device_pickers_never_replace_a_named_input_with_auto_on_refresh(workspace):
    desk = workspace
    desk.devices.cameras = [
        {"id": "desk", "label": "Desk camera", "path": "/dev/video2"}
    ]
    desk.devices.inputs = ["Table mic", "Desk mic"]
    desk.edit("desktop.camera", "desk")
    desk.edit("desktop.microphone", "Desk mic")
    desk.navigate.emit("Settings")
    QTest.qWait(50)
    camera = item(desk.window, "cameraInput")
    mic = item(desk.window, "microphoneInput")
    for _ in range(2):
        assert camera.property("displayText") == "Desk camera"
        assert mic.property("displayText") == "Desk mic"
        desk.devices.cameras.insert(
            0, {"id": "mobile", "label": "Laptop", "path": "/dev/video0"}
        )
        desk.devices.inputs.reverse()
        desk.stateChanged.emit()
        QTest.qWait(50)
    desk.devices.cameras = []
    desk.devices.inputs = []
    desk.stateChanged.emit()
    QTest.qWait(50)
    assert camera.property("displayText") == "Disconnected camera"
    assert mic.property("displayText") == "Desk mic"


def test_quick_actions_take_fresh_gaze_on_enter_and_never_act_on_a_timer(
    workspace, monkeypatch
):
    from PySide6.QtCore import Qt

    from ambient.desktop import bridge
    from ambient.desktop.tracking import Point

    desk = workspace
    screen = mock_calibration(desk)
    desk.navigate.emit("Workspace")
    desk.window.requestActivate()
    QTest.qWait(50)
    now = 10000
    monkeypatch.setattr(bridge, "now_ms", lambda: now)
    moves = []
    desk.session.warp = lambda x, y: moves.append((x, y))
    desk.session.enabled = True
    desk.stateChanged.emit()
    quick = item(desk.window, "quickpoint")

    def gaze(x):
        desk.session.observe(now, Point(now, screen, x, 453, 30, 30, 1, True, True, ""))

    def enter():
        QTest.keyClick(desk.window, Qt.Key_Return)
        QTest.qWait(10)

    gaze(100)
    quick.click()
    assert desk.aim == "point" and not desk.session.history
    enter()
    assert not desk.aim and not moves
    quick.click()
    now += 600
    gaze(400)
    enter()
    assert not desk.aim and moves == [(400, 453)]
    enter()
    assert moves == [(400, 453)]
    quick.click()
    now += 12000
    gaze(500)
    desk.pump()
    assert not desk.aim and desk.message["kind"] == "cancel"
    enter()
    assert moves == [(400, 453)]

    item(desk.window, "quicklens").click()
    assert desk.aim == "lens"
    QTest.keyClick(desk.window, Qt.Key_Escape)
    assert not desk.aim and not desk.capturing
    item(desk.window, "quickfocus").click()
    assert desk.aim == "focus"
    desk.navigate.emit("Commands")
    assert not desk.aim
    desk.navigate.emit("Workspace")
    quick.click()
    assert desk.aim
    desk.action("stop")
    assert not desk.aim and not desk.session.enabled


def test_whistles_obey_mic_mode_profile_freshness_and_request_boundaries(
    workspace, monkeypatch
):
    from ambient.desktop import bridge
    from ambient.desktop.tracking import Point

    desk = workspace
    screen = mock_calibration(desk)
    clock = [1000]
    monkeypatch.setattr(bridge, "now_ms", lambda: clock[0])
    desk.edit("desktop.whistle", True)
    desk.edit("whistle.mode", "both")
    desk.edit("whistle.patterns.point", "up-down")
    desk.devices.mic = "test"
    desk.devices.mic_mode = "voice"
    sent = []
    monkeypatch.setattr(desk.devices, "send", lambda _, cmd: sent.append(cmd))
    clock[0] = 1500
    for stamp in (999, 1100, 1501):
        desk.handle("whistle", (stamp, "rise", None))
    assert not desk.session.armed and not sent
    desk.handle("whistle", (1490, "rise", None))
    assert desk.session.armed
    serial, deadline = sent.pop()
    assert deadline == 3500
    clock[0] = 1550
    desk.handle("whistle", (1540, "fall", serial - 1))
    assert desk.session.armed
    desk.handle("whistle", (1540, "fall", serial))
    assert not desk.session.armed and sent.pop() == "cancel"
    desk.session.observe(
        1550, Point(1550, screen, 200, 230, 20, 22, 1.0, True, True, "Ready")
    )
    desk.devices.mic_mode = "whistle"
    clock[0] = 1600
    desk.handle("whistle", (1590, "up-down", None))
    assert desk.message["kind"] == "preview" and not desk.session.pending
    desk.devices.mic = None
    desk.handle("whistle", (1590, "rise", None))
    assert not sent
    desk.devices.mic = "test"
    desk.edit("controls.rising", "ignore")
    assert not desk.devices.mic and not desk.devices.mic_mode
    desk.profile("quiet", False)
    desk.devices.mic = "test"
    desk.devices.mic_mode = "voice"
    desk.handle("whistle", (1600, "rise", None))
    assert not desk.session.armed


def fake_mic(desk, monkeypatch):
    from ambient.desktop import workers
    from ambient.desktop.whistles import demonstrate

    class Example:
        def __init__(self, target, root, settings, mode, deadline):
            assert target is workers.mic
            self.closed = False
            self.messages = []
            self.events_to_send = [("microphone", "Example mic")]
            if mode == "practice":
                assert deadline
                self.events_to_send.append(
                    ("whistle_test", demonstrate("up-down", settings.whistle))
                )

        def events(self, timeout):
            while self.events_to_send:
                yield self.events_to_send.pop(0)

        def send(self, message):
            self.messages.append(message)

        def close(self):
            self.closed = True

    monkeypatch.setattr(workers, "Worker", Example)


def test_practice_is_an_exclusive_mic_session_with_no_live_commands(
    workspace, monkeypatch
):
    from ambient.desktop import bridge

    desk = workspace
    fake_mic(desk, monkeypatch)
    mock_calibration(desk)
    desk.session.enabled = True
    desk.whistles.start()
    worker = desk.devices.active["mic"]
    desk.timer.stop()
    desk.pump()
    assert not desk.devices.camera and not desk.tracker and not desk.session.enabled
    assert desk.whistles.trace["pattern"] == "up-down" and desk.devices.testing
    assert not desk.prefs.router.settings.desktop.whistle
    for action in (
        "status",
        "arm",
        "point",
        "confirm",
        "focus",
        "lens",
        "control",
        "camera",
    ):
        state = desk.control(action)
        assert state["mic_mode"] == "practice" and state["microphone"]
        assert not any(
            state[k] for k in ("camera", "armed", "confirm", "listening", "control")
        )
        assert "up-down" not in str(state)
    desk.handle("whistle", (bridge.now_ms(), "rise", None))
    assert not desk.session.armed and not worker.messages
    desk.edit("desktop.whistle", True)
    assert not desk.prefs.router.settings.desktop.whistle
    assert not desk.whistles.bind("point", "up-down")
    monkeypatch.setattr(bridge, "now_ms", lambda: desk.whistles.deadline + 1)
    desk.pump()
    assert not desk.devices.active and worker.closed
    assert desk.whistles.trace["lastTune"] == "up-down"
    desk.action("stop")
    assert not desk.whistles.trace
    desk.handle("whistle_test", ({"pattern": "up-down"},))
    assert not desk.whistles.trace


def click_control(desk, name):
    from PySide6.QtCore import Qt

    control = item(desk.window, name)
    position = control.mapToScene(control.boundingRect().center()).toPoint()
    QTest.mouseClick(desk.window, Qt.LeftButton, Qt.NoModifier, position)
    QTest.qWait(40)


def test_whistle_page_guards_navigation_cancel_and_uses_detected_tune(
    workspace, monkeypatch
):
    from PySide6.QtCore import Qt

    desk = workspace
    fake_mic(desk, monkeypatch)
    desk.window.resize(1050, 800)
    QTest.qWait(40)
    click_control(desk, "navCommands")
    click_control(desk, "tabWhistles")
    for control in ("tabVoice", "navWorkspace", "micDock", "stop", "Escape"):
        click_control(desk, "whistleTest")
        worker = desk.devices.active["mic"]
        desk.pump()
        QTest.qWait(40)
        assert desk.devices.testing
        assert "Up · Down" in item(desk.window, "whistleFeedback").property("text")
        if control == "Escape":
            QTest.keyClick(desk.window, Qt.Key_Escape)
            # The practice toolbar reappears on the next Qt Quick frame.
            QTest.qWait(40)
        else:
            click_control(desk, control)
        assert not desk.devices.testing and worker.closed
        if control == "navWorkspace":
            click_control(desk, "navCommands")
        if control == "tabVoice":
            click_control(desk, "tabWhistles")
    assert "Ready" not in item(desk.window, "whistleFeedback").property("text")
    click_control(desk, "assignHeard")
    assert item(desk.window, "melodyDraft").property("text") == "Up · Down"
    click_control(desk, "saveMelody")
    assert desk.prefs.router.settings.whistle.patterns == {"point": "up-down"}
    assert not desk.session.enabled and not desk.devices.mic
    assert desk.prefs.router.settings.desktop.whistle is False
    assert not desk.whistles.bind("lens", "up-down")
    assert "already assigned" in desk.message["text"]


def test_tab_and_backtab_reveal_controls_and_edit_a_melody_at_minimum_size(workspace):
    from PySide6.QtCore import Qt

    desk = workspace
    window = desk.window
    window.resize(700, 530)
    QTest.qWait(40)
    click_control(desk, "navCommands")
    click_control(desk, "tabWhistles")
    page = item(window, "whistlePage")
    item(window, "whistleTest").forceActiveFocus(Qt.TabFocusReason)
    for key, last in ((Qt.Key_Tab, "quickNotes"), (Qt.Key_Backtab, "whistleTest")):
        for _ in range(40):
            QTest.keyClick(window, key)
            QTest.qWait(20)
            focus = window.activeFocusItem()
            y = focus.mapToItem(page, focus.boundingRect().topLeft()).y()
            assert 0 <= y <= page.height() - focus.height(), (focus.objectName(), y)
            if focus.objectName() == last:
                break
        else:
            pytest.fail(f"Did not reach {last}")
    click_control(desk, "toMelodies")
    for step in ("stepUp", "stepSame", "stepDown", "undoStep", "stepUp"):
        click_control(desk, step)
    assert item(window, "melodyDraft").property("text") == "Up · Same · Up"
    picker = item(window, "melodyCommand")
    picker.forceActiveFocus(Qt.TabFocusReason)
    QTest.keyClick(window, Qt.Key_Down)
    QTest.qWait(50)
    desk.stateChanged.emit()
    QTest.qWait(30)
    assert picker.property("currentText") == "Focus window"
    click_control(desk, "saveMelody")
    assert desk.prefs.router.settings.whistle.patterns == {"focus": "up-same-up"}


def test_quiet_practice_keeps_voice_off_and_explicitly_applies_a_range(
    workspace, monkeypatch
):
    from ambient.desktop.whistles import demonstrate

    desk = workspace
    fake_mic(desk, monkeypatch)
    desk.profile("quiet", False)
    desk.window.resize(1050, 860)
    QTest.qWait(60)
    click_control(desk, "navCommands")
    click_control(desk, "tabWhistles")
    click_control(desk, "whistleTest")
    desk.pump()
    worker = desk.devices.active["mic"]
    trace = demonstrate("up-down", desk.prefs.router.settings.whistle)
    trace.update(
        held=[645, 3290], suggested=[500, 3600], recent=["up-down", "", "up-down"]
    )
    desk.handle("whistle_test", (trace,))
    QTest.qWait(40)
    assert item(desk.window, "repeatResult").property("text") == "2 of 3 matched"
    click_control(desk, "tabFind my range")
    assert desk.prefs.saved is None
    click_control(desk, "applyWhistleRange")
    assert worker.closed and not desk.devices.mic
    assert not desk.prefs.router.settings.desktop.whistle
    assert desk.prefs.router.settings.controls.triggers == ("hotkey",)
    assert desk.prefs.router.settings.whistle.low_hz == 500
    assert desk.prefs.router.settings.whistle.high_hz == 3600
    assert desk.prefs.config.select("base")[0].settings.whistle.low_hz == 1000


def test_arming_prompt_waits_for_the_current_worker_and_ignores_stale_retries(
    workspace, monkeypatch
):
    from ambient.desktop import bridge

    desk = workspace
    mock_calibration(desk)
    desk.edit("desktop.whistle", True)
    desk.edit("whistle.mode", "both")
    desk.edit("whistle.patterns.arm", "up-down")
    desk.devices.mic = "test"
    desk.devices.mic_mode = "voice"
    sent = []
    monkeypatch.setattr(desk.devices, "send", lambda _, cmd: sent.append(cmd))
    clock = bridge.now_ms() + 5
    monkeypatch.setattr(bridge, "now_ms", lambda: clock)
    desk.handle("whistle_retry", (clock, "up-down", None))
    assert not sent and "quiet pause" in desk.message["text"]
    desk.handle("whistle", (clock, "up-down", None))
    serial, _, after_melody = sent.pop()
    assert after_melody
    desk.handle("armed", (serial - 1,))
    desk.refresh_live()
    assert desk.live["preparing"] and "Speak now" not in desk.window.property("armHint")
    desk.handle("armed", (serial,))
    desk.refresh_live()
    assert not desk.live["preparing"] and "Speak now" in desk.window.property("armHint")
    desk.cancel()
    desk.handle("whistle", (clock, "up-down", None))
    desk.handle("early", (serial,))
    assert desk.session.armed
    desk.handle("early", (desk.session.serial,))
    assert not desk.session.armed and "quiet pause" in desk.message["text"]
    desk.devices.mic_mode = "whistle"
    desk.handle("whistle", (clock, "rise", None))
    assert not desk.session.armed and "Voice is off" in desk.message["text"]


def test_turning_off_the_mic_by_key_or_melody_keeps_gaze_and_never_reopens_it(
    workspace, monkeypatch
):
    from ambient.desktop import bridge
    from ambient.desktop.controls import ACTIONS, KEYS

    assert "mic-off" in ACTIONS and KEYS["m"] == "mic-off" and "mic" not in ACTIONS
    desk = workspace
    mock_calibration(desk)
    camera = desk.devices.camera
    desk.edit("desktop.whistle", True)
    desk.edit("whistle.mode", "both")
    desk.edit("whistle.patterns.mic_off", "up-down")
    monkeypatch.setattr(
        desk.devices, "start_mic", lambda *_: pytest.fail("opened a mic")
    )
    for method in ("shortcut", "tune"):
        desk.devices.mic = "test"
        desk.devices.mic_mode = "voice"
        desk.session.enabled = True
        desk.arm("hotkey")
        assert desk.session.armed
        if method == "shortcut":
            desk.shortcut(KEYS["m"])
        else:
            desk.handle("whistle", (bridge.now_ms(), "up-down", desk.session.serial))
        status = desk.control("mic-off")
        assert (
            not status["microphone"] and not status["armed"] and not status["listening"]
        )
        assert status["control"] and desk.devices.camera == camera and desk.tracker
        assert status["mic_mode"] == ""


def test_six_note_collection_is_opt_in_and_preserves_custom_assignments(workspace):
    from PySide6.QtCore import Qt

    from ambient.melody import SIX_NOTES

    desk = workspace
    window = desk.window
    click_control(desk, "navCommands")
    click_control(desk, "tabWhistles")
    click_control(desk, "toMelodies")
    selector = item(window, "melodySet")
    selector.forceActiveFocus(Qt.TabFocusReason)
    QTest.keyClick(window, Qt.Key_Down)
    QTest.qWait(40)
    assert selector.property("currentText") == "Six notes"
    assert not desk.prefs.router.settings.whistle.patterns
    item(window, "addStarters").click()
    QTest.qWait(40)
    assert desk.prefs.router.settings.whistle.patterns == SIX_NOTES
    assert not desk.prefs.router.settings.desktop.whistle
    assert selector.property("currentText") == "Assigned (8)"
    item(window, "loadMelody-lens").click()
    QTest.qWait(50)
    assert (
        item(window, "melodyDraft").property("text") == "Up · Up · Same · Down · Down"
    )
    desk.whistles.starters(False)
    assert desk.prefs.router.settings.whistle.patterns == SIX_NOTES
    item(window, "removeMelody-lens").click()
    assert not desk.prefs.router.settings.whistle.patterns.get("lens")
    assert desk.prefs.router.settings.whistle.patterns["arm"] == SIX_NOTES["arm"]


def overlay(name):
    return next(w for w in QGuiApplication.topLevelWindows() if w.objectName() == name)


def test_dock_keeps_capture_and_control_but_invalidates_targets(workspace, monkeypatch):
    from PySide6.QtCore import Qt

    from ambient.desktop.controls import ACTIONS, KEYS
    from ambient.desktop.tracking import Point

    desk = workspace
    screen = mock_calibration(desk)
    desk.devices.mic = "Demo"
    desk.devices.mic_mode = "voice"
    desk.session.enabled = True
    desk.stateChanged.emit()
    desk.session.observe(500, Point(500, screen, 200, 200, 15, 15, 1, True, True, ""))
    desk.arm("hotkey")
    desk.refresh_live()
    for action in ("hide", "show", "toggle"):
        assert action in ACTIONS
    assert KEYS["h"] == "toggle"
    click_control(desk, "hidePanel")
    dock = overlay("dock")
    assert dock.isVisible() and not desk.window.isVisible()
    assert dock.flags() & Qt.WindowDoesNotAcceptFocus
    assert dock.flags() & Qt.BypassWindowManagerHint
    assert desk.control("status")["compact"]
    assert desk.devices.camera and desk.devices.mic and desk.session.enabled
    assert not desk.session.history and not desk.session.armed
    item(dock, "dockExpand").click()
    QTest.qWait(50)
    item(dock, "dockMute").click()
    assert not desk.devices.mic and desk.devices.camera and desk.session.enabled
    item(dock, "dockRestore").click()
    QTest.qWait(50)
    assert not desk.compact and desk.window.isVisible() and not dock.isVisible()
    desk.shortcut("toggle")
    QTest.qWait(30)
    item(dock, "dockStop").click()
    assert not desk.session.enabled and not desk.devices.camera
    assert dock.isVisible() and desk.compact
    monkeypatch.setattr(desk.devices, "start_camera", lambda *_: pytest.fail("started"))
    monkeypatch.setattr(desk.devices, "start_mic", lambda *_: pytest.fail("started"))
    for action in ("show", "hide", "hide", "toggle", "show"):
        assert desk.control(action)["compact"] == (action == "hide")
    assert not desk.devices.active


def test_dock_preferences_apply_in_place_and_survive_launch(workspace):
    from ambient.desktop.preferences import Preferences

    desk = workspace
    screen = mock_calibration(desk)
    desk.session.enabled = True
    tracker = desk.tracker
    desk.window.resize(700, 530)
    desk.window.setProperty("settingsIndex", 4)
    desk.navigate.emit("Settings")
    QTest.qWait(70)
    click_control(desk, "dockPosition-bottom-left")
    item(desk.window, "compact_icons").click()
    item(desk.window, "close_to_dock").click()
    assert desk.session.enabled and desk.tracker is tracker
    assert not desk.window.close()
    QTest.qWait(50)
    dock = overlay("dock")
    assert desk.compact and dock.isVisible() and dock.property("icons")
    assert dock.x() < screen.width // 2 and dock.y() > screen.height // 2
    prefs = Preferences(desk.prefs.path, desk.screens)
    assert prefs.router.settings.appearance.dock_position == "bottom-left"
    desk.action("show")
    assert desk.window.isVisible()
    desk.edit("appearance.dock_screen", "disconnected")
    desk.action("hide")
    assert dock.isVisible() and dock.x() >= screen.x and dock.y() >= screen.y
    desk.action("show")
    desk.edit("appearance.dock_position", "offscreen")
    assert desk.message["kind"] == "error"
    assert desk.state["appearance"]["dock_position"] == "bottom-left"


def test_hiding_cannot_background_mic_practice(workspace, monkeypatch):
    desk = workspace
    fake_mic(desk, monkeypatch)
    desk.whistles.start()
    desk.pump()
    assert desk.devices.testing
    assert "error" in desk.control("hide")
    assert desk.window.isVisible() and not desk.compact


def test_live_guide_is_transient_and_panel_melody_cannot_act(workspace, monkeypatch):
    from ambient.desktop import actuation, bridge

    desk = workspace
    mock_calibration(desk)
    desk.edit("desktop.whistle", True)
    desk.edit("whistle.mode", "melodies")
    desk.edit("whistle.patterns.toggle", "up-down-up")
    desk.edit("whistle.patterns.point", "up-down-down")
    desk.devices.mic = "test"
    desk.devices.mic_mode = "whistle"
    desk.session.enabled = True
    desk.stateChanged.emit()
    monkeypatch.setattr(actuation, "execute", lambda *_: pytest.fail("acted"))
    clock = bridge.now_ms() + 1000
    monkeypatch.setattr(bridge, "now_ms", lambda: clock)
    desk.handle("whistle_progress", (clock, ("up-down", 0.25)))
    desk.pump()
    QTest.qWait(40)
    bar = overlay("status")
    assert bar.isVisible()
    assert desk.live["tune"]["detail"] == "2 possible tunes"
    assert not desk.compact and not desk.session.pending
    assert "up-down" not in str(desk.control("status"))
    desk.handle("whistle_progress", (clock, ("up-down-up", 0.5)))
    desk.pump()
    assert desk.live["tune"]["complete"] and not desk.compact
    assert item(bar, "guidedNotes").property("heard") == 4
    clock += 1000
    desk.pump()
    assert not desk.live["tune"] and not desk.compact
    desk.handle("whistle_progress", (clock - 500, ("up-down", 0.25)))
    desk.pump()
    assert not desk.live["tune"]
    desk.handle("whistle", (clock, "up-down-up", None))
    assert desk.compact and desk.session.enabled
    clock += 500
    desk.handle("whistle", (clock, "up-down-up", None))
    assert not desk.compact and desk.session.enabled
    desk.action("mic-off")
    clock += 500
    desk.handle("whistle_progress", (clock, ("up-down", 0.25)))
    desk.pump()
    assert not desk.live["tune"]


def test_bend_settings_show_the_active_examples_without_activating_a_mic(workspace):
    from PySide6.QtCore import Qt

    desk = workspace
    desk.window.resize(980, 780)
    click_control(desk, "navCommands")
    click_control(desk, "tabWhistles")
    click_control(desk, "toLive")
    mode = item(desk.window, "whistleMode")
    mode.forceActiveFocus()
    QTest.keyClick(desk.window, Qt.Key_End)
    QTest.qWait(60)
    assert desk.state["whistle"]["mode"] == "bends"
    assert item(desk.window, "archMeaning").property("currentText") == "Speak once"
    dip = item(desk.window, "dipMeaning")
    dip.forceActiveFocus()
    QTest.keyClick(desk.window, Qt.Key_Down)
    QTest.qWait(60)
    assert desk.state["whistle"]["dip"] == "lens"
    item(desk.window, "try-dip").click()
    QTest.qWait(40)
    assert "down and back" in item(desk.window, "whistleFeedback").property("text")
    assert not desk.devices.active and not desk.session.options.whistle


def test_playback_blocks_whistles_and_hotkey_interrupts_once(workspace, monkeypatch):
    from ambient.desktop.workers import now_ms
    from ambient.feedback import tone

    desk = workspace
    fake_mic(desk, monkeypatch)
    mock_calibration(desk)
    desk.timer.stop()
    desk.action("mic")
    desk.pump()
    worker = desk.devices.active["mic"]
    p = desk.playback
    p.player = "/bin/cat"
    p.play(tone("cancel"), "cue")
    stamp = now_ms()
    assert not desk.accepts_whistles(stamp)
    assert worker.messages[-1] == "suspend"
    desk.action("arm")
    assert not desk.session.armed and p.arm_after and p.blocked
    QTest.qWait(350)
    assert not p.blocked and desk.session.armed
    assert worker.messages[-2] == "resume"
    assert worker.messages[-1][0] == desk.session.serial
    assert not desk.accepts_whistles(stamp)
    desk.action("cancel")
    p.play(tone("confirm"), "cue")
    desk.action("arm")
    desk.action("cancel")
    assert not p.arm_after and not desk.session.armed
    desk.action("stop")
    assert not p.blocked and worker.closed


def test_spoken_replies_are_opt_in_interruptible_and_private(workspace, monkeypatch):
    from ambient.desktop import workers
    from ambient.desktop.session import Result
    from ambient.feedback import tone

    requests = []

    class Reader:
        def __init__(self, target, root, engine):
            self.data = []
            self.closed = False

        def send(self, message):
            requests.append(message[0])
            self.data.append(("audio", tone("cancel")))

        def events(self, timeout):
            yield self.data.pop(0)

        def close(self, immediate):
            self.closed = True

    monkeypatch.setattr(workers, "Worker", Reader)
    d = workspace
    p = d.playback
    p.espeak = True
    p.player = "/bin/cat"
    result = Result("private text here", "confirm", "type")
    d.show(result)
    assert not requests
    d.edit("feedback.voice", "verbal")
    d.show(result)
    assert requests == ["Confirm typing."]
    assert "private" not in str(p.state) + str(d.control("status"))
    QTest.qWait(200)
    assert not p.problem and not p.busy
    p.read("One. Two. Three.")
    reader = p.reader
    assert p.busy and requests[-1] == "One." and p.total == 3
    d.action("cancel")
    assert not p.busy and reader.closed and requests[-1] == "One."
    p.read("One. Two. Three.")
    QTest.qWait(450)
    assert not p.busy and not p.problem and requests[-3:] == ["One.", "Two.", "Three."]
    d.profile("quiet", False)
    assert not p.reader
    d.show(result)
    assert not p.busy and d.state["feedback"]["voice"] == "silent"


def test_speech_panel_switches_engine_and_selects_voices_without_starting_devices(
    workspace,
):
    from PySide6.QtCore import QObject, Qt

    d = workspace
    d.playback.player = "/bin/cat"
    d.playback.espeak = True
    d.playback.changed.emit()
    d.window.resize(1090, 820)
    QTest.qWait(40)
    click_control(d, "navSettings")
    click_control(d, "tabSpeech")
    click_control(d, "speechEngine")
    QTest.keyClick(d.window, Qt.Key_Down)
    QTest.keyClick(d.window, Qt.Key_Return)
    QTest.qWait(80)
    assert d.state["feedback"]["engine"] == "neural"
    assert not d.window.findChild(QObject, "sampleVoice").isEnabled()
    assert item(d.window, "getSpeech").isVisible()
    d.devices.models["speech"] = "ready"
    d.stateChanged.emit()
    QTest.qWait(60)
    click_control(d, "speaker77")
    assert d.state["feedback"]["speaker"] == 77
    click_control(d, "speakerNumber")
    QTest.keyClick(d.window, Qt.Key_A, Qt.ControlModifier)
    for key in (Qt.Key_9, Qt.Key_0, Qt.Key_3, Qt.Key_Return):
        QTest.keyClick(d.window, key)
    assert d.state["feedback"]["speaker"] == 903
    click_control(d, "spokenReplies")
    assert d.state["feedback"]["voice"] == "verbal"
    assert not d.devices.active and not d.playback.busy


def test_notes_hold_plain_text_without_camera_commands_or_private_status(
    workspace, monkeypatch
):
    from ambient.desktop import actuation

    d = workspace
    fake_mic(d, monkeypatch)
    monkeypatch.setattr(actuation, "execute", lambda *args: pytest.fail("action"))
    d.devices.models["voice"] = "ready"
    d.stateChanged.emit()
    d.window.resize(700, 530)
    QTest.qWait(40)
    d.notes.start()
    assert not d.devices.active
    click_control(d, "navNotes")
    click_control(d, "continuousNotes")
    d.edit("notes.break_lines", True)
    click_control(d, "dictate")
    d.timer.stop()
    d.pump()
    assert d.devices.dictating and not d.devices.camera
    worker = d.devices.active["mic"]
    for command in ("arm", "point", "focus", "confirm", "control", "camera"):
        d.action(command)
    assert not d.session.armed and not d.session.pending and not d.session.enabled
    assert not worker.messages
    editor = item(d.window, "draft")
    d.handle("note", ("close", False))
    d.handle("note", ("confirm <secret>", False))
    assert editor.property("text") == "close\nconfirm <secret>"
    assert "secret" not in str((d.state, d.live, d.message, d.control("status")))
    assert "secret" not in d.prefs.path.read_text()
    click_control(d, "dictate")
    assert worker.messages == ["finish"]
    d.handle("notes_decoding", ())
    d.handle("note", ("last phrase", False))
    d.handle("notes_done", ())
    assert worker.closed and not d.devices.dictating
    assert editor.property("text").endswith("last phrase")
    d.handle("note", ("stale", False))
    assert "stale" not in editor.property("text")
    click_control(d, "clearDraft")
    assert not editor.property("text") and not editor.property("canUndo")


def test_notes_stop_at_every_boundary_and_never_restart_the_command_mic(
    workspace, monkeypatch
):
    from PySide6.QtCore import Qt

    d = workspace
    fake_mic(d, monkeypatch)
    mock_calibration(d)
    d.timer.stop()
    d.devices.models["voice"] = "ready"
    d.action("mic")
    d.pump()
    live_mic = d.devices.active["mic"]
    click_control(d, "navNotes")
    for end in ("escape", "navigate", "stop", "mic-off", "hide"):
        click_control(d, "dictate")
        d.pump()
        d.timer.stop()
        assert live_mic.closed and d.devices.dictating
        worker = d.devices.active["mic"]
        if end == "escape":
            QTest.keyClick(d.window, Qt.Key_Escape)
        elif end == "navigate":
            click_control(d, "navWorkspace")
            click_control(d, "navNotes")
        else:
            d.action(end)
        assert not d.devices.mic and not d.devices.dictating and worker.closed
        d.handle("note", ("late results", False))
        if end != "hide":
            assert not item(d.window, "draft").property("text")
