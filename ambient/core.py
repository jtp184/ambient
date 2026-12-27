import math
from dataclasses import dataclass

from .effects import SENSITIVE
from .gestures import LEGACY_POSES, POSES, HandFilter
from .intent import Vocabulary
from .interaction import Interaction
from .settings import Settings

EMPTY_KINDS = frozenset(
    "blink cancel confirm focus hotkey input onset wake whistle".split()
)
VALUES = {
    "hand": ("None", *POSES, *LEGACY_POSES, "Unknown"),
    "contour": ("rise", "fall"),
    "target": ("agent", "os"),
    "voice": ("silent", "verbal"),
    "playback": ("start", "stop"),
    "level": tuple("01234"),
}
FREE_KINDS = frozenset(
    "yaw approval code gesture notice final window profile tree".split()
)


@dataclass(frozen=True)
class Event:
    ms: int
    kind: str
    value: str = ""
    utterance: int | None = None

    def __post_init__(self):
        if (
            not isinstance(self.ms, int)
            or isinstance(self.ms, bool)
            or self.ms < 0
            or not isinstance(self.kind, str)
            or not isinstance(self.value, str)
        ):
            raise ValueError("Expected nonnegative milliseconds and string kind/value")

        if self.utterance is not None and (
            self.kind not in ("onset", "final")
            or type(self.utterance) is not int
            or self.utterance < 0
        ):
            raise ValueError("Use a nonnegative utterance number on onset or final")
        if self.kind in EMPTY_KINDS:
            if self.value:
                raise ValueError("Unexpected event payload")
        elif self.kind in VALUES:
            if self.value not in VALUES[self.kind]:
                raise ValueError("Invalid event value")
        elif self.kind not in FREE_KINDS:
            raise ValueError("Unknown event kind")
        if self.kind == "yaw":
            try:
                float(self.value)
            except ValueError:
                raise ValueError("Expected yaw in degrees") from None


@dataclass(frozen=True)
class Speech:
    ms: int
    output: str | None
    utterance: int | None
    approval: tuple[str, int] | None
    source: str


