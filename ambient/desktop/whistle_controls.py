"""Qt-facing whistle settings, pitch examples and isolated microphone practice."""

from dataclasses import asdict

from PySide6.QtCore import Property, QObject, Signal, Slot

from ..melody import BEND_ACTIONS, COMMANDS, SIX_NOTES, STARTERS, caution, guide
from .session import Result
from .whistles import TEST_MS, demonstrate, example, example_wav
from .workers import now_ms


class WhistleControls(QObject):
    changed = Signal()

    def __init__(self, desk):
        super().__init__(desk)
        self.desk = desk
        self.deadline = 0
        self.hint = {}
        self.hint_until = 0
        self._trace = {}
        self._draft = {}

    def settings(self):
        settings = self.desk.prefs.router.settings
        return {
            **asdict(settings.whistle),
            "rising": settings.controls.rising,
            "falling": settings.controls.falling,
            "bends": list(BEND_ACTIONS),
            "commands": [{"id": k, "name": v} for k, v in COMMANDS.items()],
            "starters": STARTERS,
            "sixNotes": SIX_NOTES,
            "player": bool(self.desk.playback.player),
            "seconds": TEST_MS // 1000,
        }

    @Property("QVariantMap", notify=changed)
    def trace(self):
        return self._trace

    @Property("QVariantMap", notify=changed)
    def draft(self):
        return self._draft

    def update(self, value):
        if value != self._trace:
            self._trace = value
            if "calibration" in value:
                self._draft = value["calibration"]
            self.changed.emit()
            if value.get("calibration", {}).get("stage") == "review" and self.deadline:
                self.finish()

    @Slot()
    def clear(self):
        self._draft = {}
        self.clearTest()

    @Slot()
    def clearTest(self):
        self._trace = {}
        self.changed.emit()

    @Slot()
    def redoPauses(self):
        if self.deadline or not self._draft.get("band"):
            return
        self._draft = dict(
            self._draft,
            stage="timing",
            pause=0,
            matched=[],
            feedback="",
            retry=False,
            count=0,
            gaps=[],
        )
        self.clearTest()

    def reset(self):
        self.deadline = 0
        self.hint = {}
        self.clear()

    def progress(self, stamp, progress):
        d = self.desk
        settings = d.prefs.router.settings
        self.hint = {}
        if (
            not progress
            or not d.accepts_whistles(stamp)
            or not settings.whistle.guidance
            or settings.whistle.mode == "glides"
            or not settings.desktop.whistle
            or "whistle" not in settings.controls.triggers
            or d.session.armed
            or d.session.router.speech
            or d.session.pending
            or d.aim
        ):
            return
        steps, pause = progress
        if hint := guide(steps, settings.whistle.patterns):
            self.hint = {**hint, "pause": pause}
            # The next note can last up to 576 ms. An interrupted stream
            # must still lose its hint without waiting for the worker timeout.
            self.hint_until = stamp + 900

    def tick(self, now):
        if self.hint and now >= self.hint_until:
            self.hint = {}
        if self.deadline and now >= self.deadline:
            self.finish()

    @Slot()
    def start(self):
        self.listen(None)

    @Slot()
    def calibrate(self):
        if self._draft.get("stage") != "review":
            self.listen(self._draft)

    def listen(self, checkpoint):
        d = self.desk
        if d.settings_error or d.guide or d.practice or d.devices.testing:
            return
        if d.proposal:
            d.show(Result("Save or discard your calibration first.", "error"))
            return
        if d.playback.blocked:
            d.show(Result("Let the example finish before starting the mic."))
            return
        # Starting a microphone-only test stops the live session. Keep this
        # profile's completed calibration steps across an individual test.
        draft = self._draft
        d.stop()
        self._draft = draft
        self.changed.emit()
        d.clear_message()
        try:
            self.deadline = now_ms() + TEST_MS
            d.devices.start_mic(
                d.prefs.router.settings,
                "practice",
                self.deadline,
                calibration=checkpoint,
            )
            d.timer.setInterval(32)
            d.stateChanged.emit()
            d.refresh_live()
        except (OSError, RuntimeError, ValueError) as exc:
            self.deadline = 0
            d.error(exc)

    @Slot()
    def finish(self):
        d = self.desk
        self.deadline = 0
        if d.devices.testing:
            d.devices.stop("mic")
        if self._draft.get("stage") == "timing":
            # Never join notes measured in different microphone sessions.
            self._draft = dict(self._draft, count=0, gaps=[])
            self.changed.emit()
        if not d.devices.camera:
            d.timer.setInterval(100)
        d.stateChanged.emit()
        d.refresh_live()

    @Slot(str, result="QVariantMap")
    def preview(self, pattern):
        try:
            return demonstrate(pattern, self.desk.prefs.router.settings.whistle)
        except ValueError as exc:
            return {"error": str(exc)}

    @Slot(str)
    def play(self, pattern):
        d = self.desk
        if (
            not d.playback.player
            or "mic" in d.devices.active
            or d.devices.mic
            or d.playback.busy
        ):
            return
        try:
            samples = example(pattern, d.prefs.router.settings.whistle)
        except ValueError as exc:
            d.show(Result(str(exc), "error"))
            return
        d.playback.play(example_wav(samples), "example")

    @Slot(str, str, result=bool)
    def bind(self, action, pattern):
        if action not in COMMANDS:
            return False
        return self.save_patterns({action: pattern})

    @Slot(str, str, result=str)
    def warning(self, pattern, action):
        return caution(
            pattern, action, self.desk.prefs.router.settings.whistle.patterns
        )

    @Slot(bool)
    def starters(self, six_notes):
        if not any(self.desk.prefs.router.settings.whistle.patterns.values()):
            self.save_patterns(SIX_NOTES if six_notes else STARTERS)

    @Slot()
    def applyCalibration(self):
        draft = self._draft
        if draft.get("stage") != "review" or self.desk.devices.testing:
            return
        low, high = draft["band"]
        if self.save(
            {
                "whistle.low_hz": low,
                "whistle.high_hz": high,
                "whistle.pause_ms": draft["pause"],
            },
            "Whistle calibration",
        ):
            self.clear()

    def save_patterns(self, patterns):
        return self.save(
            {f"whistle.patterns.{key}": value for key, value in patterns.items()},
            "Melodies",
        )

    def save(self, edits, label):
        d = self.desk
        if d.settings_error or d.devices.testing or d.guide or d.practice:
            return False
        try:
            d.prefs.edit(edits)
            d.cancel()
            d.devices.stop("mic")
            d.session = d.new_session()
            d.use_map()
            d.refresh_live()
            d.stateChanged.emit()
            d.show(Result(f"{label} saved."))
            return True
        except (OSError, RuntimeError, ValueError) as exc:
            d.error(exc)
            return False
