"""Transient camera and microphone feedback for the visible Workspace mirror."""

from PySide6.QtCore import Property, QObject, Signal, Slot

from .hands import hand_panels


class WorkspacePreview(QObject):
    frameChanged = Signal()
    soundChanged = Signal()

    def __init__(self, desk):
        super().__init__(desk)
        self.desk = desk
        self.visible = False
        self.serial = self.video = self.audio = 0
        self.last_frame = self.last_sound = -1
        self._frame = {}
        self._sound = {}
        desk.stateChanged.connect(self.sync)
        desk.playback.changed.connect(self.sync)

    @Property("QVariantMap", notify=frameChanged)
    def frame(self):
        return self._frame

    @Property("QVariantMap", notify=soundChanged)
    def sound(self):
        return self._sound

    @Slot(bool)
    def show(self, visible):
        self.visible = visible
        self.sync()

    def sync(self):
        """Subscribe to existing workers only. Retire late replies on every exit."""
        d = self.desk
        watching = (
            self.visible
            and not d.compact
            and not d.hands.testing
            and not d.devices.testing
        )
        camera = watching and bool(d.devices.camera)
        mic = watching and bool(d.devices.mic) and not d.playback.blocked
        if camera != bool(self.video):
            self.serial += 1
            self.video = self.serial if camera else 0
            self.clear_frame()
            self.subscribe("camera", "workspace", self.video)
        if mic != bool(self.audio):
            self.serial += 1
            self.audio = self.serial if mic else 0
            self.clear_sound()
            self.subscribe("mic", "spectrum", self.audio)

    def subscribe(self, channel, view, serial):
        try:
            self.desk.devices.send(channel, (view, serial))
        except OSError:
            # A device can disconnect between UI updates. The device event
            # loop owns failure reporting and cleanup for that worker.
            pass

    def clear_frame(self):
        self.desk.images.workspace = None
        self._frame = {}
        self.frameChanged.emit()

    def clear_sound(self):
        self._sound = {}
        self.soundChanged.emit()

    def picture(self, now, serial, stamp, picture, eyes, wires):
        d = self.desk
        camera = d.devices.camera
        if (
            not self.video
            or serial != self.video
            or not camera
            or stamp <= self.last_frame
            or not 0 <= now - stamp <= 350
        ):
            return
        self.last_frame = stamp
        d.images.mirror(*picture, workspace=True)
        self._frame = {
            "version": d.images.workspace_version,
            "aspect": camera[1] / camera[2],
            "eyes": eyes,
            "panels": hand_panels(wires) if d.devices.hands else {},
        }
        self.frameChanged.emit()

    def spectrum(self, now, serial, stamp, bands, peak):
        if (
            not self.audio
            or serial != self.audio
            or not self.desk.devices.mic
            or stamp <= self.last_sound
            or not 0 <= now - stamp <= 250
        ):
            return
        self.last_sound = stamp
        self._sound = {"bands": bands, "peak": peak}
        self.soundChanged.emit()

    def expire(self, now):
        if self._frame and now - self.last_frame > 350:
            self.clear_frame()
        if self._sound and now - self.last_sound > 250:
            self.clear_sound()
