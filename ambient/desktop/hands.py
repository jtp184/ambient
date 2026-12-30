"""Translate hand landmarks into a live command or an isolated pose rehearsal."""

import json
from math import dist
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
    smooth_rig,
)
from ..melody import COMMANDS
from .session import Result
from .workers import hand_marks

CAPTURE_MS = 600
MIN_SAMPLES = 7


class HandControls(QObject):
    changed = Signal()

    def __init__(self, desk):
        super().__init__(desk)
        self.desk = desk
        self.frames = []
        self.preview_serial = 0
        self.on_page = False
        self.testing = False
        self.last_saved = ""
        self.reset()

    def reset(self):
        self.desk.images.hands = None
        self.frames.clear()
        self.recording = False
        self.captured = []
        self.last = -1
        self.hands = []
        self.palms = {}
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
        images = self.desk.images
        camera = self.desk.devices.camera
        side, _, shape = observation(self.hands)
        matched = self.label in self.desk.session.bindings
        panels = {}
        for hand in sorted(self.hands, key=lambda h: (not h.side, h.wire[:1])):
            # Place ambiguous detections for display only. Never infer an action
            # from a hand's position in the camera image.
            panel = hand.side or ("right" if "left" in panels else "left")
            panels[panel] = {
                "wire": hand.wire,
                "side": hand.side,
                "label": POSES.get(self.label, self.label) if matched else "",
            }
        return {
            "frame": images.hand_version if images.hands else 0,
            "aspect": camera[1] / camera[2] if camera else 1.0,
            "panels": panels,
            "count": len(self.hands),
            "valid": all(h.wire for h in self.hands),
            "uncertain": any(not h.side for h in self.hands),
            "capturable": [
                scope
                for scope in ("auto", *SIDES)
                if not self.capture_hint(scope, side, shape)
            ],
            "hint": self.hint,
            "group": SIDES.get(self.scope, ""),
            "label": POSES.get(self.label, self.label),
            "action": COMMANDS.get(self.desk.session.bindings.get(self.label), ""),
            "recording": self.recording,
            "captured": bool(self.captured),
            "progress": self.capture_progress,
        }

    @Slot(bool)
    def cameraPage(self, visible):
        """Allow only the visible Hands page to request uncropped thumbnails."""
        if self.on_page == visible:
            return
        self.on_page = visible
        d = self.desk
        if visible and d.devices.camera and not (self.testing or d.guide or d.proposal):
            d.set_mirror(True)
        elif not visible and d.mirror:
            d.set_mirror(False)

    @property
    def capture_progress(self):
        if not self.frames:
            return 0.0
        elapsed = self.frames[-1][0] - self.frames[0][0]
        return min(
            1.0,
            len(self.frames) / MIN_SAMPLES,
            (1 + (MIN_SAMPLES - 1) * elapsed / CAPTURE_MS) / MIN_SAMPLES,
        )

    def sync_preview(self):
        self.preview_serial += 1
        self.desk.devices.send(
            "camera", ("hand-preview", self.preview_serial if self.testing else 0)
        )

    def scene_sample(self):
        """Inspect the currently displayed pair, including a frozen pose."""
        import numpy as np

        image = self.desk.images.hands
        if not self.testing or not image:
            return None
        w, h = image.width(), image.height()
        # QImage rows may have padding after the last RGB triplet.
        rows = np.frombuffer(image.constBits(), np.uint8).reshape(
            h, image.bytesPerLine()
        )
        aspect = self.desk.devices.camera[1] / self.desk.devices.camera[2]
        return (w, h, rows[:, : w * 3].tobytes()), hand_marks(self.hands, aspect)

    @Slot(bool)
    def practice(self, active):
        d = self.desk
        if self.testing == active or d.settings_error:
            return
        d.scene.close()
        if active:
            if d.guide or d.proposal or d.practice or d.devices.testing or d.compact:
                d.show(Result("Finish your other calibration first.", "error"))
                return
            d.cancel()
            d.session.clear()
            d.devices.stop("mic")
            if d.mirror:
                d.set_mirror(False)
            # The hand model may have been installed while gaze was running.
            d.devices.update_hands(d.prefs.router)
        self.testing = active
        self.reset()
        if d.devices.camera:
            if not active and self.on_page:
                d.set_mirror(True)
            else:
                self.sync_preview()
        d.frame_times.clear()
        d.session.hand.reset()
        d.reset_gaze()
        d.refresh_live()
        d.stateChanged.emit()

    @Slot(str)
    def record(self, scope):
        if not self.testing or not self.desk.devices.hands:
            return
        self.frames.clear()
        self.captured = []
        self.hint = ""
        self.recording = scope in ("auto", *SIDES)
        self.scope = scope if self.recording else "auto"
        self.changed.emit()

    @staticmethod
    def capture_hint(scope, side, shape):
        if scope == "both" and side != "both":
            return "Bring both hands into view together."
        if scope in ("left", "right") and side != scope:
            return f"Show only your {scope} hand."
        if scope == "either" and side == "both":
            return "Show just one hand to use the pose on either side."
        if not shape:
            return (
                "Keep both hands apart and fully visible."
                if side == "both"
                else "Keep your whole hand in view."
            )
        return ""

    def collect(self, stamp, side, shape):
        controls = self.desk.session.controls
        if (
            stamp - self.last > controls.hand_gap_ms
            or side != self.side
            or self.frames
            and difference(shape, self.frames[0][1]) > MATCH
        ):
            self.frames.clear()
        self.hint = self.capture_hint(self.scope, side, shape)
        if self.hint:
            self.frames.clear()
            return
        self.frames.append((stamp, shape))
        if self.capture_progress == 1:
            columns = zip(*(values for _, values in self.frames), strict=True)
            self.captured = [median(column) for column in columns]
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
        if (
            (self.hands or self.desk.images.hands)
            and not self.captured
            and now - self.last > 350
        ):
            self.desk.images.hands = None
            self.hands = []
            self.label = self.side = self.hint = ""
            self.frames.clear()
            self.changed.emit()

    def observe(self, now, stamp, hands, picture=None, serial=None):
        d = self.desk
        session = d.session
        if (
            not d.devices.hands
            or not 0 <= now - stamp <= session.router.settings.gaze.stale_ms
            # Only a frame and its matching landmarks may enter the mirror.
            # Never reuse a queued preview for a command or another preview.
            or self.testing != (picture is not None)
        ):
            return
        if self.testing and (
            serial != self.preview_serial or self.captured or stamp <= self.last
        ):
            return
        side, label, shape = observation(hands)
        matched = identify(label, shape, session.hands.poses, side, session.hands.sides)
        # Two people can show the same pose with the same hand. A jump
        # between their palms must interrupt a hold or a template recording.
        palms = {
            h.side: (h.wire[9], dist(h.wire[0], h.wire[9]))
            for h in hands
            if len(h.wire) == 21
        }
        switched = any(
            dist(point, self.palms[key][0]) > max(0.12, length, self.palms[key][1])
            for key, (point, length) in palms.items()
            if key in self.palms
        )
        self.palms = palms
        if self.testing:
            d.images.mirror(*picture, hands=True)
            elapsed = stamp - self.last
            if switched:
                self.frames.clear()
            elif elapsed <= session.controls.hand_gap_ms:
                hands = [smooth_rig(h, self.hands, elapsed) for h in hands]
            else:
                d.frame_times.clear()
            d.frame_times.append(stamp)
            self.label = matched
            self.hands = hands
            if self.recording:
                self.collect(stamp, side, shape)
            self.last = stamp
            self.side = side
            self.changed.emit()
            return

        if (
            d.scene.source
            or d.guide
            or d.practice
            or d.capturing
            or d.proposal
            or not d.devices.camera
        ):
            return
        command = session.hand_command(
            now, stamp, "Unknown" if switched else matched, side
        )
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
