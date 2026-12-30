"""One microphone-only run from comfortable pitches to verified whistle shapes."""

from dataclasses import replace
from math import ceil

from ..audio import FRAME_MS
from ..melody import Melody
from ..whistle import Whistles
from .whistles import TIPS, Coach, bend_depth, held_pitch, suggested_band


def basic_patterns(mode):
    if mode == "melodies":
        return ["up-down", "down-up"]
    first = ["arch", "dip"] if mode == "bends" else ["rise", "fall"]
    return first if mode == "glides" else [*first, "up-down"]


def closing_pause(gaps):
    """Separate the four short gaps from the break between two triplets."""
    a, b, rest, c, d = gaps
    longest = max(a, b, c, d)
    # Leave one full input block on both sides, even in quick-note mode.
    # Don't turn a long wait for instructions into a sluggish live detector.
    midpoint = longest + min(192, (rest - longest) / 2)
    pause = max(256, ceil(midpoint / FRAME_MS) * FRAME_MS)
    if longest + FRAME_MS <= pause <= min(800, rest - FRAME_MS):
        return pause
    return None


class PauseTrial:
    """Measure six releases without grading the pitch or shape of a note."""

    def __init__(self, options):
        self.options = options
        # Share the live detector's duration and release limits, but don't
        # send these notes through its pitch-spread or interval checks.
        self.limits = Melody(quick=options.quick_notes)
        self.reset()

    def reset(self):
        self.voiced = self.in_band = 0
        self.count = 0
        self.gaps = []
        self.levels = []
        self.peak = 0
        self.quiet = 0
        self.unclear = 0
        self.retry = False

    def fail(self, message):
        self.reset()
        self.retry = True
        return message + " Pause, then start both groups again."

    def observe(self, hz, quiet, level):
        limits = self.limits
        if hz is None and not quiet:
            # Preserve a completed release through a smeared attack. A
            # partial one must start over. Never add this time to the gap.
            if self.quiet < limits.RELEASE * limits.frame_ms:
                self.quiet = 0
            self.unclear += limits.frame_ms
            if self.unclear > 64 and (self.voiced or self.count):
                return self.fail("Let the whistle fade fully between notes.")
            return None
        self.unclear = 0
        if hz is not None:
            if self.retry:
                self.quiet = 0
                return None
            if self.quiet >= limits.RELEASE * limits.frame_ms and self.count:
                if self.quiet >= 800 and self.count != 3:
                    # The user restarted after an incomplete attempt. This
                    # fresh note can become the first beat of the next group.
                    self.reset()
                else:
                    self.gaps.append(self.quiet)
            self.quiet = 0
            self.voiced += 1
            self.peak = max(self.peak, level)
            self.in_band += self.options.low_hz <= hz <= self.options.high_hz
            return None
        self.quiet += limits.frame_ms
        if self.quiet >= 480:
            self.retry = False
        if not self.voiced or self.quiet != limits.RELEASE * limits.frame_ms:
            return None
        if self.voiced < limits.min_frames:
            return self.fail(TIPS["short"])
        if self.voiced > limits.max_frames:
            return self.fail(TIPS["long"])
        # Ignore brief excursions, but don't count unrelated out-of-band tones.
        if self.in_band * 2 < self.voiced:
            return self.fail("Whistle within your range.")
        self.count += 1
        self.levels.append(self.peak)
        self.peak = 0
        self.voiced = self.in_band = 0
        if self.count == 6:
            pause = closing_pause(self.gaps)
            if pause:
                return pause
            return self.fail(
                "Leave shorter gaps within groups and a longer break between them."
            )
        return None


