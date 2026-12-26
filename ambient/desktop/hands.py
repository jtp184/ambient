"""Translate hand landmarks into a live command or an isolated pose rehearsal."""

import json
from collections import deque
from statistics import median

from PySide6.QtCore import Property, QObject, Signal, Slot

from ..gestures import HAND_ACTIONS, MATCH, POSES, difference, identify
from ..melody import COMMANDS
from .session import Result


class HandControls(QObject):
    changed = Signal()

    def __init__(self, desk):
        super().__init__(desk)
        self.desk = desk
        self.frames = deque(maxlen=7)
        self.testing = False
        self.reset()

    def reset(self):
        self.frames.clear()
        self.recording = False
        self.captured = []
        self.last = -1
        self.wire = []
        self.label = ""
        self.changed.emit()

    def settings(self):
        d = self.desk
        session = d.session
        explicit = (
            d.prefs.config.base
            if d.prefs.profile == "base"
            else d.prefs.config.profiles[d.prefs.profile]
        )
        return {
            "testing": self.testing,
            "hold": session.hands.hold_ms,
            "actions": [
                {"id": k, "name": COMMANDS.get(k, "Off")} for k in HAND_ACTIONS
            ],
            "poses": [
                {
                    "id": k,
                    "name": POSES.get(k, k),
                    "action": v,
                    "removable": k in explicit.get("hands", {}).get("poses", {}),
                }
                for k, v in session.bindings.items()
            ],
        }

    @Property("QVariantMap", notify=changed)
    def preview(self):
        return {
            "wire": self.wire,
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

    @Slot()
    def record(self):
        if self.testing and self.desk.devices.hands:
            self.reset()
            self.recording = True
            self.changed.emit()

    @Slot(str, str, result=bool)
    def save(self, name, command):
        name = name.strip()
        if not self.testing or not self.captured:
            return False
        if name.lower() in {k.lower() for k in self.desk.session.bindings}:
            self.desk.show(Result("That gesture name is already in use.", "error"))
            return False
        key = json.dumps(name, ensure_ascii=False)
        if self.desk.save_commands(
            {f"hands.poses.{key}": self.captured, f"hands.bindings.{key}": command}
        ):
            self.reset()
            return True
        return False

    @Slot(str, str)
    def bind(self, name, command):
        if name in self.desk.session.bindings:
            key = json.dumps(name, ensure_ascii=False)
            if command:
                self.desk.save_commands({f"hands.bindings.{key}": command})
            else:
                self.desk.save_commands(
                    {}, [f"hands.bindings.{key}", f"hands.poses.{key}"]
                )

    def expire(self, now):
        if self.wire and not self.captured and now - self.last > 350:
            self.wire = []
            self.label = ""
            self.frames.clear()
            self.changed.emit()

    def observe(self, now, stamp, label, wire=None, shape=None):
        d = self.desk
        session = d.session
        if (
            not d.devices.hands
            or not 0 <= now - stamp <= session.router.settings.gaze.stale_ms
        ):
            return
        matched = identify(label, shape, session.hands.poses)
        if self.testing:
            if self.captured or stamp <= self.last:
                return
            self.label = matched
            self.wire = wire or []
            if self.recording:
                if (
                    stamp - self.last > session.controls.hand_gap_ms
                    or not shape
                    or self.frames
                    and difference(shape, self.frames[0]) > MATCH
                ):
                    self.frames.clear()
                if shape and label not in ("Open_Palm", "None"):
                    self.frames.append(shape)
                else:
                    self.frames.clear()
                if len(self.frames) == self.frames.maxlen:
                    self.captured = [median(column) for column in zip(*self.frames)]
                    self.recording = False
            self.last = stamp
            self.changed.emit()
            return

        if d.guide or d.practice or d.capturing or d.proposal or not d.devices.camera:
            return
        command = session.hand_command(now, stamp, matched)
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
