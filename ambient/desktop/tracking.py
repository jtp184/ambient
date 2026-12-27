"""Guided fixation collection and live gaze filtering. No Qt or device I/O."""

from collections import deque
from dataclasses import dataclass, replace

import numpy as np

from .mapping import FEATURES, PAIR_SPACING, Fixation, GazeMap, Screen, display_at

# Alternating sides reduces the chance of following a predictable sweep.
NINE = (
    (0.50, 0.50),
    (0.10, 0.10),
    (0.90, 0.90),
    (0.90, 0.10),
    (0.10, 0.90),
    (0.50, 0.10),
    (0.90, 0.50),
    (0.10, 0.50),
    (0.50, 0.90),
)
EXTRA = (
    (0.70, 0.50),
    (0.30, 0.50),
    (0.50, 0.30),
    (0.50, 0.70),
    (0.70, 0.30),
    (0.30, 0.70),
    (0.30, 0.30),
    (0.70, 0.70),
)
CHECKS = ((0.23, 0.37), (0.77, 0.67), (0.77, 0.22), (0.23, 0.78), (0.55, 0.45))

# Midpoint and direction of travel. Test the same four movements elsewhere.
PAIRS = (
    (0.36, 0.35, 1, 0),
    (0.64, 0.65, 0, -1),
    (0.64, 0.35, -1, 0),
    (0.36, 0.65, 0, 1),
)
PAIR_CHECKS = (
    (0.68, 0.43, 0, 1),
    (0.42, 0.60, -1, 0),
    (0.32, 0.47, 0, -1),
    (0.58, 0.57, 1, 0),
)

# The detector receives the unmirrored frame. A turn to the user's left
# increases yaw, lowering the chin increases pitch, left ear down increases roll.
POSES = (
    ("Face the dot as you normally would", None, 0),
    ("Turn your head slightly to your left", 0, 1),
    ("Turn your head slightly to your right", 0, -1),
    ("Raise your chin a little", 1, -1),
    ("Lower your chin a little", 1, 1),
    ("Tilt your head toward your left shoulder", 7, 1),
    ("Tilt your head toward your right shoulder", 7, -1),
    ("Return to your usual position", None, 0),
)
HEAD_AXES = (0, 1, 7)
MIN_TURN = 3.5
HOLD_GAP_MS = 225


@dataclass(frozen=True)
class Step:
    target: tuple[Screen, float, float]
    pair: tuple = ()
    pose: int | None = None


def pair_steps(screen, pairs):
    for u, v, dx, dy in pairs:
        for offset in (-PAIR_SPACING / 2, PAIR_SPACING / 2):
            x = u + offset * dx / screen.width
            y = v + offset * dy / screen.height
            yield Step((screen, x, y), pair=(u, v))


