import math
from dataclasses import dataclass

from .intent import parse
from .interaction import Interaction


@dataclass(frozen=True)
class Event:
    ms: int
    kind: str
    value: str = ""

    def __post_init__(self):
        if (
            not isinstance(self.ms, int)
            or isinstance(self.ms, bool)
            or self.ms < 0
            or not isinstance(self.kind, str)
            or not isinstance(self.value, str)
        ):
            raise ValueError("Expected nonnegative milliseconds and string kind/value")


class Router:
    def __init__(self, centers, level=2):
        if (
            len(centers) < 2
            or len(set(centers.values())) != len(centers)
            or not all(map(math.isfinite, centers.values()))
        ):
            raise ValueError("Need distinct finite calibrated yaw centers")
        self.centers = centers
        self.now = -1
        self.held_gesture = ""
        self.last_code = ""
        self.speaking = False
        self.reset(level)

    def reset(self, level):
        if not isinstance(level, int) or isinstance(level, bool) or not 0 <= level <= 4:
            raise ValueError("level outside 0..4")
        self.level = level
        self.ui = Interaction()
        self.cancel()
        self.output = self.candidate = None
        self.last = -1000
        self.count = 0

    def cancel(self):
        self.pending_action = None
        self.armed_until = -1
        self.speech = None

    def pose(self, yaw):
        ordered = sorted(self.centers, key=lambda k: abs(yaw - self.centers[k]))
        best, second = ordered[:2]
        delta = abs(yaw - self.centers[best])
        if (
            not math.isfinite(yaw)
            or delta > 15
            or abs(yaw - self.centers[second]) - delta < 3
        ):
            self.output = self.candidate = None
            return
        if self.now - self.last > 200 or self.candidate != best:
            self.count = 0
            self.output = None
        elif self.last == self.now:
            return
        self.candidate = best
        self.last = self.now
        self.count += 1
        if self.count >= 3:
            self.output = best

    def feed(self, e):
        if e.ms < self.now:
            raise ValueError("Out of order event")
        self.now = e.ms
        if e.kind == "level":
            self.reset(int(e.value))
        if e.kind == "playback":
            if e.value not in {"start", "stop"}:
                raise ValueError("Invalid playback state")
            self.speaking = e.value == "start"
            self.cancel()
        if e.kind == "cancel":
            self.cancel()
            self.ui.pending = None
            return
        if self.level < 2:
            return
        if e.kind == "yaw":
            self.pose(float(e.value))
        if self.now - self.last > 300:
            self.output = None
        if self.ui.pending and self.now > self.ui.pending[1]:
            self.ui.pending = None
        if e.kind == "code":
            if self.last_code == e.value:
                return
            self.last_code = e.value
        if e.kind == "gesture":
            if e.value in ("", "None"):
                self.held_gesture = ""
                return
            if self.held_gesture:
                return
            self.held_gesture = e.value
        preview = self.ui.handle(e, self)
        if preview or self.speaking:
            return preview
        if self.pending_action:
            expires, action = self.pending_action
            if self.now > expires or e.kind in (
                "cancel",
                "confirm",
                "onset",
                "hotkey",
                "whistle",
                "wake",
                "focus",
            ):
                self.pending_action = None
                if (
                    e.kind == "confirm"
                    and self.now <= expires
                    and self.output == action["output"]
                ):
                    return action
        if e.kind == "focus" and self.output and self.ui.target == "os":
            self.cancel()
            return {"action": "focus", "output": self.output}

        if e.kind in ("hotkey", "wake", "whistle"):
            self.armed_until = self.now + 2000
            self.speech = None
        if e.kind == "onset":
            self.speech = None
            if (self.output or self.ui.target == "agent") and (
                self.now <= self.armed_until
                or (self.level == 4 and not self.ui.pending)
            ):
                self.speech = (self.now, self.output)
            self.armed_until = -1
        if e.kind == "final" and self.speech:
            onset, output = self.speech
            self.speech = None
            if self.now - onset > 5000:
                return
            if self.ui.target == "agent":
                return self.ui.dictate(e.value, self.now)
            command = parse(e.value)
            if command and command.get("destination", output) in self.centers:
                action = dict(output=output, **command)
                if command["action"] in ("type", "close"):
                    self.pending_action = (self.now + 3000, action)
                    return dict(action="confirm_required", proposal=action)
                return action
