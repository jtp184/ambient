"""Visual feedback between camera samples. Never produces a command target."""

from math import exp, hypot

import numpy as np


class Reticle:
    """Follow a fixation quietly and glide through a corroborated sweep."""

    def __init__(self):
        self.clear()

    def clear(self):
        self.last = self.raw = self.step = self.pursuit = None
        self.xy = self.goal = self.velocity = self.tick = None

    def position(self, tracker, now):
        point = tracker.point
        screen = point.screen
        measured = np.array((point.x, point.y))
        raw = tracker.visual_sample
        gap = min(200, tracker.gaze.gap_ms, tracker.gaze.stale_ms)
        if (
            not tracker.smoothing_ms
            or self.last is None
            or self.last.screen != screen
            or not 0 <= point.ms - self.last.ms <= gap
            or not 0 <= now - self.tick <= gap
        ):
            self.xy = self.goal = measured
            self.velocity = np.zeros(2)
            self.raw = raw
            self.step = self.pursuit = None
            self.tick = now
            self.last = point
        elif point.ms > self.last.ms:
            self.sample(measured, raw, point, tracker.radius(screen))
            self.last = point

        # Predict no further than 32 ms or 16 logical pixels. The half-tick
        # accounts for drawing time. Fade the lead if the camera stalls.
        goal = self.goal
        if self.pursuit is not None and (speed := hypot(*self.pursuit)):
            age = now - point.ms
            direction = self.pursuit / speed
            lead = min(32, max(0, age + 8)) * speed
            lead = min(16, lead) * max(0, min(1, (140 - age) / 60))
            # The velocity filter can already be ahead of the measurement
            # during deceleration. Include that distance in the same budget.
            ahead = (goal - self.raw) @ direction
            goal = goal + direction * min(lead, 16 - ahead)
        goal = np.clip(
            goal,
            (screen.x, screen.y),
            (screen.x + screen.width - 1, screen.y + screen.height - 1),
        )
        self.glide(goal, now - self.tick, tracker.smoothing_ms)
        self.tick = now
        # A settled ring stays within its center dot of the actionable point.
        if point.ready:
            error = self.xy - measured
            self.xy = measured + error * (3 / max(3, hypot(*error)))
        return tuple(round(float(v)) for v in self.xy)

    def glide(self, goal, dt, smoothing_ms):
        delta = goal - self.xy
        distance = hypot(*delta)
        if distance < 0.25:
            self.xy = goal
            self.velocity = np.zeros(2)
        elif dt:
            # Exact critically damped spring over this display tick. Keep the
            # velocity continuous across camera updates, brake on reversals.
            slow = min(52, smoothing_ms * 0.30)
            scale = 8 if self.pursuit is not None else 15
            tau = 17 + slow / (1 + (distance / scale) ** 2)
            velocity = np.where(self.velocity * delta > 0, self.velocity, 0)
            slope = velocity - delta / tau
            decay = exp(-dt / tau)
            move = delta + (slope * dt - delta) * decay
            self.xy = self.xy + np.clip(
                move, np.minimum(0, delta), np.maximum(0, delta)
            )
            self.velocity = (velocity - slope * (dt / tau)) * decay

    def sample(self, measured, raw, point, radius):
        dt = point.ms - self.last.ms
        previous = self.step
        self.step = None if raw is None or self.raw is None else (raw - self.raw) / dt
        self.raw = raw
        if point.ready or self.step is None:
            # A seam or gap has no same-screen evidence. Hold the ring until
            # the tracker settles on one display or reports tracking loss.
            self.goal = measured if point.trusted else self.xy
            self.pursuit = None
            return
        if self.pursuit is None:
            if point.trusted or hypot(*(raw - measured)) < 2 * radius:
                self.goal = measured
            if previous is None:
                return
            # Two similar velocities distinguish pursuit from a single
            # spurious detection or a saccade followed by a fixation.
            a, b = hypot(*previous), hypot(*self.step)
            if (
                min(a, b) < max(0.10, radius / 300, 0.38 * max(a, b))
                or previous @ self.step < 0.75 * a * b
            ):
                return
            self.goal = raw
            self.pursuit = (previous + self.step) / 2
            return

        # Follow the path through noisy samples. Reverting to the previous
        # fixation on every unconfirmed frame makes a fast sweep snap back.
        travel = self.pursuit * dt
        residual = raw - self.goal - travel
        if hypot(*residual) > max(2 * radius, 1.5 * hypot(*travel)):
            # Wait for corroboration of a new jump.
            if point.trusted:
                self.goal = measured
            self.pursuit = None
            return
        # When the travel is close to the noise radius a single slow sample
        # is common, even during a smooth sweep. Brake for a clear reversal,
        # a stop, or a marked slowdown after a large step at low camera FPS.
        threshold = 0.30 if hypot(*travel) > 1.5 * radius else -0.50
        stopped = hypot(*self.step) < 0.10
        if stopped or self.step @ self.pursuit <= threshold * (
            self.pursuit @ self.pursuit
        ):
            self.goal = raw
            self.pursuit = np.zeros(2) if stopped else None
        else:
            self.goal = self.goal + travel + 0.55 * residual
            self.pursuit = self.pursuit + 0.26 * residual / dt
