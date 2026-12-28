"""Bind a desktop action to one observed gaze point and one window identity."""

from collections import deque
from dataclasses import dataclass, replace
from itertools import count

from ..core import Event
from ..effects import EFFECTS, SENSITIVE
from ..gestures import HandFilter
from ..intent import phrase_key
from ..melody import COMMANDS, INTERRUPTS
from . import actuation, x11
from .mapping import Screen
from .tracking import Point

# A settings edit can replace Session without restarting the microphone
# process. A delayed recognition must never match an arm in the new session.
_requests = count(1)


@dataclass(frozen=True)
class Lens:
    """An area of a single frozen display crop, in original coordinates."""

    TIMEOUT_MS = 10000

    screen: Screen
    left: int
    top: int
    width: int
    height: int
    factor: int = 4
    parent: "Lens | None" = None

    @classmethod
    def around(cls, point, parent=None):
        """Fit the uncertainty region into the initial view if possible.

        For the next zoom the point has already been mapped to the original
        desktop. Limit the new crop to pixels in the existing image.
        """
        s = point.screen
        if parent:
            if parent.screen != s or parent.parent:
                raise ValueError("Look inside the magnified area.")
            factor = parent.factor * 4
            x, y, w, h = parent.left, parent.top, parent.width, parent.height
        else:
            x, y, w, h = s.x, s.y, s.width, s.height
            factor = 2 if max(point.rx / w, point.ry / h) > 0.125 else 4
        width, height = max(1, s.width // factor), max(1, s.height // factor)
        left = max(x, min(round(point.x) - width // 2, x + w - width))
        top = max(y, min(round(point.y) - height // 2, y + h - height))
        return cls(s, left, top, width, height, factor, parent)

    def project(self, point):
        if not point or point.screen != self.screen:
            return None
        s = self.screen
        sx, sy = self.width / s.width, self.height / s.height
        return replace(
            point,
            x=min(s.x + s.width - 1, self.left + (point.x - s.x) * sx),
            y=min(s.y + s.height - 1, self.top + (point.y - s.y) * sy),
            rx=point.rx * sx,
            ry=point.ry * sy,
            precise=point.trusted,
        )

    def outline(self, rect):
        """Project a window rectangle into the current frozen view."""
        x, y, w, h = rect
        sx, sy = self.screen.width / self.width, self.screen.height / self.height
        return (
            round((x - self.left) * sx),
            round((y - self.top) * sy),
            round(w * sx),
            round(h * sy),
        )


@dataclass(frozen=True)
class Target:
    point: Point
    window: actuation.Window | None


@dataclass(frozen=True)
class Result:
    message: str
    kind: str = "info"
    action: str = ""
    response: str = ""


class Session:
    """Live consent is process-local. The router still owns intent and timeouts."""

    def __init__(self, prefs, warp, own_windows):
        self.router, self.outputs = prefs.config.select(prefs.profile)
        self.labels = {v: k for k, v in self.outputs.items()}
        self.warp = warp
        self.own_windows = own_windows
        self.history = deque(maxlen=96)
        self.enabled = False
        self.rehearsing = False
        self.serial = next(_requests)
        self.target = None
        self.response = ""
        self.application = ""
        self.options = self.router.settings.desktop
        self.controls = self.router.settings.controls
        self.hands = self.router.settings.hands
        self.bindings = self.hands.actions()
        self.hand = HandFilter(self.controls, hold_ms=self.hands.hold_ms, sample_ms=100)
        self.router.require_window = True
        # Hotkey and whistle activation stay explicit at every live level.
        sources = set(self.controls.confirm_sources)
        sources.add("gesture")
        # Speech armed by whistle retains its confirmation rule. Direct
        # whistle operations have their own opt-out below.
        sources.add("whistle")
        if self.options.confirm_speech:
            sources.add("hotkey")
        self.router.settings = replace(
            self.router.settings,
            controls=replace(
                self.controls, confirm_sources=tuple(sources), open_listening=False
            ),
        )

    def cancel(self):
        self.router.cancel()
        self.hand.reset()
        self.target = None
        self.response = ""
        self.application = ""
        self.serial = next(_requests)

    def clear(self):
        self.cancel()
        self.history.clear()
        self.enabled = False
        self.rehearsing = False

    def observe(self, ms, point):
        self.history.append((ms, point))

    def point(self, now, at=None):
        """Take the most recent sample at or before onset, including losses."""
        for stamp, point in reversed(self.history):
            if at is not None and stamp > at:
                continue
            if (
                point
                and point.ready
                and 0 <= now - point.ms <= self.router.settings.gaze.stale_ms
            ):
                return point
            break
        return None

    @property
    def armed(self):
        return (
            self.router.armed_until >= 0 and self.router.now <= self.router.armed_until
        )

    @property
    def pending(self):
        return self.router.pending_action

    def confirmation(self, lens=None):
        """Keep sensitive text confined to the active confirmation prompt."""
        if not self.pending:
            return "", None
        action = self.pending[1]
        point, window = self.target.point, self.target.window
        text = actuation.describe(action, point, self.outputs)
        if action["action"] == "type":
            text = f"Type “{action['text']}” in the highlighted editor?"
        if self.rehearsing:
            text = "Practice · " + text
        if (
            actuation.bound_action(action)
            or self.application
            and action["action"] != "point"
        ) and window:
            rect = window.logical_rect
            return text, lens.outline(rect) if lens else rect
        if action["action"] == "point":
            # The fixed-size point should frame the moving ring even at 16×.
            x, y = point.x, point.y
            if lens:
                x, y, _, _ = lens.outline((x, y, 0, 0))
            return text, (round(x) - 24, round(y) - 24, 48, 48)
        return text, None

    def on_target(self, now):
        """Give live guidance without polling i3. Confirm still verifies identity."""
        if not self.pending or not self.target:
            return False
        point = self.point(now)
        original = self.target.point
        if not point or point.screen != original.screen:
            return False
        action = self.pending[1]
        if action["action"] == "point":
            return (
                abs(point.x - original.x) <= point.rx + original.rx
                and abs(point.y - original.y) <= point.ry + original.ry
            )
        if actuation.bound_action(action) or self.application:
            if not self.target.window:
                return False
            x, y, w, h = self.target.window.logical_rect
            return x <= point.x < x + w and y <= point.y < y + h
        return True

    @property
    def gesture_allowed(self):
        return (
            "confirm" in self.bindings.values()
            and self.router.level >= 3
            and self.controls.gestures
            and self.can_confirm("gesture")
        )

    def can_confirm(self, source):
        return bool(self.pending) and self.options.can_confirm(
            self.pending[1]["action"], source
        )

    def hand_command(self, now, stamp, label, side=""):
        if not self.controls.gestures or self.router.level < 3:
            return
        if not 0 <= now - stamp <= self.router.settings.gaze.stale_ms:
            return
        if (
            self.pending
            and stamp <= self.pending[0] - self.router.settings.timing.confirm_ms
        ):
            return
        edge = self.hand.observe(stamp, label, side)
        command = self.bindings.get(edge)
        if command == "confirm" and not self.gesture_allowed:
            return
        return command

    def tick(self, now):
        pending, armed, speech = self.pending, self.armed, self.router.speech
        self.router.advance(now)
        if pending and not self.pending:
            self.cancel()
            return Result("Confirmation expired", "cancel")
        if (armed and not self.armed) or (speech and not self.router.speech):
            self.cancel()
            return Result("Listening timed out", "cancel")
        return None

    def take(self, now, at=None, *, windows=True):
        point = self.point(now, at)
        if not point:
            raise ValueError("Hold your gaze inside a calibrated display.")
        if point.screen.name not in self.labels:
            raise ValueError("Apply the current display layout in Settings.")
        output = self.labels[point.screen.name]
        self.router.track(now, output)
        window = actuation.current_window(point) if windows else None
        if window and window.xid in self.own_windows():
            window = None
        self.target = Target(point, window)
        self.router.windows = {output: window.container if window else None}
        return output

    def manual(self, now, action):
        self.cancel()
        if action not in ("focus", "point", "display"):
            raise ValueError("Unknown action")
        name = "focus" if action == "display" else action
        if name in self.controls.disabled_actions:
            raise ValueError("This action is disabled in the current profile.")
        output = self.take(now, windows=action == "focus")
        intent = {"action": name, "output": output}
        if action == "display":
            intent["destination"] = output
        return self.resolve(self.router.propose(intent))

    def whistle_meaning(self, pattern):
        if (
            self.options.whistle
            and "whistle" in self.controls.triggers
            and self.router.level >= 2
            and self.router.ui.target == "os"
        ):
            return self.router.settings.whistle.meaning(pattern, self.controls)
        return "ignore"

    def melody(self, now, stamp, pattern, *, lens=False):
        """Propose one closed command at the end of the tune's final pause."""
        return self.operation(
            now, stamp, self.whistle_meaning(pattern), "whistle", lens=lens
        )

    def operation(self, now, stamp, command, source, *, lens=False):
        if (
            command not in COMMANDS
            or command in ("arm", "confirm", "lens", "toggle", *INTERRUPTS)
            or self.armed
            or self.router.speech
            or self.pending
            or not 0 <= now - stamp <= self.router.settings.gaze.stale_ms
        ):
            return None
        if lens and command not in ("point", "focus"):
            return Result("In the lens, use Point or Focus.", "cancel")
        name, _, argument = command.partition("_")
        if name == "display":
            name = "focus"
        if name in self.controls.disabled_actions:
            return Result("This command is disabled in the current profile.", "cancel")
        self.cancel()
        output = self.take(
            now, stamp, windows=command in ("focus", "scroll_up", "scroll_down")
        )
        intent = {"action": name, "output": output}
        if argument:
            intent["argument"] = argument
        if command == "display":
            intent["destination"] = output
        if (
            source == "whistle"
            and not self.options.confirm_whistle
            and "whistle" not in self.controls.confirm_sources
        ):
            source = None
        return self.resolve(self.router.propose(intent, source))

    def arm(self, now, source):
        if source not in self.controls.triggers:
            raise ValueError(
                f"{source.capitalize()} activation is off in this profile."
            )
        if self.router.ui.target != "os":
            raise ValueError("Use an OS profile for desktop commands.")
        self.cancel()
        self.router.feed(Event(now, source))
        if not self.armed:
            raise ValueError("Raise the attention level to Watching or higher.")
        return self.serial, self.router.armed_until

    def onset(self, now, stamp, serial):
        if self.serial != serial or not self.armed:
            return
        self.take(now, stamp)
        self.router.feed(Event(now, "onset", utterance=serial))
        if not self.router.speech:
            raise ValueError("Speech started too late. Arm again.")

    def final(self, now, serial, text, *, lens=False):
        if serial != self.serial or not self.router.speech:
            return None
        window = self.target.window
        vocab = self.router.vocabulary.for_app(window.application if window else "")
        if vocab is not self.router.vocabulary:
            self.application = window.application
        intent = vocab.resolve(text)
        if lens and intent and intent not in ({"action": "focus"}, {"action": "point"}):
            self.cancel()
            return Result("Say “point here” or “focus here” inside the lens.", "cancel")
        result = self.router.feed(
            Event(now, "final", text, serial), application=self.application
        )
        if not intent:
            return Result("No active phrase matched. Check Commands → Voice.", "cancel")
        self.response = vocab.responses.get(phrase_key(text), "")
        if intent["action"] == "reply":
            if not result:
                self.cancel()
                return Result("Listening timed out", "cancel")
            response = self.response
            self.cancel()
            return Result(response, "reply", "reply", response)
        if intent["action"] in self.controls.disabled_actions:
            return Result("This command is disabled in the current profile.", "cancel")
        if intent.get("destination") and intent["destination"] not in self.outputs:
            return Result("That display isn't in your layout.", "cancel")
        if not result:
            if actuation.bound_action(intent) and not self.target.window:
                return Result(
                    "Look inside one i3 window, away from its edges.", "cancel"
                )
            return Result("No action. Try the command again.", "cancel")
        return self.resolve(result)

    def confirm(self, now):
        if not self.pending or not self.target:
            return Result("Nothing to confirm")
        if now > self.pending[0]:
            self.cancel()
            return Result("Confirmation expired", "cancel")
        point = self.point(now)
        target = self.target
        action = self.pending[1]
        if not point or point.screen != target.point.screen:
            self.cancel()
            return Result("Cancelled. Look back at the original target.", "cancel")
        if action["action"] == "point" and not self.on_target(now):
            self.cancel()
            return Result("Cancelled. Your gaze moved away from the point.", "cancel")
        if actuation.bound_action(action) or self.application:
            current = actuation.current_window(point)
            if current != target.window or (
                self.application and current.application != self.application
            ):
                self.cancel()
                return Result("Cancelled. The target window changed.", "cancel")
        self.router.track(now, self.labels[point.screen.name])
        result = self.router.feed(Event(now, "confirm"))
        if not result:
            self.cancel()
            return Result("Confirmation expired", "cancel")
        return self.resolve(result, confirmed=True)

    def resolve(self, result, *, confirmed=False):
        pending = result["action"] == "confirm_required"
        action = result["proposal"] if pending else result
        name = action["action"]
        target = self.target
        description = actuation.describe(action, target.point, self.outputs)
        if actuation.bound_action(action) and not target.window:
            self.cancel()
            return Result("Look inside one i3 window, away from its edges.", "cancel")
        if name == "point" and not target.point.precise:
            self.cancel()
            return Result("Use the precision lens to refine this point.", "cancel")
        if (name == "close" and not self.options.allow_close) or (
            name == "type" and not self.options.allow_typing
        ):
            self.cancel()
            return Result(
                "This action is locked. Review permissions in Settings.", "cancel"
            )
        if not self.enabled or self.rehearsing:
            # Rehearsal uses the real target, deadline and gesture checks. It
            # never sends an action or opens a prompt containing dictated text.
            if self.rehearsing and not confirmed and name not in SENSITIVE:
                if not pending:
                    self.router.request_confirmation(action)
                return Result("Practice · " + description, "confirm", name)
            response = self.response
            self.cancel()
            if confirmed:
                description = "Confirmed · " + description
            return Result(description, "preview", name, response)
        if pending:
            if name == "type":
                x11.type_text(target.window.xid, action["text"], check_only=True)
            if name == "hotkey":
                x11.hotkey(target.window.xid, action["label"], check_only=True)
            return Result(description, "confirm", name)
        if self.application and not confirmed:
            current = actuation.current_window(target.point)
            if current != target.window or current.application != self.application:
                self.cancel()
                return Result("Cancelled. The target window changed.", "cancel")
        response = self.response
        if name in EFFECTS:
            vocab = self.router.vocabulary.for_app(self.application)
            effect = vocab.effects.get(action["phrase"])
            if not confirmed or not effect or effect.kind != name:
                self.cancel()
                return Result("Confirm the saved action first.", "cancel")
            action = dict(action, effect=effect)
        self.cancel()
        actuation.execute(action, target.point, target.window, self.outputs, self.warp)
        return Result(description, "done", name, response)
