"""Represent one or two hands and recognize a single, deliberate gesture."""

from dataclasses import dataclass, field, replace
from math import dist, exp


class HandFilter:
    def __init__(self, controls, hold_ms=0, *, sample_ms=0):
        self.settings = controls
        # A faster detector must not make a momentary disappearance a release.
        # The desktop used to sample at 10 Hz. Replays specify their own times.
        self.release_ms = (controls.release_samples - 1) * sample_ms
        self.hold_ms = max(hold_ms, (controls.hand_samples - 1) * sample_ms)
        self.reset()

    def reset(self):
        self.neutral = False
        self.last = -1
        self.label = None
        self.count = 0
        self.since = -1
        self.side = ""
        self.pair = False
        self.released = False

    @property
    def progress(self):
        if not self.neutral or self.label in (None, "Unknown", "None"):
            return 0.0
        return min(
            1.0,
            self.count / self.settings.hand_samples,
            (self.last - self.since) / self.hold_ms if self.hold_ms else 1.0,
        )

    def observe(self, ms, label, side=""):
        if ms <= self.last:
            return
        if ms - self.last > self.settings.hand_gap_ms:
            self.reset()
        self.last = ms
        # Lowering one hand after a pair must not trigger its single-hand pose.
        if side == "both":
            self.pair = True
        elif self.pair and label != "None":
            label = "Unknown"
        if (self.label, self.side) != (label, side):
            self.since = ms
            self.count = 0
            self.released = False
        self.count += 1
        self.label, self.side = label, side
        if (
            label == "None"
            and not self.released
            and self.count >= self.settings.release_samples
            and ms - self.since >= self.release_ms
        ):
            self.released = True
            self.neutral = True
            self.pair = False
            return label
        if (
            label not in ("Unknown", "None")
            and self.neutral
            and self.count >= self.settings.hand_samples
            and ms - self.since >= self.hold_ms
        ):
            self.neutral = False
            return label


POSES = {"Open_Palm": "Open palm", "Closed_Fist": "Closed fist"}
DEFAULT_BINDINGS = {"Open_Palm": "cancel", "Closed_Fist": "ignore"}
# Keep historical replay traces and old configuration files readable.
LEGACY_POSES = ("Thumb_Up", "Thumb_Down", "Victory", "Pointing_Up", "ILoveYou")
SIDES = {
    "either": "Either hand",
    "left": "Left hand",
    "right": "Right hand",
    "both": "Both hands",
}
HAND_ACTIONS = (
    "ignore",
    "cancel",
    "confirm",
    "lens",
    "point",
    "focus",
    "display",
    "scroll_up",
    "scroll_down",
    "pause",
    "play",
    *(f"workspace_{i}" for i in range(1, 11)),
)

# Pairwise distances between the wrist, finger bends and tips, in palm
# lengths. These ratios are independent of camera position and handedness.
ANCHORS = (0, 3, 4, 6, 8, 10, 12, 14, 16, 18, 20)
SIZE = len(ANCHORS) * (len(ANCHORS) - 1) // 2
MATCH = 0.105


@dataclass
class Hand:
    side: str
    label: str
    wire: list = field(default_factory=list)
    shape: list = field(default_factory=list)


def smooth_rig(hand, previous, elapsed_ms):
    """Damp small landmark jitter without blending labels or recorded shapes."""
    if not hand.side or len(hand.wire) != 21 or elapsed_ms <= 0:
        return hand
    last = next((h.wire for h in previous if h.side == hand.side), [])
    if len(last) != 21:
        return hand
    # Both axes are in frame heights. Use a palm-relative motion threshold so
    # the same movement works near the camera and at arm's length. A moving
    # fingertip can catch up immediately while the rest of the hand stays still.
    reach = max(0.015, dist(hand.wire[0], hand.wire[9]) * 0.12)
    decay = exp(-elapsed_ms / 90)
    wire = []
    for point, old in zip(hand.wire, last, strict=True):
        motion = min(1.0, dist(point, old) / reach)
        weight = decay * (1 - motion**2)
        wire.append([v + (p - v) * weight for v, p in zip(point, old, strict=True)])
    return replace(hand, wire=wire)


def observation(hands):
    """One label and one template per frame. Always order a pair left, right."""
    if not hands:
        return "", "None", []
    if len(hands) == 1:
        hand = hands[0]
        return hand.side, hand.label, hand.shape
    by_side = {h.side: h.shape for h in hands}
    if len(hands) == 2 and by_side.get("left") and by_side.get("right"):
        return "both", "Unknown", by_side["left"] + by_side["right"]
    return "both", "Unknown", []


def signature(points):
    from itertools import combinations
    from math import isfinite

    if len(points) != 21:
        return []
    scale = dist(points[0], points[9])
    if not scale > 1e-6:
        return []
    ratios = [
        round(dist(points[i], points[j]) / scale, 4)
        for i, j in combinations(ANCHORS, 2)
    ]
    return ratios if all(isfinite(x) and x <= 5 for x in ratios) else []


def difference(a, b):
    # Require each half of a two-hand template to match independently.
    if len(a) != len(b):
        return float("inf")
    if len(a) == 2 * SIZE:
        return max(difference(a[:SIZE], b[:SIZE]), difference(a[SIZE:], b[SIZE:]))
    return (sum((x - y) ** 2 for x, y in zip(a, b, strict=True)) / SIZE) ** 0.5


def identify(label, shape, poses, side="", sides=None):
    if label == "None":
        return label
    sides = sides or {}
    distances = sorted(
        (difference(shape, template), name)
        for name, template in poses.items()
        if len(shape) == len(template) and sides.get(name, "either") in ("either", side)
    )
    if distances and distances[0][0] <= MATCH:
        if len(distances) > 1 and distances[1][0] - distances[0][0] < 0.04:
            return "Unknown"
        return distances[0][1]
    # A recorded shape supersedes the classifier's guess, even for a preset.
    if label in poses or sides.get(label, "either") not in ("either", side):
        return "Unknown"
    return label
