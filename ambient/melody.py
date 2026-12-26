"""Short, articulated whistle melodies. Classify relative steps, never absolute notes."""

from itertools import pairwise
from math import ceil, log2
from statistics import median

MIN_NOTES, MAX_NOTES = 3, 7
STEPS = ("up", "down", "same")

# These are verbs in the desktop session, never shell commands or free text.
COMMANDS = {
    "arm": "Speak once",
    "cancel": "Cancel",
    "confirm": "Confirm",
    "lens": "Precision lens",
    "point": "Move pointer",
    "focus": "Focus window",
    "display": "Focus display",
    "mic_off": "Turn off mic",
    "preview": "Return to Preview",
    "stop": "Stop all",
    "toggle": "Hide or show panel",
    "scroll_up": "Scroll up",
    "scroll_down": "Scroll down",
    "pause": "Pause media",
    "play": "Play media",
    **{f"workspace_{i}": f"Workspace {i}" for i in range(1, 11)},
}

# These can interrupt an active request. None can grant permission or resume
# an input. Use the same list in the audio worker and at the session boundary.
INTERRUPTS = ("cancel", "mic_off", "preview", "stop")
BEND_ACTIONS = (
    "arm",
    "cancel",
    "lens",
    *(c for c in COMMANDS if c not in ("arm", "cancel", "lens")),
    "ignore",
)

STARTERS = {
    "lens": "up-down",
    "point": "down-up",
    "focus": "up-same-down",
    "scroll_up": "up-up",
    "scroll_down": "down-down",
    "cancel": "down-same-down",
}

# Mirrored pairs with five intervals each. Dropping one note makes the
# phrase too short, and one altered pitch affects at most two intervals.
SIX_NOTES = {
    "lens": "up-up-same-down-down",
    "point": "down-down-same-up-up",
    "focus": "up-down-up-up-down",
    "cancel": "down-up-down-down-up",
    "scroll_up": "up-same-up-same-up",
    "scroll_down": "down-same-down-same-down",
    "arm": "same-up-up-up-same",
    "mic_off": "same-down-down-down-same",
}


def caution(pattern, action, patterns):
    """Explain a near match while editing. Live recognition stays exact."""
    steps = pattern.split("-")
    for key, other in patterns.items():
        if not other or key == action or pattern == other:
            continue
        name = COMMANDS[key]
        if pattern.startswith(other + "-"):
            return f"A long pause after note {other.count('-') + 2} would match {name}."
        if other.startswith(pattern + "-"):
            return f"{name} starts with this tune. Keep gaps short when whistling it."
        rival = other.split("-")
        if len(steps) == len(rival):
            changed = [
                i for i, (a, b) in enumerate(zip(steps, rival, strict=True)) if a != b
            ]
            if changed[-1] - changed[0] <= 1:
                return f"Close to {name}. One pitch can affect both steps around it."
    return ""


def check_patterns(patterns):
    """One unambiguous melody per action. An empty string mutes an inherited tune."""
    used = {}
    for key, pattern in patterns.items():
        if pattern == "":
            continue
        steps = pattern.split("-") if isinstance(pattern, str) else []
        if not (
            MIN_NOTES <= len(steps) + 1 <= MAX_NOTES
            and all(step in STEPS for step in steps)
            and any(step != "same" for step in steps)
        ):
            raise ValueError(
                f"whistle.patterns.{key} needs 2–6 steps with a pitch change. "
                "Use up, down or same, joined with hyphens."
            )
        if pattern in used:
            raise ValueError(f"Melody {pattern} already assigned to {used[pattern]}.")
        used[pattern] = COMMANDS[key]
    return patterns.copy()


def intervals(notes):
    """Leave a dead band between a repeated pitch and a clear step."""
    steps = []
    for a, b in pairwise(notes):
        difference = 12 * log2(b / a)
        if abs(difference) <= 0.45:
            steps.append("same")
        elif 1.25 <= abs(difference) <= 12.5:
            steps.append("up" if difference > 0 else "down")
        else:
            return None
    return "-".join(steps)


def guide(steps, patterns):
    """Describe exact continuations for display only. A prefix is never a command."""
    if not steps:
        return {}
    matches = [
        (key, tune)
        for key, tune in patterns.items()
        if tune == steps or tune.startswith(steps + "-")
    ]
    if not matches:
        return {}
    count = steps.count("-") + 2
    complete = next((key for key, tune in matches if tune == steps), "")
    if complete:
        title = "Pause for " + COMMANDS[complete]
        detail = "Or keep going" if len(matches) > 1 else "Hold your gaze"
        pattern = steps
    elif len(matches) == 1:
        key, pattern = matches[0]
        title = COMMANDS[key]
        detail = "Next · " + pattern.split("-")[count - 1].capitalize()
    else:
        pattern = steps
        title = f"{count} notes"
        detail = f"{len(matches)} possible tunes"
    return {
        "count": count,
        "pattern": pattern,
        "complete": bool(complete),
        "title": title,
        "detail": detail,
    }


class Melody:
    """Finish only after a pause. Never match a prefix or rescue a bad suffix."""

    RELEASE = 2

    def __init__(self, pause_ms=384, *, quick=False):
        from .audio import FRAME_MS

        self.frame_ms = FRAME_MS // 2 if quick else FRAME_MS
        self.min_frames, self.max_frames = (3, 24) if quick else (4, 18)
        self.quick = quick
        self.spread = 1.5 if quick else 0.8
        self.pause = ceil(pause_ms / self.frame_ms)
        if self.pause <= self.RELEASE:
            raise ValueError("Leave room for a gap between notes")
        self.reset()

    def reset(self):
        self.frames = []
        self.notes = []
        self.quiet = 0
        self.reason = ""
        self.finished = False

    def block(self, reason):
        self.reason = reason
        self.frames.clear()

    def end_note(self):
        total = len(self.frames)
        frames = [hz for hz in self.frames if hz is not None]
        self.frames = []
        if total < self.min_frames:
            self.block("short")
            return
        # A faint continuation may bridge a note. It cannot establish the
        # minimum length or make up more than two fifths of the note.
        if len(frames) < self.min_frames or 5 * len(frames) < 3 * total:
            self.block("masked")
            return
        # The attack and release can bend slightly around a stable middle.
        trim = len(frames) // 4 if self.quick else int(len(frames) >= 5)
        middle = frames[trim:-trim] if trim else frames
        if (
            12 * log2(max(middle) / min(middle)) > self.spread
            or 12 * log2(max(frames) / min(frames)) > 2 * self.spread
        ):
            self.block("unsteady")
            return
        self.notes.append(median(middle))
        if intervals(self.notes) is None:
            self.block("ambiguous")

    def observe(self, hz, *, clear=True):
        if self.finished:
            if hz is None:
                return None
            self.reset()
        if hz is not None:
            self.quiet = 0
            if not self.reason:
                if len(self.notes) >= MAX_NOTES:
                    self.block("many")
                elif len(self.frames) >= self.max_frames:
                    self.block("long")
                else:
                    self.frames.append(hz if clear else None)
            return None
        if not (self.frames or self.notes or self.reason):
            return None
        self.quiet += 1
        if self.quiet == self.RELEASE and self.frames:
            self.end_note()
        if self.quiet < self.pause:
            return None
        self.finished = True
        if self.reason:
            return None
        if len(self.notes) < MIN_NOTES:
            self.reason = "few"
            return None
        pattern = intervals(self.notes)
        if all(step == "same" for step in pattern.split("-")):
            self.reason = "repeated"
            return None
        return pattern
