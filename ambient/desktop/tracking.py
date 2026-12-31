"""Guided fixation collection and live gaze filtering. No Qt or device I/O."""

from collections import deque
from dataclasses import dataclass, replace
from math import exp, hypot, sqrt

import numpy as np

from .mapping import FEATURES, PAIR_SPACING, Fixation, GazeMap, Screen, display_at

# Follow a single clockwise loop with a brief inward turn in each quadrant.
NINE = (
    (0.50, 0.50),
    (0.10, 0.10),
    (0.50, 0.10),
    (0.90, 0.10),
    (0.90, 0.50),
    (0.90, 0.90),
    (0.50, 0.90),
    (0.10, 0.90),
    (0.10, 0.50),
)
# Four independent accuracy targets also anchor a short eye movement.
# All nine test holds stay out of training, even the shared anchors.
CHECKS = ((0.77, 0.22), (0.77, 0.67), (0.23, 0.78), (0.23, 0.37), (0.55, 0.45))
DIRECTIONS = ((0, 1), (-1, 0), (0, -1), (1, 0))

# The detector receives the unmirrored frame. A turn to the user's left
# increases yaw, lowering the chin increases pitch.
POSES = {
    1: ("Turn your head slightly to your left", 0, 1),
    2: ("Turn your head slightly to your right", 0, -1),
    3: ("Raise your chin a little", 1, -1),
    4: ("Lower your chin a little", 1, 1),
}
HEAD_AXES = (0, 1, 7)
MIN_TURN = 3.5
HOLD_GAP_MS = 225


@dataclass(frozen=True)
class Step:
    target: tuple[Screen, float, float]
    pair: tuple = ()
    pose: int | None = None
    check: bool = False  # Include this location in the five-point accuracy report.


def display_steps(screen, *, fit, recenter, movements, pairs):
    """Visit each display once, interleaving training and unseen targets."""
    if fit or recenter:
        yield Step((screen, *NINE[0]))
    if movements:
        # Reuse the neutral center above as the reference for both axes.
        for i in POSES:
            yield Step((screen, 0.5, 0.5), pose=i)
    for i, (dx, dy) in enumerate(DIRECTIONS):
        if fit:
            for u, v in NINE[1 + 2 * i : 3 + 2 * i]:
                yield Step((screen, u, v))
        u, v = CHECKS[i]
        if pairs:
            du, dv = dx * PAIR_SPACING / screen.width, dy * PAIR_SPACING / screen.height
            midpoint = (u + du / 2, v + dv / 2)
            yield Step((screen, u, v), pair=midpoint, check=True)
            yield Step((screen, u + du, v + dv), pair=midpoint)
        else:
            yield Step((screen, u, v), check=True)
    yield Step((screen, *CHECKS[-1]), check=True)


@dataclass(frozen=True)
class Flight:
    """Bow toward the screen center, easing to rest at both ends."""

    start: int
    duration: int
    origin: tuple
    target: tuple

    @property
    def end(self):
        return self.start + self.duration

    def at(self, ms):
        if ms <= self.start:
            return self.origin
        if ms >= self.end:
            return self.target
        t = (ms - self.start) / self.duration
        t = t * t * (3 - 2 * t)
        # A convex combination keeps the entire path inside the display.
        bend = 0.65 * t * (1 - t)
        return tuple(
            (a + t * (b - a)) * (1 - bend) + 0.5 * bend
            for a, b in zip(self.origin, self.target, strict=True)
        )


