"""A local, cancellable scene inspector. It cannot open inputs or send commands."""

import math

from PySide6.QtCore import Property, QObject, Qt, QTimer, Signal, Slot

from . import splats, workers
from .session import Result


class SceneControls(QObject):
    changed = Signal()

    def __init__(self, desk):
        super().__init__(desk)
        self.desk = desk
        self.worker = None
        self.serial = 0
        self.clock = QTimer(self, interval=10)
        self.clock.timeout.connect(self.poll)
        self.live = QTimer(self, interval=500)
        self.live.setTimerType(Qt.TimerType.PreciseTimer)
        self.live.timeout.connect(self.refresh)
        self.reset()

    def reset(self):
        self.source = self.phase = self.problem = ""
        self.view = self.sent = self.focus = None
        self.first = None
        self.following = False
        self.origin = None
        self.offset = (0, 0)
        self.quads = {}
        self.anchors = []
        self.count = 0
        self.desk.images.scene = None

    @Property("QVariantMap", notify=changed)
    def state(self):
        images = self.desk.images
        return {
            "source": self.source,
            "phase": self.phase,
            "problem": self.problem,
            "frame": images.scene_version if images.scene else 0,
            "quads": self.quads,
            "anchors": self.anchors,
            "count": self.count,
            "focus": self.focus if self.focus is not None else -1,
            "live": self.live.isActive(),
            "following": self.following,
        }

    def release(self):
        self.clock.stop()
        self.live.stop()
        if self.phase == "camera":
            try:
                self.desk.devices.send("camera", ("scene",))
            except OSError:
                pass
        if self.worker:
            self.worker.close(immediate=True)
            self.worker = None
        self.reset()

    @Slot()
    def close(self):
        if self.source:
            self.release()
            self.desk.reset_gaze()
            self.desk.session.hand.reset()
            self.desk.refresh_live()
            self.changed.emit()
            self.desk.stateChanged.emit()

    def fail(self, reason):
        source = self.source
        self.release()
        self.source = source
        self.problem = str(reason)
        self.changed.emit()

    @Slot(str)
    def open(self, source):
        d = self.desk
        if source not in ("desk", "camera", "gaze", "hands"):
            return
        calibrating = d.guide or d.practice or d.proposal or d.hands.recording
        targeting = (
            d.aim or d.lens or d.capturing or d.session.armed or d.session.pending
        )
        if (
            d.settings_error
            or d.compact
            or calibrating
            or targeting
            or d.session.rehearsing
            or d.session.enabled
            or d.session.router.speech
            or d.devices.mic
            or "mic" in d.devices.active
            or d.hands.testing != (source == "hands")
        ):
            d.show(Result("Return to Preview and finish other inputs first.", "error"))
            return
        if source != "desk" and (
            not d.devices.camera
            or d.devices.models["depth"] != "ready"
            or (source == "gaze" and not d.mirror)
        ):
            d.show(
                Result(
                    "Check the camera and depth model in Settings → Devices.", "error"
                )
            )
            return
        self.release()
        self.source = source
        self.view = (
            ("splats", 800, 450, -18, 21, 1)
            if source == "desk"
            else ("depth", 800, 450, -9, 4, 1)
        )
        if source == "hands":
            # The detector can move on while the model is loading.
            self.first = d.hands.scene_sample()
        self.phase = "loading"
        d.clear_message()
        d.reset_gaze()
        d.session.hand.reset()
        d.refresh_live()
        self.changed.emit()
        d.stateChanged.emit()
        try:
            self.worker = workers.Worker(
                splats.preview, d.devices.root, d.screens if source == "desk" else []
            )
            self.clock.start()
        except (OSError, RuntimeError) as exc:
            self.fail(exc)

    @Slot()
    def pause(self):
        if self.live.isActive():
            self.setLive(False)
        if self.following:
            self.setFollowing(False)

    @Slot(bool)
    def setFollowing(self, enabled):
        if self.source != "desk" or not self.sent or not self.desk.devices.camera:
            return
        self.following = enabled
        self.origin = None
        self.offset = (0, 0)
        self.redraw()
        self.changed.emit()

    def follow(self, stamp, features):
        """Subtle head parallax from eye midpoint, independent of gaze calibration."""
        if not features:
            # Ignore blinks. Recenter on the next face after a longer absence.
            if self.origin and stamp - self.last_face > 650:
                self.origin = None
                self.offset = (0, 0)
                self.redraw()
            return
        u, v = features[4:6]
        if not (0 <= u <= 1 and 0 <= v <= 1):
            return
        if not self.origin:
            self.origin = (u, v)
            self.last_face = stamp
            return
        alpha = 1 - math.exp(-max(0, stamp - self.last_face) / 95)
        self.last_face = stamp
        # The input is unmirrored. A move right shifts closer surfaces left.
        dx, dy = self.origin[0] - u, self.origin[1] - v
        yaw, pitch = self.offset
        self.offset = (
            yaw + alpha * (min(12, max(-12, 100 * dx)) - yaw),
            pitch + alpha * (min(8, max(-8, 80 * dy)) - pitch),
        )
        self.redraw()

    @Slot(bool)
    def setLive(self, enabled):
        """At most two requests per second, and never queue behind inference."""
        if enabled:
            if (
                self.source not in ("camera", "gaze", "hands")
                or not self.sent
                or self.sent[0] != "depth"
                or self.desk.hands.captured
                or not self.desk.devices.camera
            ):
                return
            self.live.start()
            self.refresh()
        else:
            self.live.stop()
        self.changed.emit()

    @Slot()
    def refresh(self):
        if not self.source or self.phase:
            return
        if self.problem:
            self.open(self.source)
            return
        if self.source == "desk":
            return
        if self.source == "hands":
            sample = self.first or self.desk.hands.scene_sample()
            self.first = None
            if not sample:
                self.fail("Waiting for the hand mirror. Try another frame.")
                return
            self.draw(sample=sample)
            return
        # Only one unmarked frame may cross from the camera per request.
        self.serial += 1
        self.phase = "camera"
        self.requested = workers.now_ms()
        try:
            self.desk.devices.send(
                "camera", ("scene", self.serial, self.source == "camera")
            )
            self.clock.start()
            self.changed.emit()
        except OSError as exc:
            self.fail(exc)

    def accept(self, serial, stamp, sample):
        if self.phase != "camera" or serial != self.serial:
            return
        if stamp < self.requested or not 0 <= workers.now_ms() - stamp <= 500:
            self.fail("Camera frame expired. Try again.")
            return
        self.draw(sample=sample)

    @Slot(str, float, float, float, float, float)
    def configure(self, mode, width, height, yaw, pitch, zoom):
        if not self.source or mode not in ("color", "depth", "splats"):
            return
        if not all(map(math.isfinite, (width, height, yaw, pitch, zoom))):
            return
        if min(width, height) < 1:
            return
        if self.source == "desk" and mode == "color":
            return
        if mode != "depth" and self.live.isActive():
            self.setLive(False)
        scale = min(1.5, 1120 / width, 760 / height)
        self.view = (
            mode,
            max(1, round(width * scale)),
            max(1, round(height * scale)),
            yaw,
            pitch,
            min(2.5, max(0.75, zoom)),
        )
        self.redraw()

    def target(self):
        mode, w, h, yaw, pitch, zoom = self.view
        if self.source == "desk":
            # Quantize the offset to suppress sub-pixel landmark jitter.
            yaw = min(55, max(-55, yaw + round(self.offset[0] * 2) / 2))
            pitch = min(50, max(3, pitch + round(self.offset[1] * 2) / 2))
        elif mode != "splats":
            # QML already scales a flat frame to fit the panel.
            return (mode, 1, 1, 0, 0, 1)
        else:
            yaw = min(19, max(-19, yaw))
            pitch = min(14, max(-14, pitch))
        return mode, w, h, yaw, pitch, zoom

    def redraw(self):
        # Coalesce resize, drag and head movements while a render is in flight.
        if self.worker and not self.phase and self.target() != self.sent:
            self.draw()

    def select(self, selection):
        if (
            not self.phase
            and self.source != "desk"
            and self.sent
            and not self.live.isActive()
        ):
            self.draw(selection=selection)

    @Slot(float, float)
    def pick(self, u, v):
        if 0 <= u < 1 and 0 <= v < 1:
            self.select((u, v))

    @Slot(float)
    def focusAt(self, depth):
        if depth == -1 or 0 <= depth <= 1:
            self.select(depth)

    def draw(self, sample=None, selection=None):
        self.sent = self.target()
        self.phase = "estimating" if sample else "drawing"
        try:
            self.worker.last = workers.now_ms()
            self.worker.send((self.sent, sample, selection))
            self.clock.start()
            self.changed.emit()
        except (OSError, RuntimeError) as exc:
            self.fail(exc)

    def poll(self):
        if not self.worker:
            return
        try:
            if self.phase == "camera":
                if workers.now_ms() - self.requested > 2500:
                    self.fail(
                        "No camera frame arrived. Check the camera and try again."
                    )
                return
            for message in self.worker.events():
                self.phase = ""
                self.clock.stop()
                if message[0] == "ready":
                    if self.source == "desk":
                        self.draw()
                    else:
                        self.refresh()
                else:
                    _, picture, self.quads, self.anchors, self.count, self.focus = (
                        message
                    )
                    self.desk.images.render_scene(*picture)
                    if self.target() != self.sent:
                        self.draw()
                    else:
                        self.changed.emit()
                return
        except (OSError, RuntimeError, ValueError) as exc:
            self.fail(exc)
