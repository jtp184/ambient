"""Translate hand landmarks into a live command or an isolated pose rehearsal."""

import json
from collections import deque
from statistics import median

from PySide6.QtCore import Property, QObject, Signal, Slot

from ..gestures import (
    HAND_ACTIONS,
    MATCH,
    POSES,
    SIDES,
    difference,
    identify,
    observation,
)
from ..melody import COMMANDS
from .session import Result


class HandControls(QObject):
    changed = Signal()

    def __init__(self, desk):
        super().__init__(desk)
        self.desk = desk
        self.frames = deque(maxlen=7)
        self.testing = False
        self.last_saved = ""
        self.reset()

    def reset(self):
        self.frames.clear()
        self.recording = False
        self.captured = []
        self.last = -1
        self.hands = []
        self.side = ""
        self.scope = "auto"
        self.hint = ""
        self.label = ""
        self.changed.emit()

    def explicit(self):
        return self.desk.prefs.explicit.get("hands", {})

    def settings(self):
        session = self.desk.session
        explicit = self.explicit()
        return {
            "testing": self.testing,
            "hold": session.hands.hold_ms,
            "latest": self.last_saved,
            "groups": list(SIDES.values()),
            "actions": [
                {"id": k, "name": COMMANDS.get(k, "Off")} for k in HAND_ACTIONS
            ],
            "poses": [
                {
                    "id": k,
                    "name": POSES.get(k, k),
                    "action": session.hands.binding(k),
                    "side": session.hands.side(k),
                    "group": SIDES[session.hands.side(k)],
                    "custom": k in session.hands.poses,
                    "enabled": v != "ignore",
                    "changed": any(
                        k in explicit.get(table, {})
                        for table in ("bindings", "sides", "poses", "enabled")
                    ),
                    "removable": k not in POSES and k in explicit.get("poses", {}),
                    "detail": COMMANDS.get(v, "Off")
                    + "  ·  "
                    + SIDES[session.hands.side(k)],
                }
                for k, v in session.bindings.items()
            ],
        }

    @Property("QVariantMap", notify=changed)
    def preview(self):
        panels = {}
        for hand in sorted(self.hands, key=lambda h: (not h.side, h.wire[:1])):
            # Place ambiguous detections for display only. Never infer an action
            # from a hand's position in the camera image.
            panel = hand.side or ("right" if "left" in panels else "left")
            panels[panel] = {
                "wire": hand.wire,
                "side": hand.side,
                "label": POSES.get(self.label, self.label)
                if len(self.hands) == 1 and self.label in self.desk.session.bindings
                else "Tracking",
            }
        return {
            "panels": panels,
            "count": len(self.hands),
            "hint": self.hint,
            "group": SIDES.get(self.scope, ""),
            "label": POSES.get(self.label, self.label),
            "action": COMMANDS.get(self.desk.session.bindings.get(self.label), ""),
            "recording": self.recording,
            "captured": bool(self.captured),
            "progress": len(self.frames) / self.frames.maxlen,
        }

    @Slot(bool)
    def practice(self, active):
        d = self.desk
        if self.testing == active or d.settings_error:
            return
        if active:
            if d.guide or d.proposal or d.practice or d.devices.testing or d.compact:
                d.show(Result("Finish your other calibration first.", "error"))
                return
            d.cancel()
            d.session.clear()
            d.devices.stop("mic")
            if d.mirror:
                d.set_mirror(False)
        self.testing = active
        self.reset()
        d.session.hand.reset()
        d.reset_gaze()
        d.refresh_live()
        d.stateChanged.emit()

    @Slot(str)
    def record(self, scope):
        if not self.testing or not self.desk.devices.hands:
            return
        self.reset()
        if scope in ("auto", *SIDES):
            self.recording = True
            self.scope = scope
            self.changed.emit()

    def collect(self, stamp, side, shape):
        controls = self.desk.session.controls
        if (
            stamp - self.last > controls.hand_gap_ms
            or side != self.side
            or self.frames
            and difference(shape, self.frames[0]) > MATCH
        ):
            self.frames.clear()
        self.hint = ""
        if self.scope == "both" and side != "both":
            self.hint = "Bring both hands into view together."
        elif self.scope in ("left", "right") and side != self.scope:
            self.hint = f"Show only your {self.scope} hand."
        elif self.scope == "either" and side == "both":
            self.hint = "Show just one hand to use the pose on either side."
        elif not shape:
            self.hint = (
                "Keep both hands apart and fully visible."
                if side == "both"
                else "Keep your whole hand in view."
            )
        if self.hint:
            self.frames.clear()
            return
        self.frames.append(shape)
        if len(self.frames) == self.frames.maxlen:
            self.captured = [
                median(column) for column in zip(*self.frames, strict=True)
            ]
            self.recording = False
            if self.scope == "auto":
                self.scope = "both" if side == "both" else "either"

    @Slot(str, str, result=bool)
    @Slot(str, str, bool, result=bool)
    def save(self, name, command, replace=False):
        name = name.strip()
        if not self.testing or not self.captured:
            return False
        for key in self.desk.session.bindings:
            if name.casefold() in (key.casefold(), POSES.get(key, key).casefold()):
                if not replace:
                    self.desk.show(
                        Result("That gesture name is already in use.", "error")
                    )
                    return False
                name = key
                break
        key = json.dumps(name, ensure_ascii=False)
        edits = {f"hands.poses.{key}": self.captured, f"hands.bindings.{key}": command}
        if self.scope in ("left", "right") or name in self.desk.session.hands.sides:
            edits[f"hands.sides.{key}"] = self.scope
        if not self.desk.session.hands.enabled.get(name, True):
            edits[f"hands.enabled.{key}"] = True
        if self.desk.save_commands(edits):
            self.last_saved = name
            self.reset()
            self.desk.stateChanged.emit()
            return True
        return False

    @Slot(str, str)
    def bind(self, name, command):
        if name not in self.desk.session.bindings:
            return
        key = json.dumps(name, ensure_ascii=False)
        if command:
            edits = {f"hands.bindings.{key}": command}
            if not self.desk.session.hands.enabled.get(name, True):
                edits[f"hands.enabled.{key}"] = True
            self.desk.save_commands(edits)
        else:
            explicit = self.explicit()
            keys = [
                f"hands.{section}.{key}"
                for section in ("bindings", "sides", "poses", "enabled")
                if name in explicit.get(section, {})
            ]
            if keys:
                self.desk.save_commands({}, keys)

    @Slot(str, bool)
    def enable(self, name, enabled):
        if name in self.desk.session.bindings:
            key = json.dumps(name, ensure_ascii=False)
            self.desk.save_commands({f"hands.enabled.{key}": enabled})

    @Slot(str, str)
    def setSide(self, name, side):
        if name in self.desk.session.bindings:
            key = json.dumps(name, ensure_ascii=False)
            self.desk.save_commands({f"hands.sides.{key}": side})

    def expire(self, now):
        if self.hands and not self.captured and now - self.last > 350:
            self.hands = []
            self.label = self.side = self.hint = ""
            self.frames.clear()
            self.changed.emit()

    def observe(self, now, stamp, hands):
        d = self.desk
        session = d.session
        if (
            not d.devices.hands
            or not 0 <= now - stamp <= session.router.settings.gaze.stale_ms
        ):
            return
        side, label, shape = observation(hands)
        matched = identify(label, shape, session.hands.poses, side, session.hands.sides)
        if self.testing:
            if self.captured or stamp <= self.last:
                return
            self.label = matched
            self.hands = hands
            if self.recording:
                self.collect(stamp, side, shape)
            self.last = stamp
            self.side = side
            self.changed.emit()
            return

        if d.guide or d.practice or d.capturing or d.proposal or not d.devices.camera:
            return
        command = session.hand_command(now, stamp, matched, side)
        busy = d.aim or session.armed or session.pending or session.router.speech
        if command == "cancel" and (busy or d.lens):
            d.action("cancel")
        elif command == "confirm":
            d.action("confirm")
        elif (
            command
            and command != "ignore"
            and not busy
            and d.can_request
            and stamp >= d.ignore_until
            and not d.playback.blocked
        ):
            if command == "lens":
                d.zoom(at=stamp)
            else:
                result = session.operation(
                    now, stamp, command, "gesture", lens=bool(d.lens)
                )
                if result:
                    if result.kind != "confirm":
                        d.close_lens()
                    d.show(result)