class Router:
    def __init__(
        self,
        centers,
        level=2,
        require_window=False,
        *,
        settings=Settings(),
        vocabulary=None,
    ):
        self.settings = settings
        if not isinstance(require_window, bool):
            raise ValueError("require_window must be a boolean")
        self.require_window = require_window
        if (
            not isinstance(centers, dict)
            or not centers
            or any(not isinstance(k, str) or not k for k in centers)
            or any(
                type(x) not in (int, float) or abs(x) > 180 for x in centers.values()
            )
            or len(set(centers.values())) != len(centers)
            or not all(map(math.isfinite, centers.values()))
        ):
            raise ValueError("Need distinct finite calibrated yaw centers")
        self.centers = centers
        self.vocabulary = Vocabulary(centers, {} if vocabulary is None else vocabulary)
        self.now = -1
        self.last_utterance = -1
        self.held_gesture = ""
        self.last_code = ""
        self.speaking = False
        self.reset(level)

    def reset(self, level):
        if not isinstance(level, int) or isinstance(level, bool) or not 0 <= level <= 4:
            raise ValueError("level outside 0..4")
        self.level = level
        self.windows = dict.fromkeys(getattr(self, "windows", {}))
        self.hands = HandFilter(self.settings.controls)
        self.ui = Interaction(self.settings)
        self.cancel()
        self.output = self.candidate = None
        self.last = -1000
        self.count = 0

    def cancel(self):
        self.pending_action = None
        self.armed_until = -1
        self.trigger = None
        self.speech = None

    def pose(self, yaw):
        ordered = sorted(self.centers, key=lambda k: abs(yaw - self.centers[k]))
        best = ordered[0]
        delta = abs(yaw - self.centers[best])
        if (
            not math.isfinite(yaw)
            or delta > self.settings.gaze.radius_deg
            or len(ordered) > 1
            and abs(yaw - self.centers[ordered[1]]) - delta
            < self.settings.gaze.margin_deg
        ):
            self.output = self.candidate = None
            return
        if self.now - self.last > self.settings.gaze.gap_ms or self.candidate != best:
            self.count = 0
            self.output = None
        elif self.last == self.now:
            return
        self.candidate = best
        self.last = self.now
        self.count += 1
        if self.count >= self.settings.gaze.samples:
            self.output = best

    def update_window(self, value):
        output, sep, token = value.rpartition("=")
        if (
            not sep
            or output not in self.centers
            or (
                token
                and (
                    not token.isascii()
                    or not token.isdecimal()
                    or not 0 < int(token) < 2**64
                )
            )
        ):
            raise ValueError("Expected output=positive_container_id or output=")
        container = int(token) if token else None
        if output in self.windows and container == self.windows[output]:
            return
        if container is not None and container in self.windows.values():
            raise ValueError("Clear the previous output before moving a container")
        if self.ui.target == "os":
            if (self.speech and self.speech.output == output) or (
                self.pending_action and self.pending_action[1]["output"] == output
            ):
                self.cancel()
        self.windows[output] = container

    def advance(self, ms):
        if ms < self.now:
            raise ValueError("Out of order event")
        self.now = ms
        if self.now - self.last > self.settings.gaze.stale_ms:
            self.output = None
        if self.speech and self.now - self.speech.ms > self.settings.timing.speech_ms:
            self.speech = None
        if self.ui.pending and self.now > self.ui.pending[1]:
            self.ui.pending = None
        if self.pending_action and self.now > self.pending_action[0]:
            self.pending_action = None

    def track(self, ms, output):
        """Accept an already stabilized, calibrated screen from the desktop tracker."""
        if output is not None and output not in self.centers:
            raise ValueError("Unknown display")
        self.advance(ms)
        self.output = output if self.level >= 2 else None
        self.candidate = None
        self.last = ms

    def feed(self, e, *, application=""):
        self.advance(e.ms)
        if e.kind == "level":
            self.reset(int(e.value))
        if e.kind == "playback":
            self.hands.reset()
            self.speaking = e.value == "start"
            self.cancel()
        if e.kind == "contour":
            if (
                self.speaking
                or self.level < 2
                or "whistle" not in self.settings.controls.triggers
            ):
                return
            meaning = self.settings.whistle.meaning(e.value, self.settings.controls)
            if meaning == "confirm":
                if not self.pending_action or not self.settings.desktop.can_confirm(
                    self.pending_action[1]["action"], "whistle"
                ):
                    return
                e = Event(e.ms, "confirm")
            elif meaning in ("arm", "cancel"):
                e = Event(e.ms, "whistle" if meaning == "arm" else "cancel")
            else:
                return
        if e.kind == "cancel":
            self.cancel()
            self.ui.pending = None
            return
        if self.level < 2:
            return
        if e.kind == "window":
            self.update_window(e.value)
            return
        if e.kind == "yaw":
            self.pose(float(e.value))
        controls = self.settings.controls
        if e.kind in ("hotkey", "wake", "whistle") and e.kind not in controls.triggers:
            return
        if e.kind == "hand":
            if self.level < 3 or self.speaking:
                return
            edge = self.hands.observe(e.ms, e.value)
            if not edge:
                return
            e = Event(e.ms, "gesture", edge)
        if e.kind == "code" and not controls.codes:
            return
        if e.kind == "gesture" and not controls.gestures:
            return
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
            if self.level >= 3 and not self.speaking:
                meaning = self.settings.hands.actions().get(e.value)
                if meaning == "cancel":
                    self.cancel()
                    self.ui.pending = None
                    return
                if meaning == "confirm" and self.pending_action:
                    if not self.settings.desktop.can_confirm(
                        self.pending_action[1]["action"], "gesture"
                    ):
                        return
                    e = Event(e.ms, "confirm")
        preview = self.ui.handle(e, self)
        if preview or self.speaking:
            return preview
        if self.pending_action:
            _, action = self.pending_action
            if e.kind in (
                "confirm",
                "onset",
                "hotkey",
                "whistle",
                "wake",
                "focus",
            ):
                self.pending_action = None
                if e.kind == "confirm" and self.output == action["output"]:
                    return action
        if e.kind == "focus" and self.output and self.ui.target == "os":
            self.cancel()
            if "focus" not in controls.disabled_actions:
                return self.propose({"action": "focus", "output": self.output})

        if e.kind in ("hotkey", "wake", "whistle"):
            if self.ui.pending and e.kind not in controls.approval_triggers:
                return
            self.trigger = e.kind
            self.armed_until = self.now + self.settings.timing.arm_ms
            self.speech = None
        if e.kind == "onset":
            if e.utterance is not None:
                if e.utterance <= self.last_utterance:
                    return
                self.last_utterance = e.utterance
            elif self.last_utterance >= 0:
                return
            self.speech = None
            if (self.output or self.ui.target == "agent") and (
                self.now <= self.armed_until
                or (self.level == 4 and controls.open_listening and not self.ui.pending)
            ):
                self.speech = Speech(
                    self.now,
                    self.output,
                    e.utterance,
                    self.ui.pending,
                    self.trigger if self.now <= self.armed_until else "open",
                )
            self.armed_until = -1
            self.trigger = None
        if e.kind == "final" and self.speech:
            if e.utterance != self.speech.utterance:
                return
            speech = self.speech
            output = speech.output
            self.speech = None
            if speech.approval != self.ui.pending:
                return
            if self.ui.target == "agent":
                return self.ui.dictate(e.value, self.now)
            command = self.vocabulary.for_app(application).resolve(e.value)
            if command and command["action"] == "reply":
                return command
            if command and command.get("destination", output) in self.centers:
                action = dict(output=output, **command)
                if command["action"] in {"move", "close", "type", "scroll", "hotkey"}:
                    container = self.windows.get(output)
                    if container is not None:
                        action["container"] = container
                    elif self.require_window or output in self.windows:
                        return
                if command["action"] not in controls.disabled_actions:
                    return self.propose(action, speech.source)

    def propose(self, action, source=None):
        if (
            source in self.settings.controls.confirm_sources
            or action["action"] in SENSITIVE
            or action["action"] in self.settings.controls.confirm_actions
        ):
            return self.request_confirmation(action)
        return action

    def request_confirmation(self, action):
        self.hands.reset()
        self.pending_action = (
            self.now + self.settings.timing.confirm_ms,
            action.copy(),
        )
        return {"action": "confirm_required", "proposal": action}