class CalibrationCoach(Coach):
    """Keep draft settings in the test worker. Never change the live profile."""

    def __init__(self, options, checkpoint):
        self.patterns = basic_patterns(options.mode)
        self.pitches = list(checkpoint.get("pitches", []))
        self.band = checkpoint.get("band", [])
        self.pause = checkpoint.get("pause", 0)
        self.matched = list(checkpoint.get("matched", []))
        self.feedback = ""
        self.retry = False
        if self.band:
            options = replace(options, low_hz=self.band[0], high_hz=self.band[1])
        if self.pause:
            options = replace(options, pause_ms=self.pause)
        super().__init__(options, guided=True)
        self.options = options
        self.timing = PauseTrial(options)

    @property
    def stage(self):
        if not self.band:
            return "range"
        if not self.pause:
            return "timing"
        return "review" if self.matched == self.patterns else "patterns"

    def cancel(self, *, gap=False):
        super().cancel(gap=gap)
        self.timing.reset()
        self.feedback = self.hint
        self.retry = gap

    def checkpoint(self):
        return {
            "stage": self.stage,
            "pitches": self.pitches.copy(),
            "band": self.band,
            "pause": self.pause,
            "matched": self.matched.copy(),
            "patterns": self.patterns,
            "count": self.timing.count,
            "volumes": self.timing.levels.copy(),
            "currentLevel": self.timing.peak,
            "gaps": self.timing.gaps.copy(),
            "feedback": self.feedback,
            "retry": self.retry,
        }

    def take_range(self):
        hz = held_pitch(list(self.trace), self.whistles.melody.frame_ms)
        if not hz:
            self.retry = True
            self.feedback = "Hold one steady pitch for half a second, then pause."
            return
        self.retry = False
        if not self.pitches:
            self.pitches.append(hz)
            self.feedback = f"Low note heard at {hz} Hz."
            return
        band = suggested_band([self.pitches[0], hz])
        if not band:
            self.retry = True
            self.pitches[0] = min(self.pitches[0], hz)
            self.feedback = "Try a higher note. Leave at least 300 Hz between pitches, more near the limits."
            return
        if self.options.mode == "bends" and bend_depth(*band) < 4:
            self.pitches.clear()
            self.retry = True
            self.feedback = (
                "Bends need more room. Start lower and leave a wider gap in pitch."
            )
            return
        self.pitches = sorted([self.pitches[0], hz])
        self.band = band
        self.options = replace(self.options, low_hz=band[0], high_hz=band[1])
        self.timing = PauseTrial(self.options)
        self.feedback = f"Range measured at {band[0]}–{band[1]} Hz."

    def push(self, ms, frame):
        if self.stage == "review":
            return None
        previous = self.whistles.melody.finished
        result = super().push(ms, frame)
        completed = not previous and self.whistles.melody.finished
        stage = self.stage
        if stage == "range" and completed:
            self.take_range()
        elif stage == "timing":
            for (hz, quiet), level in zip(
                self.whistles.readings, self.block_levels, strict=True
            ):
                value = self.timing.observe(hz, quiet, level)
                if self.timing.count:
                    self.retry = False
                    self.feedback = (
                        "Pause now, then whistle three more notes."
                        if self.timing.count == 3
                        else "Keep the notes short and separate."
                    )
                if isinstance(value, int):
                    self.pause = value
                    self.options = replace(self.options, pause_ms=value)
                    self.feedback = f"Final pause set to {value} ms for the checks."
                    break
                if value:
                    self.retry = True
                    self.feedback = value
        elif stage == "patterns" and completed:
            target = self.patterns[len(self.matched)]
            self.retry = True
            if self.pattern_count > 1:
                self.feedback = "One shape at a time. Pause before the next whistle."
            elif self.pattern == target:
                self.matched.append(target)
                self.retry = False
                self.feedback = (
                    f"Matched {target.replace('-', ' then ')}. Follow the next shape."
                )
            elif self.pattern:
                self.feedback = f"Heard {self.pattern.replace('-', ' then ')}. Try the highlighted shape again."
            elif self.whistles.melody.reason == "range":
                self.feedback = f"Keep the whole shape between {self.band[0]} and {self.band[1]} Hz."
            elif target in ("rise", "fall"):
                self.feedback = (
                    "Make one smooth, continuous glide. Change pitch a little more."
                )
            elif target in ("arch", "dip"):
                self.feedback = "Sweep farther and return near your starting pitch in the same breath."
            else:
                self.feedback = self.summary()["tip"] or "No clear shape. Try again."
        if stage != self.stage:
            # The next stage must actually use the proposed range and pause.
            self.whistles = Whistles(
                self.options, practice=self.options.mode == "glides"
            )
            self.clear_trace()
            self.pattern = ""
            self.pattern_count = 0
            self.hint = ""
        if result or stage != self.stage:
            summary = result[1] if result else self.summary()
            return "whistle_test", {**summary, "calibration": self.checkpoint()}
        return None
