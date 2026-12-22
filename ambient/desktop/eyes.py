"""Convert one MediaPipe face to a small, camera-relative gaze observation."""

import math
from contextlib import contextmanager

import numpy as np

# Coordinates in units of one eye width, relative to the corner midpoint.
_ROWS, _COLS = np.mgrid[0:32, 0:64]
_X = _COLS / 64 - 0.5
_Y = _ROWS / 64 - 0.25
_WEIGHT_X = (_X / 0.35) ** 2


def dark_center(gray, basis, center, lid_midpoint, fallback):
    """Measure a local contrast centroid, with less weight on lashes and corners.

    The iris landmark can move very little during vertical saccades. Sample
    from the original camera pixels, aligned by the eye corners. Let the
    calibration decide whether this additional signal helps on this camera.
    """
    import cv2

    matrix = basis * 64
    transform = np.column_stack((matrix, (32, 16) - matrix @ center))
    patch = cv2.warpAffine(gray, transform, (64, 32))
    darkness = (np.median(patch) - patch.astype("f")) / (patch.std() + 1)
    weight = np.maximum(0, darkness) ** 1.5 * np.exp(
        -_WEIGHT_X - ((_Y - lid_midpoint) / 0.14) ** 2
    )
    total = weight.sum()
    if total < 1:
        return fallback
    return np.array([(_X * weight).sum(), (_Y * weight).sum()]) / total


def features(result, rgb):
    """Return an observation or a reason to discard this frame.

    Express each iris in the basis of its own eye corners before averaging
    the eyes. Work in pixels so portrait and landscape frames give the same
    angles. The screen map learns the signs, gain and personal resting offsets.
    """
    if not result.face_landmarks:
        return None, "Bring your face into view"
    if len(result.face_landmarks) != 1:
        return None, "More than one face in view"
    points = result.face_landmarks[0]
    if len(points) < 478 or len(result.facial_transformation_matrixes) != 1:
        return None, "Keep both eyes in view"
    import cv2

    height, width = rgb.shape[:2]
    gray = cv2.cvtColor(rgb, cv2.COLOR_RGB2GRAY)

    def xy(i):
        return np.array([points[i].x * width, points[i].y * height])

    measurements, centers = [], []
    for left, right, pupil, upper, lower in (
        (33, 133, 468, 159, 145),
        (362, 263, 473, 386, 374),
    ):
        a, b = xy(left), xy(right)
        dx, dy = b - a
        size = dx * dx + dy * dy
        if size < 12**2:
            return None, "Move closer or increase camera resolution"
        center = (a + b) / 2
        half = np.array((abs(dx) / 2 + abs(dy) / 4, abs(dy) / 2 + abs(dx) / 4))
        if np.any(center - half < 0) or np.any(center + half >= (width, height)):
            return None, "Keep both eyes in view"
        basis = np.array(((dx, dy), (-dy, dx))) / size
        top = (basis @ (xy(upper) - center))[1]
        bottom = (basis @ (xy(lower) - center))[1]
        if bottom - top < 0.095:
            return None, "Waiting for open eyes"
        offset = basis @ (xy(pupil) - center)
        if abs(offset[0]) > 0.46 or abs(offset[1]) > 0.32:
            return None, "Keep both eyes in view"
        dark = dark_center(gray, basis, center, (top + bottom) / 2, offset)
        measurements.append((*offset, top, bottom, bottom - top, *dark))
        centers.append(center)
    eye = np.mean(measurements, axis=0)
    midpoint = (centers[0] + centers[1]) / 2
    dx, dy = centers[1] - centers[0]
    m = result.facial_transformation_matrixes[0]
    values = (
        math.degrees(math.atan2(m[0, 2], m[2, 2])),
        math.degrees(math.atan2(-m[1, 2], math.hypot(m[0, 2], m[2, 2]))),
        *eye[:2],
        midpoint[0] / width,
        midpoint[1] / height,
        math.hypot(dx, dy) / width,
        math.degrees(math.atan2(dy, dx)),
        *eye[2:],
    )
    if not all(map(math.isfinite, values)) or not 0 < values[5] < 1:
        return None, "Keep both eyes in view"
    return tuple(map(float, values)), ""


@contextmanager
def face_reader(path):
    """Keep one CPU detector alive inside the camera process."""
    import mediapipe as mp

    vision = mp.tasks.vision
    options = vision.FaceLandmarkerOptions(
        base_options=mp.tasks.BaseOptions(model_asset_path=str(path)),
        output_facial_transformation_matrixes=True,
        num_faces=2,
    )
    with vision.FaceLandmarker.create_from_options(options) as model:

        def read(rgb):
            image = mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb)
            return features(model.detect(image), rgb)

        yield read