class Guide:
    """Each target has a settling delay followed by a continuous, stable hold."""

    def __init__(self, screens, ms, *, previous=None, check_only=False):
        self.previous = previous
        self.screens = screens
        # Only a recheck of a legacy map can have no close pairs.
        self.detailed = not previous or any(
            check.pairs for check in previous.checks.values()
        )
        if check_only and previous is None:
            raise ValueError("Calibrate before checking accuracy.")
        self.steps = []
        if not check_only:
            for s in screens:
                points = NINE[:1] if previous else NINE
                self.steps.extend(Step((s, u, v)) for u, v in points)
                if not previous:
                    self.steps.extend(Step((s, u, v)) for u, v in EXTRA)
                    self.steps.extend(
                        Step((s, 0.5, 0.5), pose=i) for i in range(len(POSES))
                    )
                    self.steps.extend(pair_steps(s, PAIRS))
        self.split = len(self.steps)
        for s in screens:
            self.steps.extend(Step((s, u, v)) for u, v in CHECKS)
            if self.detailed:
                self.steps.extend(pair_steps(s, PAIR_CHECKS))
        self.samples = []
        self.frames = deque(maxlen=60)
        self.model = previous if check_only else None
        self.result = None
        self.paused = False
        self.start(ms)

    @property
    def targets(self):
        return [step.target for step in self.steps]

    @property
    def step(self):
        return self.steps[len(self.samples)]

    @property
    def target(self):
        return self.step.target

    @property
    def checking(self):
        return len(self.samples) >= self.split

    @property
    def phase(self):
        if self.step.pose is not None:
            return "Head movement"
        if self.step.pair:
            return "Checking close pairs" if self.checking else "Close pairs"
        if self.checking:
            return "Checking accuracy"
        return "Recenter" if self.previous else "Calibrating"

    @property
    def instruction(self):
        if self.step.pose is not None:
            return POSES[self.step.pose][0]
        if self.step.pair:
            return "Keep your head still and follow the filled dot"
        return "Look at the dot"

    def report(self):
        """Review the individual check offsets without retaining any images or features."""
        result = {s.name: [] for s in self.screens}
        for p in self.samples[self.split :]:
            if p.pair:
                continue
            x, y = self.result.estimate(p.features)
            s = p.screen
            result[s.name].append(
                {
                    "u": p.u,
                    "v": p.v,
                    "x": float((x - s.x) / s.width),
                    "y": float((y - s.y) / s.height),
                    "hit": bool(s.contains(x, y) and self.result.in_range(p.features)),
                    "error": round(float(np.linalg.norm((x, y) - np.array(p.point)))),
                }
            )
        return result

    def start(self, ms):
        self.frames.clear()
        self.progress = 0.0
        self.status = "aim"
        self.manual = False
        self.pose_progress = 0.0
        self.hint = self.instruction
        self.last_ms = ms
        self.hold_ms, self.minimum = (900, 10) if self.detailed else (425, 6)
        self.ready = ms + 575
        if (
            not self.samples
            or self.samples[-1].screen != self.target[0]
            or self.step.pose is not None
            or self.steps[len(self.samples) - 1].pose is not None
        ):
            self.ready += 475

    def back(self, ms):
        if self.samples:
            self.samples.pop()
        if not self.checking:
            self.model = None
        self.result = None
        self.start(ms)

    def skip_poses(self, ms):
        """Omit the remaining movements on this display without inventing samples."""
        if self.step.pose is None:
            return
        while self.step.pose is not None:
            del self.steps[len(self.samples)]
            self.split -= 1
        self.start(ms)

    def toggle_pause(self, ms):
        self.paused = not self.paused
        self.start(ms)

    def pose_hint(self, features):
        # Each block starts with a fresh reference facing this particular screen.
        # Repeating the reference with Backspace replaces it automatically.
        index = self.step.pose
        if index is None or index == 0:
            return ""
        neutral = self.samples[-index].features
        instruction, axis, direction = POSES[index]
        # A small fluctuation near a boundary shouldn't keep restarting
        # a good hold. Spread and drift are still checked on the full hold.
        margin = 0.8 if self.frames else 0
        self.pose_progress = 0.0
        for i, adjustment in zip(
            HEAD_AXES, ("Face the dot again", "Level your chin", "Straighten your tilt")
        ):
            if i != axis and abs(features[i] - neutral[i]) > 7 + margin:
                return adjustment
        if axis is None:
            if any(abs(features[i] - neutral[i]) > 4 + margin for i in HEAD_AXES):
                return instruction
        else:
            change = direction * (features[axis] - neutral[axis])
            if change < -1.5:
                return "Try the other direction"
            if change < MIN_TURN - margin:
                self.pose_progress = max(0.0, float(change) / MIN_TURN)
                return {
                    0: "Turn a little farther",
                    1: "Move your chin a little farther",
                    7: "Tilt a little farther",
                }[axis]
            if change > 14 + margin:
                return "A smaller movement is enough"
        return ""

    def reset_hold(self, hint, status="aim"):
        self.frames.clear()
        self.progress = 0.0
        self.hint = hint
        self.status = status
        self.manual = False
        if status != "adjust":
            self.pose_progress = 0.0

    def expire(self, ms):
        if (
            not self.paused
            and not self.result
            and self.status != "lost"
            and ms - max(self.ready, self.last_ms) > HOLD_GAP_MS
        ):
            self.reset_hold("Waiting for a fresh frame", "lost")
            return True
        return False

    def confirm_pose(self, ms):
        """Accept the user's pose for this hold only. Never supply a fixation."""
        self.expire(ms)
        if self.status != "adjust" or self.paused or ms < self.last_ms:
            return
        self.reset_hold("Pose accepted · Look at the dot and hold still")
        self.manual = True
        # Don't use frames queued before the user confirmed.
        self.last_ms = ms

    def movement(self, data, median):
        """Show the same stability check during a hold that will decide it."""
        axes = [0, 1, 7, 2, 3]
        limits = np.array([1.5, 1.5, 1.5, 0.027, 0.022])
        spread = np.median(abs(data - median), axis=0)
        moving = spread[axes] > limits
        if self.detailed:
            # A slow drift can have a small median absolute deviation.
            third = len(data) // 3
            drift = np.median(data[-third:], axis=0) - np.median(data[:third], axis=0)
            moving |= abs(drift[axes]) > 1.5 * limits
        if moving[:3].any():
            return "Hold your head still"
        if moving[3:].any():
            return "Keep your eyes still on the dot"
        return ""

    def push(self, ms, features, reason=""):
        if self.result or self.paused or ms < self.ready or ms <= self.last_ms:
            return
        self.expire(ms)
        self.last_ms = ms
        if (
            features is None
            or len(features) != FEATURES
            or not np.isfinite(features).all()
        ):
            return self.reset_hold(reason or "Waiting for both eyes", "lost")
        if not self.manual and (hint := self.pose_hint(features)):
            return self.reset_hold(hint, "adjust")
        self.frames.append((ms, features))
        self.status = "hold"
        elapsed = ms - self.frames[0][0]
        self.progress = min(
            elapsed / self.hold_ms, len(self.frames) / self.minimum, 1.0
        )
        if self.step.pose is not None:
            self.hint = "Hold this pose until the ring closes"
        else:
            self.hint = "Look at the filled dot" if self.step.pair else "Hold your gaze"
        if len(self.frames) < 6:
            return
        data = np.array([values for _, values in self.frames])
        median = np.median(data, axis=0)
        if hint := self.movement(data, median):
            if self.progress >= 1:
                return self.reset_hold(hint)
            self.status = "moving"
            self.hint = hint
        if self.progress < 1:
            return
        if self.step.pair and self.samples[-1].pair == self.step.pair:
            # A turn between the two steady holds can masquerade as a small
            # eye movement. Repeat both dots from the new head position.
            first = self.samples[-1].features
            if any(abs(median[i] - first[i]) >= MIN_TURN for i in HEAD_AXES):
                self.back(ms)
                self.hint = "Repeat this pair with your head still"
                return
        self.samples.append(
            Fixation(*self.target, tuple(median), tuple(data), self.step.pair)
        )
        if len(self.samples) == self.split:
            self.model = (
                self.previous.recentered(self.samples)
                if self.previous
                else GazeMap.fit(self.samples)
            )
        if len(self.samples) == len(self.steps):
            self.result = self.model.validate(self.samples[self.split :])
        else:
            self.start(ms)


