"""Own a time-limited draft capture. Draft contents live only in the editor."""

from PySide6.QtCore import QObject, Signal, Slot
from PySide6.QtGui import QGuiApplication

from .dictation import seconds
from .session import Result
from .workers import now_ms


class NotesController(QObject):
    transcribed = Signal(str, bool)

    def __init__(self, desk):
        super().__init__(desk)
        self.desk = desk
        self.reset()

    def reset(self):
        self.deadline = 0
        self.finishing = False
        self.received = 0
        self.split = False

    def here(self):
        d = self.desk
        return (
            not d.compact
            and d.window
            and d.window.isActive()
            and d.window.property("page") == "Notes"
        )

    @Slot()
    def start(self):
        d = self.desk
        devices = d.devices
        if (
            not self.here()
            or self.deadline
            or d.settings_error
            or d.guide
            or d.practice
            or devices.testing
        ):
            return
        if devices.models["voice"] != "ready":
            d.show(Result("Get the English voice model in Devices first."))
            return
        if (
            d.playback.blocked
            or d.capturing
            or ("camera" in devices.active and not devices.camera)
        ):
            d.show(Result("Wait a moment and start dictation again."))
            return
        try:
            d.cancel()
            d.clear_message()
            d.reset_gaze()
            devices.stop("mic")
            settings = d.prefs.router.settings
            self.deadline = now_ms() + seconds(settings.notes) * 1000
            devices.start_mic(settings, "notes", self.deadline)
            if not devices.camera:
                d.timer.setInterval(32)
            d.stateChanged.emit()
            d.refresh_live()
        except (OSError, ValueError, RuntimeError) as exc:
            self.cancel()
            d.error(exc)

    @Slot()
    def finish(self):
        d = self.desk
        if not d.devices.dictating or self.finishing:
            return
        if not d.devices.mic:
            self.cancel()
            return
        try:
            d.devices.send("mic", "finish")
            self.finishing = True
            d.refresh_live()
        except OSError:
            self.cancel()
            d.show(Result("Dictation interrupted. Check the last phrase.", "error"))

    @Slot()
    def cancel(self):
        if not self.deadline:
            return
        d = self.desk
        self.reset()
        if d.devices.dictating:
            d.devices.stop("mic")
        if not d.devices.camera:
            d.timer.setInterval(100)
        d.reset_gaze()
        d.stateChanged.emit()
        d.refresh_live()

    def handle(self, kind, data):
        d = self.desk
        if not d.devices.dictating:
            return
        if not self.here():
            self.cancel()
            return
        if kind == "note":
            text, split = data
            self.received += 1
            self.split |= split
            self.transcribed.emit(text, d.prefs.router.settings.notes.break_lines)
        elif kind == "notes_decoding":
            self.finishing = True
        elif kind == "notes_done":
            if not self.received:
                d.show(Result("No speech detected. Check the input and try again."))
            elif self.split:
                d.show(Result("A long phrase was split. Check the joining words."))
            self.cancel()

    def tick(self, now):
        if self.deadline:
            if not self.here():
                self.cancel()
            elif now > self.deadline + 15000:
                self.cancel()
                self.desk.show(
                    Result("Dictation timed out. Check the last phrase.", "error")
                )

    @Slot(str)
    def copy(self, text):
        if text and self.here():
            QGuiApplication.clipboard().setText(text)
            self.desk.show(Result("Copied to clipboard."))