class Guide:
    """Each target has a settling delay followed by a continuous, stable hold."""

    def __init__(self, screens, ms, *, previous=None, check_only=False):
        if check_only and previous is None:
            raise ValueError("Calibrate before checking accuracy.")
        self.previous = previous
        self.screens = screens
        self.check_only = check_only
        self.pairs = not previous or any(c.pairs for c in previous.checks.values())
        # One map spans the whole desktop, so we only need the four
        # compensated turns once. Use the largest display for the reference.
        main = max(screens, key=lambda s: s.width * s.height)
        self.steps = [
            step
            for s in screens
            for step in display_steps(
                s,
                fit=not previous,
                recenter=bool(previous and not check_only),
                movements=not previous and s == main,
                pairs=self.pairs,
            )
        ]
        self.samples = []
        self.frames = deque(maxlen=60)
        self.pursuit = deque(maxlen=10)
        self.model = previous if check_only else None
        self.result = None
        self.paused = False
        self.milestones = set()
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
    def phase(self):
        if self.check_only:
            return "Checking accuracy"
        return "Recenter" if self.previous else "Calibrating"

    def measurements(self):
        """A shared anchor counts once toward hits and once toward pair motion."""
        training, checks, pairs = [], [], []
        for step, sample in zip(self.steps, self.samples):
            if step.check:
                checks.append(replace(sample, pair=()))
            elif not step.pair:
                training.append(sample)
            if step.pair:
                pairs.append(sample)
        return training, checks + pairs

    @property
    def instruction(self):
        if self.step.pose is not None:
            return POSES[self.step.pose][0]
        if self.step.pair:
            return "Keep your head still and follow the filled dot"
        if self.samples and self.steps[len(self.samples) - 1].pose is not None:
            return "Return to your usual position and look at the dot"
        return "Look at the dot"

    def first_screen(self):
        """Locate the first light without reading connector names aloud."""
        if len(self.screens) == 1:
            return ""
        first = self.target[0]
        others = [s for s in self.screens if s != first]
        if all(first.x + first.width <= s.x for s in others):
            return " on the left screen"
        if all(first.x >= s.x + s.width for s in others):
            return " on the right screen"
        if all(first.y + first.height <= s.y for s in others):
            return " on the upper screen"
        if all(first.y >= s.y + s.height for s in others):
            return " on the lower screen"
        if len(others) == 2:
            for axis, center in enumerate(first.point(0.5, 0.5)):
                a, b = sorted(s.point(0.5, 0.5)[axis] for s in others)
                if a < center < b:
                    return " on the middle screen"
        return ""

    def prompt(self, repeat=False):
        """Combine a milestone and the next direction in one interruptible prompt."""
        if self.paused or self.result:
            return ""
        direction = self.direction(repeat)
        if self.cue and not repeat:
            return (self.cue + " " + direction).strip()
        return direction

    def direction(self, repeat):
        screen = self.target[0]
        last = self.samples[-1] if self.samples else None
        if self.step.pose == 1:
            return "Keep looking at the center of the light. " + self.instruction + "."
        if self.step.pose:
            return self.instruction + "."
        if not last:
            if self.step.pair:
                return (
                    f"Keep your head still. Follow the filled dot{self.first_screen()}."
                )
            return f"Follow the light{self.first_screen()}. Hold your gaze until you hear a tap."
        if screen != last.screen:
            x, y = screen.point(0.5, 0.5)
            u, v = last.screen.point(0.5, 0.5)
            if abs(x - u) >= abs(y - v):
                direction = "to your right" if x > u else "to your left"
            else:
                direction = "above" if y < v else "below"
            return f"Follow the light on the screen {direction}."
        if self.steps[len(self.samples) - 1].pose:
            return self.instruction + "."
        if self.step.pair and (repeat or not any(p.pair for p in self.samples)):
            return "Keep your head still. Follow the filled dot with your eyes."
        return "Follow the light and hold until the tap." if repeat else ""

    def encouragement(self):
        """Count completed holds across displays, accounting for skipped poses."""
        if self.previous:
            return ""
        # Wait for a natural break. Never interrupt a movement or split a
        # pair, and don't congratulate someone twice when they use Back.
        for fraction, line in ((0.2, "Great!"), (0.5, "Halfway there.")):
            if (
                line not in self.milestones
                and len(self.samples) >= len(self.steps) * fraction
            ):
                self.milestones.add(line)
                return line
        return ""

    def report(self):
        return self.result.targets

    def start(self, ms):
        self.frames.clear()
        self.cue = ""
        self.flight = None
        self.pursuit.clear()
        self.progress = 0.0
        self.status = "aim"
        self.manual = False
        self.pose_progress = 0.0
        self.hint = self.instruction
        self.last_ms = ms
        self.hold_ms, self.minimum = (600, 9) if self.pairs else (425, 6)
        self.ready = ms + 575
        if (
            not self.samples
            or self.samples[-1].screen != self.target[0]
            or self.step.pose is not None
            or self.steps[len(self.samples) - 1].pose is not None
        ):
            self.ready += 475

    def reveal(self, ms):
        """Start travel when the preceding capture actually leaves the screen."""
        self.ready = max(self.ready, ms + 425)
        last = self.samples[-1]
        s, u, v = self.target
        swap = self.step.pair and self.step.pair == last.pair
        if self.paused or last.screen != s or self.step.pose or swap or not self.pairs:
            return
        self.cue = self.encouragement()
        distance = np.hypot(u - last.u, v - last.v)
        duration = round(245 + 1100 * distance)
        returning = self.steps[len(self.samples) - 1].pose is not None
        self.flight = Flight(
            ms + (350 if returning else 0), duration, (last.u, last.v), (u, v)
        )
        self.ready = self.flight.end + 175
        self.last_ms = ms

    def following(self, ms, features):
        """Use motion to time the hold, never as a known gaze coordinate.

        The viewer may lag the target, anticipate it or blink. Measure the
        tail of the movement in the original camera clock. Allow the normal
        stable-hold test to take over after a bounded settling window.
        """
        if not self.flight or self.frames:
            return False
        if ms > self.flight.end + 550:
            return False
        while self.pursuit and ms - self.pursuit[0][0] > 260:
            self.pursuit.popleft()
        self.pursuit.append((ms, features[:4]))
        if ms < self.ready:
            return True
        if len(self.pursuit) < 3:
            return False
        data = np.array([f for _, f in self.pursuit])
        part = max(1, len(data) // 2)
        change = abs(np.median(data[-part:], axis=0) - np.median(data[:part], axis=0))
        return bool((change > (1.15, 1.15, 0.015, 0.012)).any())

    def back(self, ms):
        if self.samples:
            self.samples.pop()
        if not self.check_only:
            self.model = None
        self.result = None
        self.start(ms)

    def skip_poses(self, ms):
        """Omit the remaining movements on this display without inventing samples."""
        if self.step.pose is None:
            return
        while self.step.pose is not None:
            del self.steps[len(self.samples)]
        self.start(ms)

    def toggle_pause(self, ms):
        self.paused = not self.paused
        self.start(ms)

    def pose_hint(self, features):
        # Each block starts with a fresh reference facing this particular screen.
        # Repeating the reference with Backspace replaces it automatically.
        index = self.step.pose
        if index is None:
            return ""
        neutral = self.samples[-index].features
        _, axis, direction = POSES[index]
        # A small fluctuation near a boundary shouldn't keep restarting
        # a good hold. Spread and drift are still checked on the full hold.
        margin = 0.8 if self.frames else 0
        self.pose_progress = 0.0
        for i, adjustment in zip(
            HEAD_AXES, ("Face the dot again", "Level your chin", "Straighten your tilt")
        ):
            if i != axis and abs(features[i] - neutral[i]) > 7 + margin:
                return adjustment
        change = direction * (features[axis] - neutral[axis])
        if change < -1.5:
            return "Try the other direction"
        if change < MIN_TURN - margin:
            self.pose_progress = max(0.0, float(change) / MIN_TURN)
            return (
                "Turn a little farther"
                if axis == 0
                else "Move your chin a little farther"
            )
        if change > 14 + margin:
            return "A smaller movement is enough"
        return ""

    def reset_hold(self, hint, status="aim"):
        self.frames.clear()
        self.pursuit.clear()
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
        # A slow drift can have a small median absolute deviation.
        third = len(data) // 3
        drift = np.median(data[-third:], axis=0) - np.median(data[:third], axis=0)
        moving |= abs(drift[axes]) > 1.5 * limits
        if moving[:3].any():
            return "Hold your head still"
        if moving[3:].any():
            return "Keep your eyes still on the dot"
        return ""

    def push(self, ms, features, reason="", *, allow_capture=True):
        if self.result or self.paused or ms <= self.last_ms:
            return
        if ms < self.ready and not self.flight:
            return
        self.expire(ms)
        self.last_ms = ms
        if (
            features is None
            or len(features) != FEATURES
            or not np.isfinite(features).all()
        ):
            return self.reset_hold(reason or "Waiting for both eyes", "lost")
        if self.following(ms, features):
            self.status = "aim"
            self.hint = "Follow the light" if ms < self.flight.end else self.instruction
            return
        if not self.manual and (hint := self.pose_hint(features)):
            return self.reset_hold(hint, "adjust")
        self.frames.append((ms, features))
        # A long spoken instruction must not weight the beginning of a
        # movement more heavily than the user's settled position.
        while (
            len(self.frames) > self.minimum and ms - self.frames[1][0] >= self.hold_ms
        ):
            self.frames.popleft()
        self.status = "hold"
        elapsed = ms - self.frames[0][0]
        self.progress = min(
            elapsed / self.hold_ms,
            len(self.frames) / self.minimum,
            1.0 if allow_capture else 0.95,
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
        if self.step.pair and not self.step.check:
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
        if len(self.samples) == len(self.steps):
            training, checks = self.measurements()
            if not self.check_only:
                self.model = (
                    self.previous.recentered(training)
                    if self.previous
                    else GazeMap.fit(training)
                )
            self.result = self.model.validate(checks)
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
        self.recent = deque(maxlen=9)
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
            # Never act on the old target during a jump. Wait for a second
            # frame before accepting a new fixation or display.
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

    @property
    def visual_sample(self):
        """Same-display observation for animation, including an unconfirmed jump."""
        if self.history:
            return self.history[-1][2]
        if self.candidate and self.candidate[0] == self.point.screen:
            return self.candidate[1]
        return None

    def smooth(self, ms, raw, radius):
        self.recent.append((ms, raw))
        if not self.point or not self.smoothing_ms:
            self.xy = raw.copy()
            return

        data = np.asarray([p for _, p in self.recent])
        center = np.median(data[-3:], axis=0)
        distance = hypot(*(center - self.xy))
        if distance > radius:
            # A corroborated move starts a new hold. Don't pull the point
            # back toward the old fixation on the next frame.
            self.history.clear()
            while len(self.recent) > 2:
                self.recent.popleft()
            speed = 4.0
        else:
            center, speed = self.fixation(ms, data, center, distance)
        alpha = 1 - exp(-speed * (ms - self.point.ms) / self.smoothing_ms)
        self.xy += alpha * (center - self.xy)

    def fixation(self, ms, data, center, distance):
        """Estimate a small correction relative to the current camera noise."""
        speed = 0.24
        if len(data) < 3:
            return center, speed

        steps = np.diff(data, axis=0)
        if len(data) >= 5:
            # Four consistent steps indicate a slow sweep. Compare with a
            # constant velocity at the actual capture times, then follow the
            # observed median more closely without extrapolating the target.
            dt = np.diff([t for t, _ in self.recent])[-4:]
            expected = dt[:, None] * (data[-1] - data[-5]) / dt.sum()
            if ((steps[-4:] - expected) ** 2).sum() < 0.09 * (expected**2).sum():
                return center, 3.6

        # Typical frame-to-frame travel is robust to one bad pupil reading.
        # Use time windows with minimum sample counts so a faster camera
        # doesn't promote a short burst of noise to a deliberate correction.
        noise = np.median(np.linalg.norm(steps, axis=1))
        group_size = max(3, sum(ms - t <= 110 for t, _ in self.recent))
        group = data[-group_size:]
        width = np.linalg.norm(group - center, axis=1).max()
        # A very tight new group can supersede an earlier noisy hold.
        width = max(width, min(0.30 * noise, 2 * width))
        if width < 0.45 * distance:
            gain = min(1, (0.45 - width / distance) / 0.30)
            return group.mean(axis=0), speed + 2 * gain
        if len(data) == 3:
            return center, speed

        # Trim both extremes on each axis before averaging a noisy hold.
        # A sustained displacement above the observed spread speeds up the
        # filter. A positive base gain keeps slow, small movements possible.
        count = max(5, sum(ms - t <= 210 for t, _ in self.recent))
        window = data[-count:]
        center = np.sort(window, axis=0)[1:-1].mean(axis=0)
        spread = sqrt(((window - center) ** 2).sum() / len(window))
        signal = hypot(*(center - self.xy)) / max(0.01, spread, noise)
        gain = min(1, max(0, signal - 0.65))
        return center, speed + 1.5 * gain**2

    def radius(self, screen):
        noise = self.model.checks[screen.name].noise
        return max(36, min(screen.short * 0.14, noise * 1.3 + 12))
