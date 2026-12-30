"""Choose by camera depth before evaluating a blink, pose or hold."""

from types import SimpleNamespace

import numpy as np
import pytest

from ambient.desktop import eyes, workers
from ambient.gestures import observation
from tests.test_hands import result


def faces(*entries):
    landmarks, matrices = [], []
    for x, depth, span, blink in entries:
        face = [SimpleNamespace(x=x, y=0.5) for _ in range(478)]
        m = np.eye(4)
        m[2, 3] = -depth
        for direction, a, b, pupil, top, bottom in (
            (-1, 33, 133, 468, 159, 145),
            (1, 362, 263, 473, 386, 374),
        ):
            cx = x + direction * span * 0.5
            face[a].x, face[b].x = cx - span / 4, cx + span / 4
            face[pupil].x = face[top].x = face[bottom].x = cx
            if not blink:
                face[top].y -= 0.025
                face[bottom].y += 0.025
        landmarks.append(face)
        matrices.append(m)
    return SimpleNamespace(
        face_landmarks=landmarks, facial_transformation_matrixes=matrices
    )


NEAR = (0.25, 40, 0.12, False)
FAR = (0.75, 65, 0.14, False)


def test_rank_pose_translation_before_eye_quality_or_apparent_size():
    rgb = np.full((480, 640, 3), 117, np.uint8)
    selector = eyes.FaceSelector()
    for pair in [(NEAR, FAR), (FAR, NEAR)]:
        features, reason = eyes.features(faces(*pair), rgb, selector)
        assert not reason and features[4] == pytest.approx(0.25)
    blink = faces(FAR, (*NEAR[:3], True))
    assert eyes.features(blink, rgb, selector) == (None, "Waiting for open eyes")


def test_near_tie_keeps_the_same_subject_and_switch_interrupts_tracking():
    selector = eyes.FaceSelector()
    tied = (0.75, 39, 0.14, False)
    assert selector.choose(faces(tied, NEAR), 1)[0] is None
    assert selector.choose(faces(FAR, NEAR), 1) == (1, "")
    assert selector.choose(faces(tied, NEAR), 1) == (1, "")
    assert selector.choose(faces(), 1)[0] is None
    assert selector.choose(faces(FAR), 1) == (None, eyes.FACE_CHANGED)
    assert selector.choose(faces(FAR), 1) == (0, "")


def test_missing_face_translation_falls_back_to_angular_span_for_everyone():
    frame = faces(NEAR, FAR)
    frame.facial_transformation_matrixes[0][2, 3] = np.nan
    assert eyes.FaceSelector().choose(frame, 1) == (1, "")
    frame.facial_transformation_matrixes[0] = np.zeros((2, 2))
    assert eyes.FaceSelector().choose(frame, 1)[0] is None


def palms(*entries):
    frame = result(*[(side, pose, 1) for side, pose, _ in entries])
    for i, (_, _, scale) in enumerate(entries):
        for p in frame.hand_landmarks[i]:
            p.x, p.y = (p.x - i * 0.5) * scale, p.y * scale
    return frame


@pytest.mark.parametrize("opposite", [True, False])
@pytest.mark.parametrize("missing_world", [True, False])
def test_nearest_palm_wins_even_when_detected_last(opposite, missing_world):
    frame = palms(
        ("Right" if opposite else "Left", "Open_Palm", 0.45),
        ("Left", "Closed_Fist", 1),
    )
    if missing_world:
        frame.hand_world_landmarks.clear()
    hands = workers.hand_sample(frame, 1.5)
    assert observation(hands)[:2] == ("left", "Closed_Fist")


def test_keep_foreground_pair_and_reject_ambiguous_duplicates():
    frame = palms(
        ("Right", "Open_Palm", 0.6),
        ("Left", "Closed_Fist", 1),
        ("Left", "Open_Palm", 0.82),
        ("Right", "Closed_Fist", 0.9),
    )
    hands = workers.hand_sample(frame, 1)
    assert [h.label for h in hands] == ["Closed_Fist", "Closed_Fist"]
    assert observation(hands)[0] == "both" and observation(hands)[2]
    frame = palms(("Left", "Closed_Fist", 1), ("Left", "Open_Palm", 0.98))
    assert observation(workers.hand_sample(frame, 1)) == ("both", "Unknown", [])


def test_switching_faces_cancels_pending_aim_and_old_hold(workspace):
    from ambient.desktop import bridge
    from tests.qt_helpers import mock_calibration

    d = workspace
    mock_calibration(d)
    d.aim = "point"
    d.session.observe(42, None)
    d.session.hand.neutral = True
    d.frame(bridge.now_ms(), None, eyes.FACE_CHANGED, None)
    assert not d.aim and not d.session.hand.neutral
    assert all(stamp != 42 for stamp, _ in d.session.history)
    assert not d.tracker.point