@dataclass(frozen=True)
class Point:
    ms: int
    screen: Screen
    x: float
    y: float
    rx: float
    ry: float
    progress: float
    trusted: bool
    precise: bool
    reason: str

    @property
    def ready(self):
        return self.trusted and self.progress >= 1


class Tracker:
    """Smooth a fixation, restart on a saccade and reject uncertain targets."""

    def __init__(self, screens, model, gaze, dwell_ms=180, smoothing_ms=140):
        self.screens = screens
        self.model = model
        self.gaze = gaze
        self.dwell_ms = dwell_ms
        self.smoothing_ms = smoothing_ms
        self.history = deque(maxlen=128)
        self.recent = deque(maxlen=3)
        self.clear()

    def clear(self, reason="Waiting for your gaze"):
        self.history.clear()
        self.recent.clear()
        self.candidate = None
        self.reason = reason
        self.point = None

    def expire(self, ms):
        if self.point and ms - self.point.ms > self.gaze.stale_ms:
            self.clear("Waiting for a fresh frame")

    def push(self, ms, features, reason=""):
        if self.point and ms <= self.point.ms:
            return self.point
        if features is None:
            return self.clear(reason)
        if not self.model.in_range(features):
            return self.clear("Return to your calibration position")
        if self.point and ms - self.point.ms > min(
            self.gaze.stale_ms, self.gaze.gap_ms
        ):
            self.clear()

        raw = np.asarray(self.model.estimate(features), dtype=float)
        screen = display_at(self.screens, *raw)
        if self.point:
            # Never act on the old target during a jump. Keep the ring still
            # until a second frame corroborates a new fixation or display.
            old = self.point.screen
            radius = self.radius(old)
            delta = np.linalg.norm(raw - self.xy)
            if screen != old or delta > 2 * radius:
                # Don't switch the displayed ring back and forth when both
                # sides of a seam are within the measured error of a fixation.
                seam = (
                    screen
                    and screen != old
                    and delta <= radius
                    and old.contains(
                        *raw,
                        -self.model.checks[screen.name].rx,
                        -self.model.checks[screen.name].ry,
                    )
                )
                if (
                    seam
                    or self.candidate is None
                    or self.candidate[0] != screen
                    or (
                        screen
                        and np.linalg.norm(raw - self.candidate[1])
                        > 2 * self.radius(screen)
                    )
                ):
                    self.candidate = None if seam else (screen, raw)
                    self.history.clear()
                    self.recent.clear()
                    self.reason = (
                        "Look farther inside one display"
                        if seam
                        else "Settling"
                        if screen
                        else "Look inside a display"
                    )
                    self.point = replace(
                        self.point, ms=ms, progress=0, trusted=False, reason=self.reason
                    )
                    return self.point
                self.clear()
        self.candidate = None
        if not screen:
            return self.clear("Look inside a display")
        check = self.model.checks[screen.name]
        radius = self.radius(screen)
        self.smooth(ms, raw, radius)
        self.history.append((ms, self.xy.copy(), raw))
        while (
            len(self.history) > self.gaze.samples
            and ms - self.history[1][0] > self.dwell_ms
        ):
            self.history.popleft()
        # Dwell cannot accumulate by moving slowly across a display.
        while len(self.history) > 1 and any(
            np.linalg.norm(v - self.xy) > radius for _, v, _ in self.history
        ):
            self.history.popleft()
        progress = min(
            1.0,
            len(self.history) / self.gaze.samples,
            (ms - self.history[0][0]) / self.dwell_ms,
        )
        jitter = np.std([value for _, value, _ in self.history], axis=0)
        # Smoothing must not hide an unstable or ambiguous fixation.
        spread = np.std([v for _, _, v in self.history], axis=0)
        rx, ry = np.maximum([check.rx, check.ry], np.maximum(jitter * 1.6, spread))
        x, y = self.xy
        if not check.usable(screen):
            reason = "Recalibrate for control"
        elif any(
            other != screen
            and (other.contains(x, y, -rx, -ry) or other.contains(*raw, -rx, -ry))
            for other in self.screens
        ):
            reason = "Look farther inside one display"
        elif (
            np.linalg.norm(spread) > radius
            or np.linalg.norm(raw - self.xy) > radius
            or np.linalg.norm(jitter) > 0.55 * radius
        ):
            reason = "Hold your gaze still"
        else:
            reason = ""
        self.reason = reason or ("Gaze settled" if progress >= 1 else "Settling")
        self.point = Point(
            ms,
            screen,
            float(min(x, screen.x + screen.width - 1)),
            float(min(y, screen.y + screen.height - 1)),
            float(rx),
            float(ry),
            float(progress),
            not reason,
            check.precise(screen),
            self.reason,
        )
        return self.point

    def smooth(self, ms, raw, radius):
        self.recent.append(raw)
        if self.point and self.smoothing_ms:
            # Reject isolated spikes before the time-based low-pass filter.
            # Follow deliberate movement faster than small fixation tremors.
            center = np.median(self.recent, axis=0)
            delta = center - self.xy
            distance = np.linalg.norm(delta)
            if distance > radius:
                # The median corroborates the move. The old fixation cannot
                # contribute dwell time at the new location.
                self.history.clear()
            # Slow down inside the fixation's noise envelope. A small,
            # consistent displacement should still converge quickly, even
            # on a camera whose calibration measured substantial jitter.
            movement = np.clip((distance / radius - 0.35) / 0.65, 0, 1)
            speed = 0.42 + 3.6 * movement**2
            if len(self.recent) == self.recent.maxlen and all(
                np.linalg.norm(v - center) < distance * 0.45 for v in self.recent
            ):
                speed = max(speed, 2.1)
            alpha = 1 - np.exp(-speed * (ms - self.point.ms) / self.smoothing_ms)
            self.xy += alpha * delta
        else:
            self.xy = raw.copy()

    def radius(self, screen):
        noise = self.model.checks[screen.name].noise
        return max(36, min(screen.short * 0.14, noise * 1.3 + 12))
