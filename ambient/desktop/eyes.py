"""Convert one MediaPipe face to a small, camera-relative gaze observation."""

import math
from contextlib import contextmanager

import numpy as np

# Coordinates in units of one eye width, relative to the corner midpoint.
_ROWS, _COLS = np.mgrid[0:32, 0:64]
_X = _COLS / 64 - 0.5
_Y = _ROWS / 64 - 0.25
_WEIGHT_X = (_X / 0.35) ** 2
FACE_CHANGED = "Tracking a different face. Hold still."


class FaceSelector:
    """Rank face poses by camera depth, retaining a near tie across frames."""

    def __init__(self):
        self.last = None

    def choose(self, result, aspect):
        faces = result.face_landmarks
        if not faces:
            return None, "Bring your face into view"
        poses = result.facial_transformation_matrixes
        if (
            len(faces) != len(poses)
            or any(len(face) < 478 for face in faces)
            or any(np.shape(pose) != (4, 4) for pose in poses)
        ):
            return None, "Keep both eyes in view"

        centers = []
        depths = []
        for face, pose in zip(faces, poses, strict=True):
            # The translation of each canonical face is relative to the
            # same camera. Individual landmark z values are face-relative.
            a, b = face[33], face[263]
            span = math.hypot((a.x - b.x) * aspect, a.y - b.y)
            centers.append(((a.x + b.x) * aspect / 2, (a.y + b.y) / 2, span))
            depths.append(abs(float(pose[2][3])))
        if not all(math.isfinite(v) for p in centers for v in p):
            return None, "Keep both eyes in view"
        if not all(math.isfinite(z) and z > 0 for z in depths):
            # Compare the same quantity for every candidate if a pose
            # lacks translation. Angular span scales with inverse depth.
            depths = [1 / max(0.001, span) for _, _, span in centers]

        closest = min(depths)
        near = [i for i, z in enumerate(depths) if z <= closest * 1.05]
        same = []
        if self.last:
            x, y, span = self.last
            same = [
                i
                for i in near
                if math.dist((x, y), centers[i][:2]) <= max(0.05, span * 0.65)
            ]
            if len(same) == 1:
                near = same
        if len(near) != 1:
            return None, "Move closer than the other face"
        index = near[0]
        changed = self.last is not None and not same
        self.last = centers[index]
        return (None, FACE_CHANGED) if changed else (index, "")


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


def features(result, rgb, selector=None):
    """Return an observation or a reason to discard this frame.

    Express each iris in the basis of its own eye corners before averaging
    the eyes. Work in pixels so portrait and landscape frames give the same
    angles. The screen map learns the signs, gain and personal resting offsets.
    """
    height, width = rgb.shape[:2]
    index, problem = (selector or FaceSelector()).choose(result, width / height)
    if index is None:
        return None, problem
    # Check the selected person's eyes only. A blink must never transfer
    # control to a farther face whose eyes happen to be open.
    points = result.face_landmarks[index]
    import cv2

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
    m = np.asarray(result.facial_transformation_matrixes[index])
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
        num_faces=4,
        # Reject weak candidates before a spurious near pose can take priority.
        min_face_detection_confidence=0.8,
    )
    with vision.FaceLandmarker.create_from_options(options) as model:
        selector = FaceSelector()

        def read(rgb):
            image = mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb)
            return features(model.detect(image), rgb, selector)

        yield read
