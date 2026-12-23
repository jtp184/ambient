"""The Qt session boundary. The camera, microphone and action consent start off."""

import json
import shutil
from collections import deque
from dataclasses import asdict

from PySide6.QtCore import Property, QObject, QTimer, Signal, Slot
from PySide6.QtGui import QCursor, QGuiApplication

from ..diagnostics import desktop_session, i3_available, version
from ..settings import CHOICES
from . import displays, workers
from .controls import KEYS, Shortcuts
from .devices import Devices
from .notes import NotesController
from .playback import Playback
from .practice import Practice
from .preferences import Preferences, calibration_path, load_map, store_map
from .session import Lens, Result, Session
from .tracking import Guide, Tracker
from .whistle_controls import WhistleControls
from .workers import now_ms
from .x11 import OverlayFocus

ERRORS = (OSError, ValueError, TypeError, RuntimeError, KeyError)
WHISTLE_AGAIN = "Try again with a quiet pause. Wait for “Speak now”."


class Bridge(QObject):
    stateChanged = Signal()
    liveChanged = Signal()
    guideChanged = Signal()
    messageChanged = Signal()
    navigate = Signal(str)

    def __init__(self, path, profile, images):
        super().__init__()
        self.images = images
        self.version = version()
        self.x11 = (
            QGuiApplication.platformName() == "xcb" and desktop_session() == "x11"
        )
        self.i3 = self.x11 and i3_available()
        self.screens = displays.screens()
        self.settings_error = ""
        try:
            self.prefs = Preferences(path, self.screens, profile)
        except ERRORS as exc:
            if profile is not None:
                raise
            # Keep a broken hand-edited file intact. Only the recovery
            # dialog is available until the corrected file validates.
            self.settings_error = str(exc)
            self.prefs = Preferences(path, self.screens, defaults=True)
        self.devices = Devices()
        self._whistles = WhistleControls(self)
        self.window = self.keys = None
        self.compact = False
        self.overlay_focus = OverlayFocus()
        self.map_path = self.model = self.tracker = None
        self.guide = self.proposal = self.lens = None
        self.calibration_mode = ""
        self.practice = self.practice_path = None
        self.rounds = {}
        self.aim = ""
        self.aim_until = self.whistle_after = 0
        self.mic_ready = None
        self.report = {}
        self.lens_until = self.ignore_until = 0
        self.mirror = self.capturing = False
        self._live = {}
        self._message = {"kind": "", "text": ""}
        self.message_until = 0
        self.frame_times = deque(maxlen=30)
        self.reason = ""
        self.session = self.new_session()
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.pump)
        self.timer.start(100)
        self._playback = Playback(self)
        self._notes = NotesController(self)
        self.refresh_live()
        app = QGuiApplication.instance()
        app.screenAdded.connect(self.screen_added)
        app.screenRemoved.connect(self.layout_changed)
        for display in app.screens():
            display.geometryChanged.connect(self.layout_changed)

    @Property(QObject, constant=True)
    def whistles(self):
        return self._whistles

    @Property(QObject, constant=True)
    def playback(self):
        return self._playback

    @Property(QObject, constant=True)
    def notes(self):
        return self._notes

    def new_session(self):
        return Session(self.prefs, QCursor.setPos, self.own_windows)

    @property
    def can_request(self):
        return bool(
            self.tracker
            and self.model
            and self.devices.camera
            and not (self.guide or self.proposal or self.practice)
            and self.prefs.matches(self.screens)
            and self.session.router.ui.target == "os"
            and any(self.model.checks[s.name].usable(s) for s in self.screens)
        )

    @property
    def attention(self):
        """Report live camera processing independently of the saved preference."""
        if self.devices.camera:
            return "attentive" if self.devices.hands else "watching"
        return "starting" if "camera" in self.devices.active else "off"

    def own_windows(self):
        return {w.winId() for w in QGuiApplication.topLevelWindows() if w.isVisible()}

    def screen_added(self, display):
        display.geometryChanged.connect(self.layout_changed)
        self.layout_changed()

    def layout_changed(self, *_):
        self.stop()
        QTimer.singleShot(250, self.discover)

    @Slot()
    def detectCameras(self):
        cameras = workers.cameras()
        if self.devices.cameras != cameras:
            self.devices.cameras = cameras
            self.stateChanged.emit()

    @Slot()
    def discover(self):
        try:
            self.i3 = self.x11 and i3_available()
            current = displays.screens()
            if current != self.screens:
                self.stop()
                self.screens = current
                self.model = self.map_path = None
                self.show(
                    Result(
                        "Display layout changed. Review your displays before starting."
                    )
                )
            self.devices.scan()
            self.stateChanged.emit()
        except ERRORS as exc:
            self.error(exc)

    def accuracy(self):
        model = self.proposal or self.model
        if not model:
            return []
        results = []
        for s in self.screens:
            check = model.checks[s.name]
            previous = (
                self.model.checks[s.name] if self.model and self.proposal else None
            )
            results.append(
                {
                    "name": s.name,
                    "width": s.width,
                    "height": s.height,
                    "targets": self.report.get(s.name, []),
                    "saved": self.metrics(previous, s) if previous else {},
                    "regression": bool(
                        previous
                        and (
                            previous.precise(s)
                            and not check.precise(s)
                            or previous.usable(s)
                            and not check.usable(s)
                        )
                    ),
                    **self.metrics(check, s),
                }
            )
        return results

    @staticmethod
    def metrics(check, screen):
        return {
            "median": round(check.median),
            "p90": round(check.p90),
            "hits": check.hits,
            "total": check.total,
            "grade": "Pointer"
            if check.precise(screen)
            else "Window"
            if check.usable(screen)
            else "Preview",
        }

    @Property("QVariantMap", notify=stateChanged)
    def state(self):
        prefs = self.prefs
        settings = prefs.router.settings
        options = settings.desktop
        profile = prefs.profile
        shortcuts = {
            action: options.modifiers + "+" + key.capitalize()
            for key, action in KEYS.items()
        }
        explicit = (
            prefs.config.base if profile == "base" else prefs.config.profiles[profile]
        )
        model = self.proposal or self.model
        accuracy = self.accuracy()
        labels = self.session.labels
        return {
            **self.devices.summary(),
            "version": self.version,
            "path": str(prefs.path),
            "saved": prefs.saved is not None,
            "settingsError": self.settings_error,
            "profile": profile,
            "defaultProfile": prefs.config.default,
            "profiles": ["base", *prefs.config.profiles],
            "level": prefs.router.level,
            "options": asdict(options),
            "feedback": asdict(settings.feedback),
            "notes": asdict(settings.notes),
            "appearance": asdict(settings.appearance),
            "compact": self.compact,
            "whistle": self.whistles.settings(),
            "timing": asdict(settings.timing),
            "triggers": list(settings.controls.triggers),
            "gestures": settings.controls.gestures,
            "disabled": list(settings.controls.disabled_actions),
            "resolutions": list(CHOICES["resolution"]),
            "framings": list(CHOICES["framing"]),
            "modifiers": list(CHOICES["modifiers"]),
            "vocabulary": prefs.router.vocabulary.tables,
            "explicit": explicit.get("vocabulary", {}),
            "shortcuts": shortcuts,
            "conflicts": self.keys.failed if self.keys else [],
            "keysAvailable": self.x11 and (not self.devices.camera or bool(self.keys)),
            "screens": [
                {**asdict(s), "label": labels.get(s.name, s.name)} for s in self.screens
            ],
            "layoutOK": prefs.matches(self.screens),
            "calibrated": self.model is not None,
            "review": self.proposal is not None,
            "reviewMode": self.calibration_mode if self.proposal else "",
            "accuracy": accuracy,
            "rounds": self.rounds if self.map_path == self.practice_path else {},
            "basis": model.basis if model else "",
            "attention": self.attention,
            "canRequest": self.can_request,
            "canEnable": self.can_request and self.x11,
            "control": self.session.enabled,
            "rehearsing": self.session.rehearsing,
            "confirmActions": list(settings.controls.confirm_actions),
            "voiceConfirm": "hotkey"
            in self.session.router.settings.controls.confirm_sources,
            "mirror": self.mirror,
            "linux": self.x11,
            "i3Running": self.i3,
            "tools": {
                name: bool(shutil.which(name)) for name in ("i3-msg", "playerctl")
            },
        }

    @Property("QVariantMap", notify=liveChanged)
    def live(self):
        return self._live

    @Property("QVariantMap", notify=messageChanged)
    def message(self):
        return self._message

    @Property("QVariantMap", notify=guideChanged)
    def guideState(self):
        if self.practice:
            return {
                "active": True,
                "screen": self.practice.screen.name,
                "practice": self.practice.view(),
            }
        g = self.guide
        if not g:
            return {"active": False}
        screen, u, v = g.target
        return {
            "active": True,
            "screen": screen.name,
            "x": u,
            "y": v,
            "progress": g.progress,
            "number": len(g.samples) + 1,
            "total": len(g.targets),
            "hint": g.hint,
            "checking": g.checking,
        }

    def refresh_live(self):
        point = self.tracker.point if self.tracker else None
        if self.lens and point and point.screen != self.lens.screen:
            point = None
        session = self.session
        fps = 0
        if len(self.frame_times) > 1:
            fps = round(
                (len(self.frame_times) - 1)
                * 1000
                / max(1, self.frame_times[-1] - self.frame_times[0])
            )
        status = self.tracker.reason if self.tracker else self.reason
        pending = session.pending
        prompt, outline = session.confirmation(self.lens)
        at = point.screen if point else self.screens[0]
        if pending:
            at = session.target.point.screen
        if self.lens:
            at = self.lens.screen
        summary = {
            "valid": bool(point),
            "ready": bool(point and point.ready),
            "precise": bool(point and point.precise),
            "screen": point.screen.name if point else "",
            "x": round(point.x) if point else 0,
            "y": round(point.y) if point else 0,
            "rx": round(point.rx) if point else 0,
            "ry": round(point.ry) if point else 0,
            "progress": point.progress if point else 0.0,
            "status": status or "Waiting for camera",
            "alignment": self.reason or "Waiting for camera",
            "aim": self.aim,
            "aimSeconds": max(0, (self.aim_until - now_ms() + 999) // 1000)
            if self.aim
            else 0,
            "fps": fps,
            "level": self.devices.level,
            "tune": self.whistles.hint,
            "testSeconds": max(0, (self.whistles.deadline - now_ms() + 999) // 1000),
            "noteSeconds": max(0, (self.notes.deadline - now_ms() + 999) // 1000),
            "finishing": self.notes.finishing,
            "frame": self.images.version if self.images.preview else 0,
            "armed": session.armed,
            "preparing": session.armed and self.mic_ready != session.serial,
            "listening": bool(session.router.speech),
            "armedByWhistle": session.router.trigger == "whistle",
            "armSeconds": max(
                0, round((session.router.armed_until - now_ms()) / 1000, 1)
            )
            if session.armed
            else 0,
            "confirm": bool(pending),
            "sensitive": bool(pending and pending[1]["action"] in ("type", "close")),
            "onTarget": session.on_target(now_ms()),
            "prompt": prompt,
            "canGesture": self.devices.hands and session.gesture_allowed,
            "handReady": session.hand.neutral,
            "handProgress": session.hand.progress,
            "outline": list(outline) if outline else [],
            "remaining": max(0, round((pending[0] - now_ms()) / 1000, 1))
            if pending
            else 0,
            "lens": bool(self.lens),
            "lensFrame": self.images.lens_version if self.lens else 0,
            "zoom": self.lens.factor if self.lens else 1,
            "zoomed": bool(self.lens and self.lens.parent),
            "lensSeconds": max(0, (self.lens_until - now_ms() + 999) // 1000)
            if self.lens
            else 0,
            "practiceSeconds": max(
                0, (self.practice.lens_until - now_ms() + 999) // 1000
            )
            if self.practice
            else 0,
            "capturing": self.capturing,
            "display": asdict(at),
        }
        if summary != self._live:
            self._live = summary
            self.liveChanged.emit()

    def show(self, result):
        if not result:
            return
        self._message = {"kind": result.kind, "text": result.message}
        if self.tracker and self.tracker.point:
            self._message["display"] = asdict(self.tracker.point.screen)
        self.message_until = now_ms() + (7500 if result.kind == "error" else 3600)
        self.messageChanged.emit()
        self.playback.feedback(result)

    def clear_message(self):
        self._message = {"kind": "", "text": ""}
        self.message_until = 0
        self.messageChanged.emit()

    def error(self, exc):
        self.cancel()
        if self.practice:
            self.finish_practice()
        self.show(Result(str(exc), "error"))
        self.refresh_live()
        self.stateChanged.emit()

    def cancel(self):
        self.aim = ""
        self.playback.stop()
        self.session.cancel()
        self.stop_speech()
        self.close_lens()

    def stop_speech(self):
        self.whistles.hint = {}
        self.whistle_after = now_ms()
        if self.devices.mic_once:
            self.devices.stop("mic")
            self.stateChanged.emit()
        elif self.devices.mic and self.devices.mic_mode in ("voice", "whistle"):
            try:
                self.devices.send("mic", "cancel")
            except OSError:
                self.devices.stop("mic")
                self.stateChanged.emit()

    def shortcut(self, action):
        pending = self.session.pending
        if (
            action != "confirm"
            or not pending
            or pending[1]["action"] not in ("type", "scroll")
        ):
            self.action(action)
            return

        # The same chord that confirms scrolling can otherwise send Ctrl+wheel
        # (zoom). Never apply a delayed key release to a subsequent proposal.
        def released():
            if not self.keys or self.session.pending is not pending:
                return
            if self.keys.confirming():
                QTimer.singleShot(24, released)
            else:
                self.action(action)

        released()

    def enable_keys(self):
        if self.keys:
            self.keys.close()
            self.keys = None
        if self.session.options.shortcuts and self.devices.camera and self.x11:
            try:
                self.keys = Shortcuts(self.session.options.modifiers, self.shortcut)
                if self.keys.failed:
                    self.show(
                        Result(
                            "Some shortcuts are already taken. See Commands.", "error"
                        )
                    )
            except Exception:
                self.show(
                    Result(
                        "Shortcuts unavailable. Use ambient control or change the modifier keys.",
                        "error",
                    )
                )

    def stop(self):
        self.aim = ""
        self.overlay_focus.release()
        self.devices.stop("camera")
        self.notes.reset()
        self.playback.close()
        self.whistles.reset()
        self.enable_keys()
        self.close_lens()
        self.session.clear()
        self.tracker = self.guide = self.proposal = self.practice = None
        self.report.clear()
        self.images.preview = None
        self.mirror = False
        self.reason = ""
        self.frame_times.clear()
        self.timer.setInterval(100)
        self.guideChanged.emit()
        self.refresh_live()
        self.stateChanged.emit()

    def shutdown(self):
        self.stop()
        self.timer.stop()
        self.devices.close()

    def use_map(self):
        self.session.history.clear()
        self.tracker = None
        if self.model and self.devices.camera and not self.proposal and not self.guide:
            settings = self.prefs.router.settings
            self.tracker = Tracker(
                self.screens,
                self.model,
                settings.gaze,
                settings.desktop.dwell_ms,
                settings.desktop.smoothing_ms,
            )

    def set_mirror(self, enabled):
        self.mirror = bool(enabled and self.devices.camera)
        self.images.preview = None
        self.devices.send("camera", "preview" if self.mirror else "hide")
        self.stateChanged.emit()

    def prepare_guide(self):
        if not self.devices.camera:
            raise ValueError("Start your camera first.")
        if not self.prefs.matches(self.screens):
            raise ValueError("Apply your display layout in Settings first.")
        self.cancel()
        self.devices.stop("mic")
        self.session.clear()
        self.set_mirror(False)
        self.clear_message()

    def setup(self, mode):
        self.prepare_guide()
        self.calibration_mode = mode
        self.tracker = self.proposal = None
        self.report.clear()
        self.guide = Guide(
            self.screens,
            now_ms(),
            previous=self.model if mode in ("recenter", "check") else None,
            detailed=mode == "detailed",
            check_only=mode == "check",
        )
        self.guideChanged.emit()

    @Slot(str)
    def startPractice(self, name):
        if self.practice or self.guide or self.settings_error:
            return
        try:
            screen = next((s for s in self.screens if s.name == name), None)
            if not screen or not self.tracker or not self.map_path:
                raise ValueError("Start your camera and save a calibration first.")
            if "point" in self.session.controls.disabled_actions:
                raise ValueError("Pointing is disabled in this profile.")
            check = self.model.checks[name]
            self.prepare_guide()
            if self.practice_path != self.map_path:
                self.rounds.clear()
                self.practice_path = self.map_path
            self.practice = Practice(screen, check, now_ms())
            self.reset_gaze()
            self.refresh_live()
            self.stateChanged.emit()
            self.guideChanged.emit()
        except ERRORS as exc:
            self.error(exc)

    def finish_practice(self):
        self.overlay_focus.release()
        run = self.practice
        if run.finished:
            name = run.screen.name
            check = self.model.checks[name]
            opts = self.session.options
            summary = {
                "width": run.screen.width,
                "height": run.screen.height,
                "dwell_ms": opts.dwell_ms,
                "smoothing_ms": opts.smoothing_ms,
                "median": round(check.median),
                "p90": round(check.p90),
                "rows": run.report(),
            }
            # Keep just two aggregate comparisons per display for this setup.
            self.rounds[name] = [summary, *self.rounds.get(name, [])[:1]]
        self.practice = None
        self.reset_gaze()
        self.guideChanged.emit()
        self.navigate.emit("Calibration")
        self.stateChanged.emit()

    @Slot(str)
    def copyPractice(self, name):
        if self.practice_path == self.map_path and name in self.rounds:
            QGuiApplication.clipboard().setText(json.dumps(self.rounds[name], indent=2))
            self.show(Result("Practice summary copied. Latest round first."))

    def finish_setup(self):
        self.overlay_focus.release()
        if self.guide and self.guide.result:
            self.report = self.guide.report()
        self.guide = None
        self.guideChanged.emit()
        if not self.proposal:
            self.use_map()
        self.navigate.emit("Calibration")
        self.stateChanged.emit()

    def set_lens(self, lens):
        self.images.magnify(lens)
        self.lens = lens
        self.lens_until = now_ms() + Lens.TIMEOUT_MS
        self.reset_gaze()
        self.refresh_live()

    def reset_gaze(self):
        # Frames already in the camera pipeline belong to the previous view.
        self.ignore_until = now_ms() + 120
        self.session.history.clear()
        if self.tracker:
            self.tracker.clear()

    def zoom(self, at=None):
        if self.capturing:
            return
        self.session.cancel()
        self.stop_speech()
        self.clear_message()
        if self.lens and self.lens.parent:
            self.set_lens(self.lens.parent)
            return
        point = self.session.point(now_ms(), at)
        if not point:
            if self.lens:
                self.show(Result("Hold your gaze still to zoom in."))
                return
            raise ValueError("Hold your gaze inside a calibrated display.")
        lens = Lens.around(point, self.lens)
        if self.lens:
            self.set_lens(lens)
            return
        self.capturing = True
        self.refresh_live()
        token = self.session.serial

        def capture():
            if not self.capturing or token != self.session.serial:
                return
            self.capturing = False
            try:
                self.images.capture(lens)
                self.set_lens(lens)
            except ERRORS as exc:
                self.error(exc)

        # Remove marker and status overlays before copying the selected pixels.
        QTimer.singleShot(80, capture)

    def close_lens(self):
        self.capturing = False
        self.images.clear_lens()
        if self.lens:
            self.overlay_focus.release()
            self.lens = None
            self.reset_gaze()

    def arm(self, source, *, after_melody=False):
        if self.capturing or self.practice or self.session.pending:
            return
        if self.devices.mic_once and (self.session.armed or self.session.router.speech):
            return
        if not self.devices.mic:
            raise ValueError("Turn on your microphone before speaking.")
        if self.devices.mic_mode != "voice":
            raise ValueError(
                "Whistles only. Turn off the mic and start voice to speak."
            )
        if not self.can_request:
            raise ValueError("Calibrate your gaze first.")
        if self.playback.blocked:
            if source == "hotkey" and not self.session.pending:
                self.playback.stop()
                self.playback.arm_after = True
                self.show(Result("Getting ready…"))
            return
        self.whistle_after = now_ms()
        arm = self.session.arm(self.whistle_after, source)
        self.whistles.hint = {}
        self.devices.send("mic", (*arm, True) if after_melody else arm)
        self.clear_message()

    def accepts_whistles(self, stamp):
        return (
            self.devices.mic
            and not self.playback.blocked
            and self.devices.mic_mode in ("voice", "whistle")
            and not (self.practice or self.guide or self.proposal or self.capturing)
            and self.tracker
            and 0
            <= now_ms() - stamp
            <= min(300, self.session.router.settings.gaze.stale_ms)
            and stamp
            >= max(self.whistle_after, self.playback.hush_until, self.ignore_until)
        )

    def whistle(self, stamp, pattern, serial, *, retry=False):
        session = self.session
        if not self.accepts_whistles(stamp) or (
            serial is not None and serial != session.serial
        ):
            return
        now = now_ms()
        self.whistles.hint = {}
        meaning = session.whistle_meaning(pattern)
        busy = self.aim or session.armed or session.pending or session.router.speech
        if retry:
            if not busy and meaning == "arm" and self.devices.mic_mode == "voice":
                self.show(Result(WHISTLE_AGAIN))
            return
        if meaning == "mic_off":
            self.operate("mic-off")
            return
        if meaning in ("preview", "stop"):
            self.operate(meaning)
            return
        if meaning == "cancel":
            if busy or self.lens:
                self.cancel()
                self.show(Result("Cancelled by whistle", "cancel"))
            return
        if busy or meaning == "ignore":
            return
        if meaning == "arm":
            if self.devices.mic_mode == "voice":
                self.arm("whistle", after_melody=pattern not in ("rise", "fall"))
            else:
                self.show(Result("Voice is off. Start voice to speak a command."))
        elif meaning == "lens":
            self.zoom(at=stamp)
        elif meaning == "toggle":
            if not self.lens and (self.compact or self.window.property("canHide")):
                self.operate("toggle")
        else:
            result = session.melody(now, stamp, pattern, lens=bool(self.lens))
            if result:
                if result.kind != "confirm":
                    self.close_lens()
                self.show(result)

    def frame(self, ms, features, reason, picture):
        if (
            not self.devices.camera
            or now_ms() - ms > self.prefs.router.settings.gaze.stale_ms
        ):
            return
        self.frame_times.append(ms)
        self.reason = reason or "Both eyes in view"
        if self.mirror and picture:
            self.images.mirror(*picture)
        if self.guide:
            try:
                self.guide.push(ms, features, reason)
            except (ValueError, ArithmeticError) as exc:
                self.finish_setup()
                self.error(exc)
                return
            if self.guide.result:
                self.proposal = self.guide.result
                self.finish_setup()
            else:
                self.guideChanged.emit()
        elif self.tracker and ms >= self.ignore_until and not self.capturing:
            point = self.tracker.push(ms, features, reason)
            self.session.observe(ms, self.lens.project(point) if self.lens else point)

    def handle(self, kind, data):
        if kind in ("note", "notes_decoding", "notes_done"):
            self.notes.handle(kind, data)
            return
        if kind == "frame":
            self.frame(*data)
            return
        if kind == "level":
            return
        if kind == "camera":
            self.timer.setInterval(16)
            self.enable_keys()
            self.map_path = calibration_path(
                self.prefs.path, self.screens, self.devices.camera
            )
            problem = ""
            try:
                self.model = load_map(self.map_path, self.screens)
            except (ValueError, OSError) as exc:
                self.model = None
                problem = str(exc)
            self.use_map()
            if not self.model:
                if self.compact:
                    self.operate("show")
                self.navigate.emit("Calibration")
                self.set_mirror(True)
                if problem:
                    self.show(Result(problem, "error"))
        elif kind == "failure":
            channel, reason = data
            if channel == "camera":
                self.stop()
            if channel == "mic":
                self.cancel()
                self.notes.cancel()
                if self.whistles.deadline:
                    self.whistles.finish()
            self.show(Result(reason, "error"))
        elif kind == "installed":
            self.show(Result(f"{data[0].capitalize()} model ready"))
        elif kind == "whistle_test":
            if self.devices.testing:
                self.whistles.update(data[0])
            return
        elif kind == "whistle_end":
            if self.devices.testing:
                self.whistles.finish()
            return
        elif kind == "microphone":
            if self.devices.testing or self.devices.dictating:
                self.clear_message()
            elif self.devices.mic_once:
                # Start the arm timer only after the device and model are ready.
                self.arm("hotkey")
            elif self.devices.mic_mode == "whistle":
                self.show(Result("Whistles on. Voice recognition is off."))
            else:
                self.show(Result("Microphone on. Arm when you're ready to speak."))
        elif kind == "hands":
            if data[2]:
                self.show(Result(data[2], "error"))
        elif kind == "hand":
            stamp, label = data
            if (
                not self.devices.hands
                or not 0
                <= now_ms() - stamp
                <= self.session.router.settings.gaze.stale_ms
            ):
                return
            if label == "Open_Palm" and (
                self.aim
                or self.session.armed
                or self.session.pending
                or self.session.router.speech
                or self.lens
            ):
                self.action("cancel")
            elif self.session.thumbs_up(now_ms(), stamp, label):
                self.action("confirm")
            return
        elif kind == "whistle_progress":
            self.whistles.progress(*data)
            return
        elif kind in ("whistle", "whistle_retry"):
            self.whistle(*data, retry=kind == "whistle_retry")
            return
        elif kind in ("armed", "early"):
            if data[0] == self.session.serial and self.session.armed:
                if kind == "armed":
                    self.mic_ready = data[0]
                else:
                    self.cancel()
                    self.show(Result(WHISTLE_AGAIN))
            return
        elif kind == "onset":
            stamp, serial = data
            self.session.onset(now_ms(), stamp, serial)
            return
        elif kind == "final":
            _, serial, text = data
            result = self.session.final(now_ms(), serial, text, lens=bool(self.lens))
            if result:
                if self.devices.mic_once:
                    self.stop_speech()
                if result.kind != "confirm":
                    self.close_lens()
                self.show(result)
            return
        elif kind in ("gap", "timeout", "overrun"):
            if self.session.serial == data[1]:
                self.cancel()
                self.show(
                    Result(
                        {
                            "gap": "Audio interrupted. Arm again.",
                            "timeout": "Listening timed out",
                            "overrun": "Try a shorter command.",
                        }[kind],
                        "cancel",
                    )
                )
            return
        self.stateChanged.emit()

    def pump(self):
        try:
            for kind, data in self.devices.events():
                self.handle(kind, data)
            now = now_ms()
            self.whistles.tick(now)
            self.notes.tick(now)
            if self.tracker:
                self.tracker.expire(now)
            if self.aim and now >= self.aim_until:
                self.aim = ""
                self.show(
                    Result("Time to aim expired. Choose the action again.", "cancel")
                )
            if self.practice and self.practice.tick(now):
                if self.practice.finished:
                    self.finish_practice()
                else:
                    self.reset_gaze()
                    self.guideChanged.emit()
            if result := self.session.tick(now):
                self.cancel()
                self.show(result)
            if self.lens and (
                self.session.armed or self.session.router.speech or self.session.pending
            ):
                self.lens_until = now + Lens.TIMEOUT_MS
            elif self.lens and now > self.lens_until:
                self.cancel()
                self.show(Result("Precision lens closed"))
            if (
                self.message_until
                and now > self.message_until
                and not self.session.pending
            ):
                self.clear_message()
            self.refresh_live()
        except ERRORS as exc:
            self.error(exc)

    def panel(self, compact):
        if compact == self.compact:
            return
        if compact and (self.guide or self.practice or self.devices.testing):
            raise ValueError("Finish practice or calibration before hiding Ambient.")
        # Releasing or reclaiming an i3 tile can move every target. Never
        # carry an aim, speech request or confirmation across that change.
        self.notes.cancel()
        self.cancel()
        self.clear_message()
        if self.mirror:
            self.set_mirror(False)
        self.reset_gaze()
        self.compact = compact
        self.refresh_live()
        self.stateChanged.emit()

    def operate(self, action):
        self.playback.arm_after = False
        if self.devices.dictating:
            if action in ("cancel", "mic", "mic-off", "whistle-mic"):
                self.notes.cancel()
                return
            if action not in ("stop", "show", "hide", "toggle", "dismiss", "preview"):
                return
        if action == "mic-off":
            if self.devices.testing:
                self.whistles.finish()
            elif self.devices.mic or "mic" in self.devices.active:
                self.cancel()
                self.devices.stop("mic")
                self.show(Result("Microphone off"))
                self.stateChanged.emit()
                self.refresh_live()
            return
        if self.settings_error and action not in (
            "show",
            "stop",
            "reload",
            "copy-path",
        ):
            raise ValueError("Fix your configuration and reload it first.")
        if self.session.pending and action in (
            "aim-point",
            "aim-lens",
            "aim-focus",
            "take-aim",
            "point",
            "focus",
            "display",
            "lens",
            "arm",
            "speak-once",
            "use-voice",
            "use-whistles",
        ):
            # Neither a repeated shortcut nor another input may replace the
            # proposal the user is currently reading.
            return
        # A workspace button selects the verb. Sample gaze only after the
        # user has looked away from the button and explicitly pressed Enter.
        if action == "take-aim":
            if not self.aim:
                return
            if now_ms() >= self.aim_until or not self.window.isActive():
                action = "cancel"
            else:
                action = self.aim
        self.aim = ""
        if action == "toggle":
            action = "show" if self.compact else "hide"
        if action == "show":
            if self.practice:
                self.finish_practice()
            if self.lens or self.capturing:
                self.cancel()
            self.panel(False)
            self.window.showNormal()
            self.window.raise_()
            self.window.requestActivate()
        elif action == "hide":
            self.panel(True)
        elif action == "stop":
            self.stop()
            self.clear_message()
        elif self.devices.testing:
            if action in ("cancel", "mic", "whistle-mic"):
                self.whistles.finish()
            elif action == "dismiss":
                self.clear_message()
            return
        elif action == "cancel":
            playing = self.playback.busy
            self.cancel()
            if self.guide:
                self.finish_setup()
            if self.practice:
                self.finish_practice()
            self.show(Result("Cancelled", "info" if playing else "cancel"))
        elif self.practice:
            # Never fall through to a live shortcut or a desktop capture.
            now = now_ms()
            if self.practice.act(now, action, self.session.point(now)):
                self.reset_gaze()
                self.guideChanged.emit()
                self.refresh_live()
            return
        elif action == "back" and self.guide:
            self.guide.back(now_ms())
            self.guideChanged.emit()
        elif self.guide:
            return
        elif action == "dismiss":
            self.clear_message()
        elif action == "refresh":
            self.discover()
        elif action == "inputs":
            self.devices.start("inputs", workers.microphones)
        elif action == "camera":
            if "camera" in self.devices.active:
                self.stop()
            else:
                self.clear_message()
                self.model = self.map_path = None
                self.devices.start_camera(self.prefs.router)
        elif action in (
            "mic",
            "whistle-mic",
            "speak-once",
            "use-voice",
            "use-whistles",
        ):
            self.command_mic(action)
        elif action == "mirror":
            self.set_mirror(not self.mirror)
        elif action in ("calibrate", "detailed", "recenter", "check"):
            self.setup(action)
        elif action == "accept" and self.proposal:
            store_map(self.map_path, self.proposal)
            self.model, self.proposal = self.proposal, None
            self.report.clear()
            self.use_map()
            self.show(Result("Calibration saved for this camera and layout."))
            self.navigate.emit("Workspace")
        elif action == "discard":
            self.proposal = None
            self.report.clear()
            self.use_map()
        elif action == "forget" and self.map_path:
            self.cancel()
            self.devices.stop("mic")
            self.session.clear()
            self.map_path.unlink(missing_ok=True)
            self.rounds.clear()
            self.model = self.proposal = self.tracker = None
            self.show(Result("Saved calibration removed."))
        elif action in ("rehearse", "control", "preview"):
            self.cancel()
            self.session.clear()
            self.reset_gaze()
            if action == "rehearse":
                if not self.can_request:
                    raise ValueError(
                        "Calibrate your gaze before practicing confirmation."
                    )
                self.session.rehearsing = True
            elif action == "control":
                if not self.can_request or not self.x11:
                    raise ValueError("Check your calibration before enabling control.")
                self.session.enabled = True
                if self.prefs.router.settings.appearance.hide_on_control:
                    self.panel(True)
            self.show(
                Result(
                    "Desktop control enabled"
                    if self.session.enabled
                    else "Practice in Preview. Confirming leaves your desktop unchanged."
                    if self.session.rehearsing
                    else "Preview mode"
                )
            )
        elif self.capturing:
            return
        elif action in ("aim-point", "aim-focus", "aim-lens"):
            if not self.tracker:
                raise ValueError("Calibrate your gaze first.")
            selected = action.removeprefix("aim-")
            if selected in self.session.controls.disabled_actions:
                raise ValueError("This action is disabled in the current profile.")
            self.cancel()
            self.clear_message()
            self.reset_gaze()
            self.aim = selected
            self.aim_until = now_ms() + 10000
        elif action == "lens":
            self.zoom()
        elif action == "arm":
            self.arm("hotkey")
        elif action == "confirm":
            pending = self.session.pending
            if pending:
                self.playback.stop()
            self.show(self.session.confirm(now_ms()))
            if pending:
                self.close_lens()
        elif action in ("point", "focus", "display"):
            if self.lens and action == "display":
                raise ValueError("Choose Point or Focus inside the precision lens.")
            self.stop_speech()
            result = self.session.manual(now_ms(), action)
            if result.kind != "confirm":
                self.close_lens()
            self.show(result)
        elif action in ("get-gaze", "get-voice", "get-hands", "get-speech"):
            self.devices.fetch(action[4:])
        elif action == "cancel-download":
            self.devices.stop("models")
            self.devices.scan()
        elif action == "layout":
            self.prefs.edit(layout=self.screens)
            self.stop()
            self.session = self.new_session()
            self.show(Result("Using the current displays."))
        elif action == "default":
            self.prefs.edit(default=self.prefs.profile)
            self.show(Result("Default profile saved."))
        elif action == "init":
            if self.prefs.saved is None:
                self.prefs.commit(self.prefs.text, self.prefs.profile)
                self.show(Result("Personal configuration created."))
        elif action == "reload":
            self.stop()
            try:
                fresh = Preferences(self.prefs.path, self.screens)
                current = self.prefs.profile
                if not self.settings_error and (
                    current == "base" or current in fresh.config.profiles
                ):
                    fresh.select(current)
            except ERRORS as exc:
                if self.settings_error:
                    self.settings_error = str(exc)
                raise
            self.prefs = fresh
            self.settings_error = ""
            self.model = self.map_path = None
            self.session = self.new_session()
            self.show(Result("Settings reloaded. Start the camera when ready."))
        elif action == "copy-path":
            QGuiApplication.clipboard().setText(str(self.prefs.path))
            self.show(Result("Configuration path copied."))
        else:
            raise ValueError("That action is currently unavailable.")
        self.stateChanged.emit()
        self.refresh_live()

    def command_mic(self, action):
        mode = {
            "mic": "voice",
            "whistle-mic": "whistle",
            "speak-once": "once",
            "use-voice": "voice",
            "use-whistles": "whistle",
        }[action]
        running = "mic" in self.devices.active or self.devices.mic
        if running:
            if action == "speak-once":
                if self.devices.mic_once or self.devices.mic_mode != "voice":
                    return
                self.arm("hotkey")
                return
            if action in ("mic", "whistle-mic"):
                self.operate("mic-off")
                return
            if mode == self.devices.mic_mode and not self.devices.mic_once:
                return
        if self.session.pending:
            return
        if self.playback.blocked:
            raise ValueError("Let playback finish before starting the mic.")
        if not self.can_request:
            raise ValueError("Start the camera and save a usable calibration first.")
        if mode == "once" and "hotkey" not in self.session.controls.triggers:
            raise ValueError("Hotkey activation is off in this profile.")
        if mode == "whistle" and not (
            self.session.options.whistle and "whistle" in self.session.controls.triggers
        ):
            raise ValueError("Enable live whistles in Commands first.")
        if (
            action in ("use-voice", "speak-once")
            and self.devices.models["voice"] != "ready"
        ):
            raise ValueError("Get the English voice model in Settings → Devices.")
        self.cancel()
        if running:
            self.devices.stop("mic")
        self.clear_message()
        self.devices.start_mic(self.prefs.router.settings, mode)

    def control(self, action):
        try:
            if action != "status":
                self.operate(action)
        except ERRORS as exc:
            self.error(exc)
            return {"error": str(exc)}
        return {
            "compact": self.compact,
            "attention": self.attention,
            "camera": self.devices.camera is not None,
            "microphone": self.devices.mic is not None,
            "mic_mode": self.devices.mic_mode,
            "one_command": self.devices.mic_once,
            "profile": self.prefs.profile,
            "control": self.session.enabled,
            "rehearsing": self.session.rehearsing,
            "calibrated": self.model is not None,
            "armed": self.session.armed,
            "listening": bool(self.session.router.speech),
            "confirm": bool(self.session.pending),
            "practicing": self.practice is not None,
        }

    @Slot(str)
    def action(self, name):
        self.control(name)

    @Slot(str, bool)
    def profile(self, name, create):
        if self.settings_error:
            return
        try:
            if create:
                self.prefs.add_profile(name.strip())
            else:
                self.prefs.select(name)
            self.stop()
            self.model = self.map_path = None
            self.session = self.new_session()
            self.show(
                Result(f"Using {self.prefs.profile}. Start the camera when ready.")
            )
        except ERRORS as exc:
            self.error(exc)
        self.stateChanged.emit()

    @Slot(str, "QVariant")
    def edit(self, key, value):
        if (
            self.settings_error
            or self.practice
            or self.devices.testing
            or self.devices.dictating
        ):
            return
        try:
            # QML's Math.round still crosses the QVariant boundary as a double.
            if isinstance(value, float) and value.is_integer():
                value = int(value)
            was_on = "camera" in self.devices.active
            self.prefs.edit({key: value})
            if key.startswith(("appearance.", "feedback.", "notes.")):
                if key.startswith("feedback."):
                    self.playback.stop()
                self.stateChanged.emit()
                return
            self.cancel()
            previous = self.session.enabled
            hand_change = key in ("level", "controls.gestures")
            if key in (
                "desktop.camera",
                "desktop.frame_rate",
                "desktop.resolution",
            ) or (hand_change and self.prefs.router.level < 2):
                self.stop()
            if key in ("desktop.camera", "desktop.resolution", "desktop.framing"):
                self.model = self.map_path = None
            if key == "desktop.framing" and was_on:
                self.devices.reframe(value)
                self.proposal = self.images.preview = None
                self.report.clear()
                self.frame_times.clear()
                self.reason = ""
                self.enable_keys()
            if key.startswith("whistle.") or key in (
                "desktop.microphone",
                "desktop.whistle",
                "timing.command_pause_ms",
                "controls.triggers",
                "controls.rising",
                "controls.falling",
            ):
                self.devices.stop("mic")
            self.session = self.new_session()
            if hand_change:
                self.devices.update_hands(self.prefs.router)
            if key in (
                "desktop.show_marker",
                "desktop.smoothing_ms",
                "desktop.dwell_ms",
                "desktop.cues",
            ):
                self.session.enabled = previous
            if key in ("desktop.shortcuts", "desktop.modifiers"):
                self.enable_keys()
            self.use_map()
            if key == "level" and self.prefs.router.level < 2:
                self.show(
                    Result(
                        "Camera disabled. You can still use Notes and whistle practice."
                    )
                )
            elif was_on and "camera" not in self.devices.active:
                self.show(Result("Saved. Start the camera to apply your changes."))
            elif previous and not self.session.enabled:
                self.show(Result("Saved. Control switched back to Preview."))
        except ERRORS as exc:
            self.error(exc)
        self.refresh_live()
        self.stateChanged.emit()

    @Slot(str, str, str, result=bool)
    def alias(self, group, name, target):
        if self.settings_error or self.practice or self.devices.testing:
            return False
        try:
            key = f"vocabulary.{group}.{json.dumps(name.strip(), ensure_ascii=False)}"
            if not target:
                self.prefs.edit(removals=[key])
            else:
                self.prefs.edit({key: int(target) if group == "workspaces" else target})
            self.cancel()
            self.session = self.new_session()
            self.show(Result("Spoken shortcuts updated."))
            self.stateChanged.emit()
            return True
        except ERRORS as exc:
            self.error(exc)
            return False

    @Slot(QObject)
    def activateOverlay(self, window):
        if (
            not window
            or not window.isVisible()
            or not (self.guide or self.lens or self.practice)
        ):
            return
        if QGuiApplication.platformName() != "xcb":
            window.requestActivate()
            return
        try:
            self.overlay_focus.activate(window.winId())
        except ERRORS as exc:
            if self.guide:
                self.finish_setup()
            self.error(exc)

    @Slot(QObject)
    def mask(self, window):
        displays.overlay_mask(window)
