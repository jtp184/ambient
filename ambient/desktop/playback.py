"""Interruptible Qt playback and half-duplex coordination with the microphone."""

import shutil
from collections import deque

from PySide6.QtCore import Property, QObject, QProcess, QTimer, Signal, Slot

from ..feedback import tone
from . import workers
from .session import Result
from .synthesis import phrases, synthesize
from .workers import now_ms

TAIL_MS = 240


def reply(result):
    """Speak only an explicitly configured response or a fixed cue."""
    if result.response:
        if result.kind == "done" or result.action == "reply":
            return result.response
        if result.kind == "preview":
            return "Preview. " + result.response
    action = {
        "focus": "focus",
        "point": "pointer move",
        "move": "window move",
        "workspace": "workspace switch",
        "scroll": "scroll",
        "play": "play",
        "pause": "pause",
        "type": "typing",
        "close": "close window",
        "launch": "application launch",
        "hotkey": "keyboard shortcut",
        "shell": "shell script",
        "python": "Python script",
    }.get(result.action, "action")
    return {
        "confirm": f"Confirm {action}.",
        "preview": f"Preview {action}.",
        "done": "Done.",
        "cancel": "Cancelled.",
    }.get(result.kind)


class Playback(QObject):
    changed = Signal()

    def __init__(self, desk):
        super().__init__(desk)
        self.desk = desk
        self.player = shutil.which("paplay") or shutil.which("aplay")
        self.espeak = bool(shutil.which("espeak-ng"))
        self.reader = self.process = None
        self.engine = self.kind = self.problem = ""
        self.queue = deque()
        self.total = self.index = 0
        self.peaks = []
        self.duration = 0
        self.waiting = self.started = self.hush_until = 0
        self.buffer = None
        self.clock = QTimer(self)
        self.clock.timeout.connect(self.tick)
        self.release = QTimer(self)
        self.release.setSingleShot(True)
        self.release.timeout.connect(self.resume)
        self.idle = QTimer(self)
        self.idle.setSingleShot(True)
        self.idle.timeout.connect(self.unload)
        self.arm_after = False

    @property
    def busy(self):
        return bool(self.kind)

    @property
    def blocked(self):
        return self.busy or self.release.isActive()

    @property
    def settings(self):
        return self.desk.prefs.router.settings.feedback

    def unavailable(self):
        if not self.player:
            return "Install paplay or aplay to play audio."
        if not self.espeak:
            return "Install eSpeak NG to read aloud."
        if self.settings.engine == "neural":
            if self.desk.devices.models["speech"] != "ready":
                return "Get the neural speech model in Settings."
        return ""

    @Property("QVariantMap", notify=changed)
    def state(self):
        return {
            "kind": self.kind,
            "busy": self.busy,
            "blocked": self.blocked,
            "preparing": bool(self.waiting and not self.process),
            "index": self.index,
            "total": self.total,
            "peaks": self.peaks,
            "duration": self.duration,
            "problem": self.problem,
            "espeak": self.espeak,
            "player": bool(self.player),
        }

    def signal_mic(self, command):
        devices = self.desk.devices
        if devices.mic_mode in ("voice", "whistle"):
            try:
                devices.send("mic", command)
            except OSError:
                devices.stop("mic")
                self.desk.stateChanged.emit()

    def begin(self, kind):
        if self.busy:
            self.stop()
        self.release.stop()
        self.idle.stop()
        self.problem = ""
        self.kind = kind
        self.desk.whistles.hint = {}
        self.signal_mic("suspend")
        self.changed.emit()

    def resume(self):
        self.hush_until = now_ms()
        self.signal_mic("resume")
        self.changed.emit()
        if self.arm_after:
            self.arm_after = False
            self.desk.action("arm")

    def feedback(self, result):
        if self.desk.devices.testing or self.kind == "reading":
            return
        if self.settings.voice == "verbal" and (line := reply(result)):
            self.speak(line, "reply")
        elif self.desk.session.options.cues and result.kind in (
            "confirm",
            "done",
            "cancel",
        ):
            if self.player:
                self.play(
                    tone("armed" if result.kind == "done" else result.kind), "cue"
                )

    def play(self, data, kind):
        self.begin(kind)
        self.output(data)

    @Slot(str)
    def read(self, text):
        d = self.desk
        if d.settings_error or d.guide or d.practice or d.devices.testing:
            return
        if (
            d.devices.mic_once
            or d.session.pending
            or d.session.armed
            or d.session.router.speech
            or d.aim
        ):
            d.show(Result("Finish or cancel your command first."))
            return
        self.speak(text, "reading")

    def speak(self, text, kind):
        try:
            if reason := self.unavailable():
                raise ValueError(reason)
            lines = deque(phrases(text))
            self.begin(kind)
            if not self.reader or self.engine != self.settings.engine:
                self.unload()
                self.engine = self.settings.engine
                self.reader = workers.Worker(
                    synthesize, self.desk.devices.root, self.engine
                )
            self.total = len(lines)
            self.queue = lines
            self.request()
        except (OSError, RuntimeError, ValueError) as exc:
            self.fail(str(exc), alert=kind == "reading")

    def request(self):
        if self.queue:
            self.reader.send((self.queue.popleft(), self.settings))
            self.waiting = self.reader.last = now_ms()
            self.clock.start(16)
            self.changed.emit()

    def tick(self):
        # Keep at most one synthesized phrase ahead of the audio device.
        if self.waiting:
            try:
                for _, data in self.reader.events(15000):
                    self.waiting = 0
                    if self.process:
                        self.buffer = data
                        self.clock.start(100)
                    else:
                        self.output(data)
                    break
            except (OSError, RuntimeError):
                self.fail("Speech unavailable. Check the voice in Settings.")
                return
        if self.process and now_ms() - self.started > 70000:
            self.fail("The audio player stopped responding.")

    def output(self, data):
        self.started = now_ms()
        self.index += 1
        if self.kind == "reading":
            self.peaks, self.duration = envelope(data)
        player = self.process = QProcess(self)
        player.setStandardErrorFile(QProcess.nullDevice())
        player.setStandardOutputFile(QProcess.nullDevice())
        player.finished.connect(self.finished)
        player.errorOccurred.connect(self.player_error)
        player.start(self.player, [])
        player.write(data)
        player.closeWriteChannel()
        self.clock.start(100)
        self.request()
        self.changed.emit()

    def player_error(self, *_):
        if self.sender() == self.process:
            self.fail("Cannot play audio. Check your output device.")

    def finished(self, code, status):
        if self.sender() != self.process:
            return
        self.process.deleteLater()
        self.process = None
        if code or status != QProcess.ExitStatus.NormalExit:
            self.fail("Cannot play audio. Check your output device.")
        elif self.buffer is not None:
            data, self.buffer = self.buffer, None
            self.output(data)
        elif self.waiting:
            self.changed.emit()
        else:
            self.stop()

    def fail(self, message, alert=None):
        if alert is None:
            alert = self.kind in ("reading", "example")
        self.problem = message
        self.stop()
        self.unload()
        self.changed.emit()
        if alert:
            self.desk.show(Result(message, "error"))

    @Slot()
    def stop(self):
        self.arm_after = False
        if not self.busy:
            return
        self.kind = ""
        self.clock.stop()
        self.total = self.index = 0
        self.peaks = []
        self.duration = 0
        self.queue.clear()
        self.buffer = None
        if self.process:
            player, self.process = self.process, None
            player.kill()
            player.waitForFinished(300)
            player.deleteLater()
        if self.waiting:
            self.unload()
        elif self.reader:
            self.idle.start(60000)
        self.release.start(TAIL_MS)
        self.changed.emit()

    def unload(self):
        self.idle.stop()
        if self.reader:
            self.reader.close(immediate=bool(self.waiting))
        self.reader = None
        self.waiting = 0

    def close(self):
        self.stop()
        self.release.stop()
        self.unload()
        self.changed.emit()


def envelope(data):
    """Only share an output waveform thumbnail and its duration with QML."""
    import io
    import wave

    import numpy as np

    with wave.open(io.BytesIO(data)) as audio:
        duration = round(1000 * audio.getnframes() / audio.getframerate())
        values = np.frombuffer(audio.readframes(audio.getnframes()), "<i2")
    levels = np.abs(values.astype("f"))
    levels = np.pad(levels, (0, -len(levels) % 80)).reshape(80, -1).max(axis=1)
    return np.sqrt(levels / max(1.0, levels.max())).tolist(), duration
