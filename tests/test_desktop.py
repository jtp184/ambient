"""Regressions that need the live desktop policy, independent of X11 or sensors."""

from dataclasses import replace
from types import SimpleNamespace

import pytest

from ambient.desktop import actuation, workers
from ambient.desktop.mapping import Screen
from ambient.desktop.preferences import Preferences
from ambient.desktop.session import Lens, Session
from ambient.desktop.tracking import Point

SCREEN = Screen("DP-1", -1080, 120, 1080, 1920)
POINT = Point(1000, SCREEN, -680, 700, 50, 65, 1.0, True, True, "On target")


def session_for(tmp_path, **options):
    prefs = Preferences(tmp_path / "ambient.toml", [SCREEN])
    prefs.edit({"level": 3, **{f"desktop.{k}": v for k, v in options.items()}})
    moves = []
    session = Session(prefs, lambda x, y: moves.append((x, y)), set)
    session.observe(POINT.ms, POINT)
    return session, moves


def test_new_session_must_opt_in_and_gaze_loss_invalidates_the_last_point(tmp_path):
    session, moves = session_for(tmp_path)
    assert session.manual(1000, "point").kind == "preview"
    assert not moves
    session.enabled = True
    session.observe(1010, None)
    with pytest.raises(ValueError, match="Hold your gaze"):
        session.manual(1020, "point")
    assert not moves
    session.observe(1030, replace(POINT, ms=1030))
    session.manual(1040, "point")
    assert moves == [(-680, 700)]
    session.clear()
    assert not session.enabled and not session.point(1040)


def test_second_zoom_preserves_original_screen_coordinates_and_crop():
    lens = Lens.around(POINT)
    top_left = lens.project(replace(POINT, x=SCREEN.x, y=SCREEN.y))
    zoom = Lens.around(top_left, parent=lens)
    assert zoom.factor == 16
    assert (zoom.left, zoom.top) == (lens.left, lens.top)
    center = zoom.project(replace(POINT, x=-540, y=1080))
    assert center.x == zoom.left + zoom.width / 2
    assert center.y == zoom.top + zoom.height / 2
    assert center.rx == POINT.rx * zoom.width / SCREEN.width
    assert not zoom.project(replace(POINT, screen=replace(SCREEN, name="DP-2")))


def test_command_uses_original_speech_target_and_fresh_confirmation(
    tmp_path, monkeypatch
):
    monkeypatch.setattr(actuation, "current_window", lambda p: None)
    session, moves = session_for(tmp_path)
    session.enabled = True
    serial, _ = session.arm(1000, "hotkey")
    session.observe(1090, replace(POINT, ms=1090, x=-300))
    session.onset(1100, 1010, serial)
    assert session.final(1300, serial, "point here").kind == "confirm"
    assert session.confirm(1310).kind == "cancel"
    assert not moves
    session.observe(1400, replace(POINT, ms=1400))
    serial, _ = session.arm(1400, "hotkey")
    session.onset(1410, 1410, serial)
    session.final(1500, serial, "point here")
    assert session.confirm(2000).kind == "cancel"
    assert not moves


def test_gesture_needs_release_after_prompt_and_continuous_hold(tmp_path, monkeypatch):
    monkeypatch.setattr(actuation, "current_window", lambda p: None)
    session, _ = session_for(tmp_path, confirm_gesture=True)
    session.enabled = True
    serial, _ = session.arm(1000, "whistle")
    session.onset(1000, 1000, serial)
    session.final(1100, serial, "pause")

    def hand(stamp, label="Thumb_Up"):
        return session.hand_command(stamp, stamp, label) == "confirm"

    assert not any(hand(t, "None") for t in (900, 1000))
    assert not any(hand(t) for t in range(1100, 1900, 100))
    assert not any(hand(t, "None") for t in (1900, 2000))
    assert not any(hand(t) for t in range(2100, 2500, 100))
    assert not hand(2800)  # interrupted camera
    assert not any(hand(t, "None") for t in (2900, 3000))
    assert not any(hand(t) for t in range(3100, 3700, 100))
    assert hand(3700)
    assert not hand(3800)
    up = [SimpleNamespace(category_name="Thumb_Up", score=0.9)]
    assert workers.hand_label([up, up]) == "Unknown"
    assert workers.hand_label([up]) == "Thumb_Up"


