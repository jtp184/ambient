"""One smooth out-and-back whistle, in 16 ms pitch observations."""

from itertools import pairwise
from math import log2
from statistics import median


def bend(pitches):
    """Recognize one deliberate turn. Neither a plateau nor two steps count."""
    if not 14 <= len(pitches) <= 48:
        return None
    notes = [12 * log2(hz / pitches[0]) for hz in pitches]
    if any(abs(b - a) > 2.5 for a, b in pairwise(notes)):
        return None
    smoothed = [notes[0]]
    for i in range(1, len(notes) - 1):
        smoothed.append(median(notes[i - 1 : i + 2]))
    smoothed.append(notes[-1])
    start = median(smoothed[:3])
    end = median(smoothed[-3:])
    if abs(start - end) > 2.5:
        return None
    for direction, label in ((1, "arch"), (-1, "dip")):
        path = [direction * v for v in smoothed]
        turn = path.index(max(path))
        if not 5 <= turn <= len(path) - 6:
            continue
        if not 0.25 <= turn / (len(path) - 1) <= 0.75:
            continue
        legs = [path[: turn + 1], path[turn:][::-1]]
        if all(sweep(leg) for leg in legs):
            return label
    return None


def sweep(leg):
    travel = leg[-1] - median(leg[:3])
    if not 3 <= travel <= 10:
        return False
    steps = [b - a for a, b in pairwise(leg)]
    return (
        sum(step >= 0.12 for step in steps) >= 4
        and max(steps) <= 0.45 * travel
        and sum(max(0, -step - 0.06) for step in steps) <= 0.55
    )


class Bends:
    """Latch invalid breaths until release, with room for a single missed frame."""

    RELEASE = 8

    def __init__(self, low, high):
        self.low = low
        self.high = high
        self.reset()

    def reset(self, *, interrupted=False):
        self.peaks = []
        self.quiet = 0
        self.blocked = interrupted
        self.bridged = False
        self.clear = 0

    def observe(self, hz, *, clear=True):
        if hz is None:
            if not self.peaks and not self.blocked:
                return None
            self.quiet += 1
            if self.quiet < self.RELEASE:
                return None
            result = None
            if not self.blocked and 2 * self.clear >= len(self.peaks):
                result = bend(self.peaks)
            self.reset()
            return result
        if not self.low <= hz <= self.high or len(self.peaks) >= 48:
            self.blocked = True
        if self.quiet:
            if self.quiet > 1 or self.bridged:
                self.blocked = True
            self.bridged = True
            self.quiet = 0
        if not self.blocked:
            self.peaks.append(hz)
            self.clear += int(clear)
        return None
