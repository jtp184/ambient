"""Convert consecutive hand classifier labels to one intentional gesture edge."""


class HandFilter:
    def __init__(self, controls, hold_ms=0):
        self.settings = controls
        self.hold_ms = hold_ms
        self.reset()

    def reset(self):
        self.neutral = False
        self.last = -1
        self.label = None
        self.count = 0
        self.since = -1

    @property
    def progress(self):
        if not self.neutral or self.label in (None, "Unknown", "None"):
            return 0.0
        return min(
            1.0,
            self.count / self.settings.hand_samples,
            (self.last - self.since) / self.hold_ms if self.hold_ms else 1.0,
        )

    def observe(self, ms, label):
        if label == "Open_Palm":
            self.reset()
            return label
        if ms <= self.last:
            return
        if ms - self.last > self.settings.hand_gap_ms:
            self.reset()
        self.last = ms
        if self.label != label:
            self.since = ms
        self.count = self.count + 1 if self.label == label else 1
        self.label = label
        if label == "None" and self.count == self.settings.release_samples:
            self.neutral = True
            return label
        if (
            label not in ("Unknown", "None")
            and self.neutral
            and self.count >= self.settings.hand_samples
            and ms - self.since >= self.hold_ms
        ):
            self.neutral = False
            return label


# MediaPipe's seven static poses. An open palm always remains an escape.
POSES = {
    "Open_Palm": "Open palm",
    "Thumb_Up": "Thumbs up",
    "Thumb_Down": "Thumbs down",
    "Closed_Fist": "Closed fist",
    "Victory": "Victory",
    "Pointing_Up": "Index up",
    "ILoveYou": "I love you",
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


def signature(points):
    from itertools import combinations
    from math import dist, isfinite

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
    return (sum((x - y) ** 2 for x, y in zip(a, b, strict=True)) / SIZE) ** 0.5


def identify(label, shape, poses):
    if label in ("None", "Open_Palm") or not shape:
        return label
    distances = sorted(
        (difference(shape, template), name) for name, template in poses.items()
    )
    if distances and distances[0][0] <= MATCH:
        if len(distances) > 1 and distances[1][0] - distances[0][0] < 0.04:
            return "Unknown"
        return distances[0][1]
    return label