def test_sensitive_commands_reject_gestures_and_changed_windows(tmp_path, monkeypatch):
    window = actuation.Window(
        1, 1, (0, 0, 1080, 1920), (400, 580), (-1080, 120, 1080, 1920)
    )
    monkeypatch.setattr(actuation, "current_window", lambda p: window)
    session, _ = session_for(tmp_path, confirm_gesture=True, allow_close=True)
    session.enabled = True
    serial, _ = session.arm(1000, "hotkey")
    session.onset(1020, 1010, serial)
    assert session.final(1100, serial, "close").kind == "confirm"
    assert not session.gesture_allowed
    monkeypatch.setattr(actuation, "current_window", lambda p: replace(window, xid=2))
    assert session.confirm(1200).kind == "cancel"
    assert not session.pending


def test_framing_keeps_native_eye_pixels_and_separate_calibrations(tmp_path):
    import numpy as np

    from ambient.desktop.preferences import calibration_path

    frame = np.empty((1080, 1920, 3), dtype=np.uint8)
    paths = set()
    for name, width in (("wide", 1920), ("center", 1080), ("close", 756)):
        view = workers.camera_view(frame, name)
        assert view.shape == (min(width, 1080), width, 3)
        assert np.shares_memory(view, frame)
        view[view.shape[0] // 2, width // 2] = width // 10
        assert np.all(frame[540, 960] == width // 10)
        camera = ("webcam", 1920, 1080, name)
        paths.add(calibration_path(tmp_path / "config.toml", [SCREEN], camera))
    assert len(paths) == 3


def test_only_automatic_camera_falls_back_after_undecodable_stream(monkeypatch):
    import cv2
    import numpy as np

    from ambient.settings import Desktop

    devices = [dict(path=p, id=p) for p in ("metadata", "camera")]
    attempted, released = [], []

    class Capture:
        def __init__(self, path, backend):
            attempted.append(path)
            self.path = path

        def isOpened(self):
            return True

        def set(self, *_):
            pass

        def read(self):
            return self.path == "camera", np.empty((12, 12, 3))

        def release(self):
            released.append(self.path)

    monkeypatch.setattr(workers, "cameras", lambda: devices)
    monkeypatch.setattr(cv2, "VideoCapture", Capture)
    _, camera = workers.open_camera(Desktop())
    assert camera["id"] == "camera"
    assert released == ["metadata"]
    with pytest.raises(ValueError, match="Camera unavailable"):
        workers.open_camera(Desktop(camera="metadata"))
    assert attempted == ["metadata", "camera", "metadata"]


def whistle_session(tmp_path, *, command="point", disabled=(), enabled=True):
    prefs = Preferences(tmp_path / "whistles.toml", [SCREEN])
    prefs.edit(
        {
            "desktop.whistle": True,
            "desktop.confirm_speech": False,
            "whistle.mode": "both",
            f"whistle.patterns.{command}": "up-down",
            "controls.disabled_actions": list(disabled),
        }
    )
    moves = []
    session = Session(prefs, lambda x, y: moves.append((x, y)), set)
    session.enabled = enabled
    session.observe(POINT.ms, POINT)
    return session, moves


def test_whistle_action_uses_gaze_at_completion_and_always_asks_in_control(tmp_path):
    session, moves = whistle_session(tmp_path, enabled=False)
    assert session.melody(1010, 1000, "up-down").kind == "preview"
    assert not session.pending and not moves
    session.enabled = True
    session.observe(1050, replace(POINT, ms=1050, x=-300))
    assert session.melody(1100, 1032, "up-down").kind == "confirm"
    target = session.pending
    assert session.target.point == POINT
    assert not session.melody(1120, 1100, "up-down")
    assert target is session.pending and not moves
    assert session.confirm(1130).kind == "cancel"
    assert not moves
    assert session.melody(1150, 1140, "up-down").kind == "confirm"
    assert session.confirm(1160).kind == "done"
    assert moves == [(-300, 700)]


@pytest.mark.parametrize(
    "command,action,argument",
    [
        ("display", "focus", ""),
        ("focus", "focus", ""),
        ("scroll_down", "scroll", "down"),
        ("scroll_up", "scroll", "up"),
        ("play", "play", ""),
        ("pause", "pause", ""),
        ("workspace_10", "workspace", "10"),
    ],
)
def test_melodies_propose_only_mapped_desktop_verbs(
    tmp_path, monkeypatch, command, action, argument
):
    session, moves = whistle_session(tmp_path, command=command)
    window = actuation.Window(
        1, 2, (0, 0, 1080, 1920), (400, 580), (-1080, 120, 1080, 1920)
    )
    monkeypatch.setattr(actuation, "current_window", lambda _: window)
    monkeypatch.setattr(actuation, "execute", lambda *_: pytest.fail("unconfirmed"))
    assert not session.melody(1000, 1000, "up-up")
    assert not session.melody(1000, 1001, "up-down")
    assert not session.melody(1000, 600, "up-down")
    assert session.melody(1000, 1000, "up-down").kind == "confirm"
    intent = session.pending[1]
    assert intent["action"] == action and intent.get("argument", "") == argument
    if command == "display":
        assert intent["destination"] == intent["output"]
    assert not moves


def test_melody_respects_profile_and_lens_constraints(tmp_path):
    session, _ = whistle_session(tmp_path, command="scroll_up", disabled=("scroll",))
    result = session.melody(1000, 1000, "up-down")
    assert result.kind == "cancel" and "disabled" in result.message
    assert session.melody(1000, 1000, "up-down", lens=True).kind == "cancel"
    assert not session.pending
    session.arm(1010, "hotkey")
    assert session.melody(1020, 1020, "up-down") is None and session.armed


def test_rehearsal_rechecks_window_and_never_commits(tmp_path, monkeypatch):
    session, moves = session_for(tmp_path)
    win = actuation.Window(
        1, 2, (0, 0, 1080, 1920), (400, 580), (-1080, 120, 1080, 1920)
    )
    monkeypatch.setattr(actuation, "current_window", lambda _: win)
    session.rehearsing = True
    assert session.manual(1000, "focus").kind == "confirm"
    assert session.on_target(1100) and not session.on_target(2000)
    monkeypatch.setattr(
        actuation, "current_window", lambda _: replace(win, container=2)
    )
    assert session.confirm(1200).kind == "cancel"
    assert session.manual(1230, "display").kind == "confirm"
    assert session.confirm(5000).message == "Confirmation expired"
    assert not session.pending and not moves


def test_point_confirmation_outline_uses_unrounded_lens_coordinates(tmp_path):
    session, moves = session_for(tmp_path)
    session.rehearsing = True
    lens = Lens.around(POINT)
    lens = Lens.around(lens.project(POINT), lens)
    target = lens.project(replace(POINT, x=-588, y=710))
    session.observe(1001, replace(target, ms=1001))
    assert session.manual(1001, "point").kind == "confirm"
    text, rect = session.confirmation(lens)
    assert text.startswith("Practice")
    assert rect == (492 - 24, 590 - 24, 48, 48)
    assert session.confirm(1010).kind == "preview" and not moves


@pytest.mark.parametrize("phrase", ["close", "type private words"])
def test_rehearsal_never_prompts_for_sensitive_actions(tmp_path, monkeypatch, phrase):
    session, _ = session_for(tmp_path, allow_typing=True, allow_close=True)
    win = actuation.Window(
        1, 2, (0, 0, 1080, 1920), (400, 580), (-1080, 120, 1080, 1920)
    )
    monkeypatch.setattr(actuation, "current_window", lambda _: win)
    session.rehearsing = True
    serial, _ = session.arm(1000, "hotkey")
    session.onset(1010, 1010, serial)
    result = session.final(1020, serial, phrase)
    assert not session.pending and "private words" not in result.message
    assert session.confirmation() == ("", None)
