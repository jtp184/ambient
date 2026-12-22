"""Guided fixation collection and live gaze filtering. No Qt or device I/O."""

from collections import deque
from dataclasses import dataclass

import numpy as np

from .mapping import Fixation, GazeMap, Screen, display_at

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


class Guide:
    """Each target has a settling delay followed by a continuous, stable hold."""

    def __init__(self, screens, ms, *, previous=None, detailed=False, check_only=False):
        self.previous = previous
        self.screens = screens
        points = ((0.5, 0.5),) if previous else NINE + (EXTRA if detailed else ())
        if check_only:
            if previous is None:
                raise ValueError("Calibrate before checking accuracy.")
            points = ()
        self.targets = [
            (s, u, v)
            for sequence in (points, CHECKS)
            for s in screens
            for u, v in sequence
        ]
        self.split = len(points) * len(screens)
        self.samples = []
        self.frames = deque(maxlen=60)
        self.model = previous if check_only else None
        self.result = None
        self.start(ms)

    @property
    def target(self):
        return self.targets[len(self.samples)]

    @property
    def checking(self):
        return len(self.samples) >= self.split

    def report(self):
        """Review the individual check offsets without retaining any images or features."""
        result = {s.name: [] for s in self.screens}
        for p in self.samples[self.split :]:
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
        self.hint = "Look at the dot"
        self.ready = ms + 575
        if not self.samples or self.samples[-1].screen != self.target[0]:
            self.ready += 475

    def back(self, ms):
        if self.samples:
            self.samples.pop()
        self.start(ms)

    def push(self, ms, features, reason=""):
        if self.result or ms < self.ready:
            return
        if features is None:
            self.frames.clear()
            self.progress = 0.0
            self.hint = reason or "Waiting for both eyes"
            return
        if self.frames and ms <= self.frames[-1][0]:
            return
        if self.frames and ms - self.frames[-1][0] > 225:
            self.frames.clear()
        self.frames.append((ms, features))
        elapsed = ms - self.frames[0][0]
        self.progress = min(elapsed / 425, len(self.frames) / 6, 1.0)
        self.hint = "Hold your gaze"
        if self.progress < 1:
            return
        data = np.array([values for _, values in self.frames])
        median = np.median(data, axis=0)
        spread = np.median(abs(data - median), axis=0)
        if np.any(spread[:4] > [1.5, 1.5, 0.027, 0.022]):
            self.hint = "Hold still for a moment"
            self.frames.clear()
            self.progress = 0
            return
        self.samples.append(Fixation(*self.target, tuple(median), tuple(data)))
        if len(self.samples) == self.split:
            self.model = (
                self.previous.recentered(self.samples)
                if self.previous
                else GazeMap.fit(self.samples)
            )
        if len(self.samples) == len(self.targets):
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

    def __init__(self, screens, model, gaze, dwell_ms=180, smoothing_ms=80):
        self.screens = screens
        self.model = model
        self.gaze = gaze
        self.dwell_ms = dwell_ms
        self.smoothing_ms = smoothing_ms
        self.history = deque(maxlen=128)
        self.clear()

    def clear(self, reason="Waiting for your gaze"):
        self.history.clear()
        self.reason = reason
        self.point = None

    def expire(self, ms):
        if self.point and ms - self.point.ms > self.gaze.stale_ms:
            self.clear("Waiting for a fresh frame")

    def push(self, ms, features, reason=""):
        if features is None:
            return self.clear(reason)
        if not self.model.in_range(features):
            return self.clear("Return to your calibration position")
        raw = self.model.estimate(features)
        screen = display_at(self.screens, *raw)
        if not screen:
            return self.clear("Look inside a display")
        if self.point and ms <= self.point.ms:
            return self.point
        if self.point and (
            self.point.screen != screen
            or ms - self.point.ms > min(self.gaze.stale_ms, self.gaze.gap_ms)
        ):
            self.clear()
        check = self.model.checks[screen.name]
        radius = max(36, min(screen.short * 0.14, check.noise * 1.3 + 12))
        if self.point and np.linalg.norm(raw - self.xy) > 2.0 * radius:
            self.clear()
        if self.point:
            alpha = 1 - np.exp(-(ms - self.point.ms) / max(1, self.smoothing_ms))
            self.xy += alpha * (raw - self.xy)
        else:
            self.xy = raw.copy()
        self.history.append((ms, self.xy.copy()))
        while (
            len(self.history) > self.gaze.samples
            and ms - self.history[1][0] > self.dwell_ms
        ):
            self.history.popleft()
        # Dwell cannot accumulate by moving slowly across a display.
        while (
            len(self.history) > 1
            and np.linalg.norm(self.history[0][1] - self.xy) > radius
        ):
            self.history.popleft()
        progress = min(
            1.0,
            len(self.history) / self.gaze.samples,
            (ms - self.history[0][0]) / self.dwell_ms,
        )
        jitter = np.std([value for _, value in self.history], axis=0)
        rx, ry = np.maximum([check.rx, check.ry], jitter * 1.6)
        x, y = self.xy
        if not check.usable(screen):
            reason = "Recalibrate for control"
        elif not screen.contains(x, y, rx, ry):
            reason = "Too close to a display edge"
        elif np.linalg.norm(jitter) > 0.55 * radius:
            reason = "Hold your gaze still"
        else:
            reason = ""
        self.reason = reason or ("Gaze settled" if progress >= 1 else "Settling")
        self.point = Point(
            ms,
            screen,
            float(x),
            float(y),
            float(rx),
            float(ry),
            float(progress),
            not reason,
            check.precise(screen),
            self.reason,
        )
        return self.point
