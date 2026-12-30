"""Drive the camera scene without opening inputs or supplying action targets."""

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
        self.live = QTimer(self, interval=40)
        self.live.setTimerType(Qt.TimerType.PreciseTimer)
        self.live.timeout.connect(self.advance)
        self.reset()

    def reset(self):
        self.source = self.task = self.problem = ""
        self.view = self.sent = self.presented = None
        self.focus = self.selection = self.first = None
        self.drawing = self.discard = self.autoplay = False
        self.current = self.wanted = None
        self.anchors = []
        self.count = 0
        self.desk.images.scene = None

    @property
    def phase(self):
        return self.task or ("drawing" if self.drawing else "")

    @Property("QVariantMap", notify=changed)
    def state(self):
        images = self.desk.images
        return {
            "source": self.source,
            "phase": self.phase,
            "problem": self.problem,
            "frame": images.scene_version if images.scene else 0,
            "anchors": self.anchors,
            "count": self.count,
            "focus": self.focus if self.focus is not None else -1,
            "live": self.live.isActive(),
        }

    def cancel_frame(self):
        if self.task == "camera":
            self.task = ""
            try:
                self.desk.devices.send("camera", ("scene",))
            except OSError:
                pass

    def release(self):
        self.clock.stop()
        self.live.stop()
        self.cancel_frame()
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
        source, view, autoplay = self.source, self.view, self.autoplay
        self.release()
        self.source, self.view, self.autoplay = source, view, autoplay
        self.problem = str(reason)
        self.changed.emit()

    @Slot(str)
    def open(self, source):
        d = self.desk
        if source not in ("camera", "gaze", "hands"):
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
        if source != "camera" and (
            not d.devices.camera
            or d.devices.models["depth"] != "ready"
            or (source == "gaze" and not d.mirror)
        ):
            d.show(Result("Open the mirror and check the depth model first.", "error"))
            return
        self.release()
        self.source = source
        self.autoplay = not d.hands.captured
        self.view = ("splats", 800, 450, -3, 1.5, 1)
        d.clear_message()
        d.reset_gaze()
        d.session.hand.reset()
        d.refresh_live()
        self.start_if_ready()
        self.changed.emit()
        d.stateChanged.emit()

    def start_if_ready(self):
        """Workspace can show setup while the camera or model is unavailable."""
        d = self.desk
        if (
            not self.source
            or self.worker
            or not d.devices.camera
            or d.devices.models["depth"] != "ready"
        ):
            return
        self.problem = ""
        if self.source == "hands":
            # Preserve the exact displayed pose while the model loads.
            self.first = d.hands.scene_sample()
        self.task = "loading"
        try:
            self.worker = workers.Worker(splats.preview, d.devices.root)
            if self.autoplay:
                self.live.start()
            self.clock.start()
            self.changed.emit()
        except (OSError, RuntimeError) as exc:
            self.fail(exc)

    @Slot()
    def pause(self):
        self.autoplay = False
        self.live.stop()
        # Freeze the *displayed* frame even when its replacement is
        # already being estimated or drawn in the worker.
        if self.current is not None:
            self.cancel_frame()
            self.wanted = self.current
            self.discard = self.task == "estimating"
            self.redraw()
            if not self.phase:
                self.clock.stop()
        self.changed.emit()

    @Slot(bool)
    def setLive(self, enabled):
        if not enabled:
            self.pause()
        elif self.worker and not self.desk.hands.captured and not self.live.isActive():
            self.autoplay = True
            self.live.start()
            self.refresh()
            self.changed.emit()

    @Slot()
    def advance(self):
        # Leave time for orbit renders on slower CPUs. A camera request
        # always starts on an idle pipe, including during a continuous drag.
        if self.current is not None and workers.now_ms() - self.requested >= 330:
            self.refresh()

    @Slot()
    def refresh(self):
        """Never queue another exposure behind an estimate or a render."""
        if not self.source or self.phase:
            return
        if self.problem:
            self.start_if_ready()
            return
        if not self.worker or (self.desk.hands.captured and self.current is not None):
            return
        self.serial += 1
        self.requested = workers.now_ms()
        self.discard = False
        if self.source == "hands":
            sample = self.first or self.desk.hands.scene_sample()
            self.first = None
            if not sample:
                self.fail("Waiting for the hand mirror. Try another frame.")
                return
            self.estimate(sample)
            return
        self.task = "camera"
        try:
            self.desk.devices.send("camera", ("scene", self.serial))
            self.clock.start()
            self.changed.emit()
        except OSError as exc:
            self.fail(exc)

    def accept(self, serial, stamp, sample):
        if self.task != "camera" or serial != self.serial:
            return
        if stamp < self.requested or not 0 <= workers.now_ms() - stamp <= 500:
            self.fail("Camera frame expired. Try again.")
            return
        self.estimate(sample)

    def estimate(self, sample):
        self.task = "estimating"
        self.send(
            ("estimate", self.serial, self.current, sample, self.view[0] == "splats")
        )
        # The large RGB transfer has finished. Resume any deferred orbit
        # immediately, while the next depth estimate runs in the background.
        self.redraw()

    @Slot(str, float, float, float, float, float)
    def configure(self, mode, width, height, yaw, pitch, zoom):
        if not self.source or mode not in ("color", "depth", "splats"):
            return
        if not all(map(math.isfinite, (width, height, yaw, pitch, zoom))):
            return
        if min(width, height) < 1:
            return
        scale = min(1.5, 1120 / width, 760 / height)
        self.view = (
            mode,
            max(1, round(width * scale)),
            max(1, round(height * scale)),
            min(19, max(-19, yaw)),
            min(14, max(-14, pitch)),
            min(2.5, max(0.75, zoom)),
        )
        self.redraw()

    @Slot(float, float)
    def pick(self, u, v):
        if 0 <= u < 1 and 0 <= v < 1 and self.current is not None:
            self.pause()
            # Resolve against the exact pose clicked, even during a redraw.
            self.selection = (self.presented, u, v)
            self.redraw()

    @Slot(float)
    def focusAt(self, depth):
        if (depth == -1 or 0 <= depth <= 1) and self.current is not None:
            self.pause()
            self.selection = depth
            self.redraw()

    def redraw(self):
        # Reserve the idle pipe from refresh() until accept() transfers the
        # exposure. Otherwise a drag can start a multi-MB RGBA reply while
        # the UI sends RGB in the other direction. Both senders would block
        # before either could read. Keep only the newest pose in self.view.
        if self.task == "camera":
            return
        if not self.worker or self.wanted is None or self.drawing:
            return
        mode = self.view[0]
        target = self.view if mode == "splats" else (mode, 1, 1, 0, 0, 1)
        if (
            target == self.presented
            and self.current == self.wanted
            and self.selection is None
        ):
            return
        self.sent = target
        self.drawing = True
        selection, self.selection = self.selection, None
        self.send(("render", self.wanted, target, selection))

    def send(self, job):
        try:
            self.worker.last = workers.now_ms()
            self.worker.send(job)
            self.clock.start()
            self.changed.emit()
        except (OSError, RuntimeError) as exc:
            self.fail(exc)

    def poll(self):
        if not self.worker:
            return
        try:
            if self.task == "camera":
                if workers.now_ms() - self.requested > 2500:
                    self.fail(
                        "No camera frame arrived. Check the camera and try again."
                    )
                    return
                # The renderer may have been paused for longer than its
                # response timeout. Only poll it when it has work to do.
                return
            for message in self.worker.events():
                kind = message[0]
                if kind == "ready":
                    self.task = ""
                    self.refresh()
                elif kind == "estimated":
                    self.task = ""
                    if not self.discard:
                        self.wanted = message[1]
                    self.redraw()
                elif kind == "rendered":
                    _, serial, picture, anchors, count, focus = message
                    self.drawing = False
                    if serial == self.wanted:
                        self.current = serial
                        self.presented = self.sent
                        self.anchors, self.count, self.focus = anchors, count, focus
                        self.desk.images.render_scene(*picture)
                        if self.live.isActive() and self.view != self.presented:
                            self.advance()
                    self.redraw()
                if not self.phase:
                    self.clock.stop()
                self.changed.emit()
                return
        except (OSError, RuntimeError, ValueError) as exc:
            self.fail(exc)
