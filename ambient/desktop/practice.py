"""Point at known targets without capturing the screen or moving the pointer."""

from dataclasses import dataclass
from itertools import pairwise
from math import hypot
from statistics import median

from .session import Lens

# Grid center, square size, and highlighted cell relative to the center.
# Change one cell at a time on a fixed grid, then test two larger jumps.
# Each position comes back with the other method in the second pass.
LOCATIONS = (
    (0.26, 0.30, 44, (0, 0)),
    (0.26, 0.30, 44, (1, 0)),
    (0.72, 0.33, 24, (0, 0)),
    (0.72, 0.33, 24, (0, -1)),
    (0.29, 0.69, 24, (0, 0)),
    (0.71, 0.67, 44, (0, 0)),
)
GAP = 8
FEEDBACK_MS = 900
OUTCOMES = {
    "hit": "Hit",
    "miss": "Missed the square",
    "neighbor": "Neighboring square",
    "other": "Different display",
    "withheld": "No settled gaze",
    "timeout": "Lens timed out",
    "lost": "Target outside the lens",
    "skip": "Skipped",
}


@dataclass(frozen=True)
class Target:
    x: int
    y: int
    size: int
    method: str
    cell: tuple[int, int] = (0, 0)

    @property
    def switched(self):
        return self.cell != (0, 0)

    def squares(self):
        """Share exact half-open logical pixel bounds between drawing and scoring."""
        col, row = self.cell
        for dy in (-1, 0, 1):
            for dx in (-1, 0, 1):
                yield (
                    self.x - self.size // 2 + (dx - col) * (self.size + GAP),
                    self.y - self.size // 2 + (dy - row) * (self.size + GAP),
                    (dx, dy) == self.cell,
                )

    def score(self, x, y):
        for left, top, goal in self.squares():
            if left <= x < left + self.size and top <= y < top + self.size:
                return "hit" if goal else "neighbor"
        return "miss"


@dataclass(frozen=True)
class Attempt:
    target: Target
    outcome: str
    elapsed: int
    error: float | None
    zoom: int


def summarize(attempts):
    """Include every attempt in counts, only same-screen placements in medians."""
    placed = [a for a in attempts if a.error is not None]
    return {
        "total": len(attempts),
        **{k: sum(a.outcome == k for a in attempts) for k in OUTCOMES},
        "placed": len(placed),
        "error": round(median(a.error for a in placed)) if placed else None,
        "ms": round(median(a.elapsed for a in placed)) if placed else None,
        "second_zoom": sum(a.zoom >= 8 for a in attempts),
    }


class Practice:
    """One screen, with optional direct pointing when its grade permits it.

    The caller supplies the same fresh, settled observations as Session.point
    and resets the live tracker whenever the view changes. No sensor data or
    individual landing positions are needed in the completed report.
    """

    def __init__(self, screen, check, now):
        if not check.usable(screen):
            raise ValueError("Check your calibration before practicing here.")
        self.screen = screen
        self.targets = []
        # Balance the first method across locations, with both sizes in each.
        for repeat in (False, True):
            for i, (u, v, size, cell) in enumerate(LOCATIONS):
                direct = (i in (0, 1, 4)) != repeat
                if direct and not check.precise(screen):
                    continue
                x, y = screen.point(u, v)
                x = round(x) + cell[0] * (size + GAP)
                y = round(y) + cell[1] * (size + GAP)
                self.targets.append(
                    Target(x, y, size, "Direct" if direct else "Lens", cell)
                )
        self.attempts = []
        self.start(now)

    def start(self, now):
        self.index = len(self.attempts)
        self.start_ms = now
        self.lens = None
        self.lens_until = 0
        self.feedback_until = 0
        self.feedback = ""
        self.landing = None

    @property
    def finished(self):
        return self.index == len(self.targets)

    @property
    def target(self):
        return self.targets[self.index]

    @property
    def outside(self):
        t, lens = self.target, self.lens
        return bool(lens) and not (
            lens.left <= t.x < lens.left + lens.width
            and lens.top <= t.y < lens.top + lens.height
        )

    def view(self):
        """The board is drawn in screen-local coordinates, never desktop pixels."""
        screen, target, lens = self.screen, self.target, self.lens
        return {
            "number": self.index + 1,
            "total": len(self.targets),
            "method": target.method,
            "size": target.size,
            "switched": target.switched,
            "squares": [
                {"x": x - screen.x, "y": y - screen.y, "goal": goal}
                for x, y, goal in target.squares()
            ],
            "left": lens.left - screen.x if lens else 0,
            "top": lens.top - screen.y if lens else 0,
            "width": lens.width if lens else screen.width,
            "height": lens.height if lens else screen.height,
            "zoom": lens.factor if lens else 1,
            "outside": self.outside,
            "feedback": self.feedback,
            "hit": bool(self.feedback and self.attempts[-1].outcome == "hit"),
            "landing": [self.landing[0] - screen.x, self.landing[1] - screen.y]
            if self.landing
            else [],
        }

    def record(self, now, outcome, point=None):
        error = None
        if point:
            x, y = round(point.x), round(point.y)
            error = hypot(x - self.target.x, y - self.target.y)
            outcome = self.target.score(x, y)
            self.landing = x, y
        self.attempts.append(
            Attempt(
                self.target,
                outcome,
                now - self.start_ms,
                error,
                self.lens.factor if self.lens else 1,
            )
        )
        self.feedback = OUTCOMES[outcome]
        if error is not None:
            self.feedback += f"  ·  {round(error)} px from center"
        self.feedback_until = now + FEEDBACK_MS
        # Show the landing back on the original board, including a miss.
        self.lens = None
        self.lens_until = 0

    def tick(self, now):
        if self.feedback and now >= self.feedback_until:
            self.start(now)
            return True
        if self.lens and now > self.lens_until:
            self.record(now, "timeout")
            return True
        return False

    def act(self, now, action, point):
        """Return True if the board changed. Ignore unrelated or repeated keys."""
        if self.finished or self.feedback:
            return False
        if self.tick(now):
            return True
        if action == "skip":
            self.record(now, "lost" if self.outside else "skip")
            return True
        if action == "lens" and self.target.method == "Lens":
            if self.lens and self.lens.parent:
                self.lens = self.lens.parent
                self.lens_until = now + Lens.TIMEOUT_MS
                return True
        elif action != "point" or (self.target.method == "Lens" and not self.lens):
            return False

        if self.lens:
            point = self.lens.project(point)
        if not point or not point.ready or (action == "point" and not point.precise):
            self.record(now, "withheld")
        elif point.screen != self.screen:
            self.record(now, "other")
        elif action == "lens":
            self.lens = Lens.around(point, self.lens)
            self.lens_until = now + Lens.TIMEOUT_MS
        else:
            self.record(now, None, point)
        return True

    def report(self):
        if not self.finished:
            raise ValueError("Finish the practice round first.")
        rows = []
        for method in ("Direct", "Lens"):
            group = [a for a in self.attempts if a.target.method == method]
            if group:
                pairs = [(a, b) for a, b in pairwise(group) if b.target.switched]
                rows.append(
                    {
                        "method": method,
                        **summarize(group),
                        "pairs": len(pairs),
                        "pair_hits": sum(
                            a.outcome == b.outcome == "hit" for a, b in pairs
                        ),
                        "sizes": [
                            {
                                "size": size,
                                **summarize(
                                    [a for a in group if a.target.size == size]
                                ),
                            }
                            for size in (24, 44)
                        ],
                    }
                )
        return rows
