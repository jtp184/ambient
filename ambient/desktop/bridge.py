"""The Qt session boundary. The camera, microphone and action consent start off."""

import json
import shutil
from collections import deque
from dataclasses import asdict

from PySide6.QtCore import Property, QObject, QTimer, Signal, Slot
from PySide6.QtGui import QCursor, QGuiApplication, QKeySequence

from ..diagnostics import desktop_session, i3_available, version
from ..effects import EFFECTS, SENSITIVE, key_symbols
from ..intent import Vocabulary, application_key, normalize, phrase_key
from ..settings import CHOICES
from . import actuation, destinations, displays, launcher, workers
from .controls import KEYS, Shortcuts
from .devices import Devices
from .eyes import FACE_CHANGED
from .hands import HandControls
from .mapping import PAIR_SPACING, display_at
from .playback import Playback
from .practice import Practice
from .preferences import (
    Preferences,
    calibration_path,
    data_path,
    load_map,
    preview_map,
    preview_path,
    remember_map,
    store_map,
)
from .reticle import Reticle
from .session import Lens, Result, Session
from .tracking import Guide, Tracker
from .whistle_controls import WhistleControls
from .workers import now_ms
from .workspace import WorkspacePreview
from .x11 import OverlayFocus

ERRORS = (OSError, ValueError, TypeError, RuntimeError, KeyError)
WHISTLE_AGAIN = "Try again with a quiet pause. Wait for “Speak now”."
CAPTURE_MS = 150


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
        self._hands = HandControls(self)
        self.window = self.keys = None
        self.compact = False
        # People who finished onboarding on an earlier alpha can go straight
        # to Workspace. Setup can be reopened from Devices at any time.
        self.setup_pending = not any(
            (data_path() / name).exists()
            for name in ("setup-complete", "tour-complete")
        )
        self.overlay_focus = OverlayFocus()
        self.map_path = self.model = self.tracker = None
        self.load_preview()
        self.guide = self.proposal = self.lens = None
        self.captured_dot = None
        self.capture_until = 0
        self.guide_help_at = 0
        self.guide_help_text = ""
        self.guide_reminder = False
        self.calibration_mode = ""
        self.practice = self.practice_path = None
        self.rounds = {}
        self.aim = ""
        self.aim_until = self.whistle_after = 0
        self.mic_ready = None
        self.rehearsal_mic = False
        self.phrase_app = ""
        self.found_apps = []
        self.workspaces = self.read_workspaces()
        self.voice_test = {}
        self.voice_until = 0
        self.lens_until = self.ignore_until = 0
        self.mirror = self.capturing = False
        self._live = {}
        self.marker = {}
        self.marker_until = 0
        self.reticle = Reticle()
        self._message = {"kind": "", "text": ""}
        self.message_until = 0
        self.frame_times = deque(maxlen=30)
        self.reason = ""
        self.session = self.new_session()
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.pump)
        self.timer.start(100)
        self._playback = Playback(self)
        self._workspace = WorkspacePreview(self)
        self.refresh_live()
        app = QGuiApplication.instance()
        app.screenAdded.connect(self.screen_added)
        app.screenRemoved.connect(self.layout_changed)
        app.primaryScreenChanged.connect(self.refreshDestinations)
        for display in app.screens():
            display.geometryChanged.connect(self.layout_changed)

    @Property(QObject, constant=True)
    def workspace(self):
        return self._workspace

    @Property(QObject, constant=True)
    def hands(self):
        return self._hands

    @Property(QObject, constant=True)
    def whistles(self):
        return self._whistles

    @Property(QObject, constant=True)
    def playback(self):
        return self._playback

    @Property("QVariantMap", constant=True)
    def panelGeometry(self):
        return displays.panel_geometry(self.screens, self.i3)

    def new_session(self):
        session = Session(self.prefs, QCursor.setPos, self.own_windows)
        self.install_destinations(session)
        return session

    def read_workspaces(self):
        if self.i3:
            try:
                workspaces = actuation.i3("get_workspaces")
                if isinstance(workspaces, list):
                    return destinations.workspace_rows(workspaces)
            except ERRORS:
                pass
        return destinations.workspace_rows([])

    def display_aliases(self, session):
        primary = QGuiApplication.primaryScreen()
        return destinations.display_aliases(
            self.screens,
            session.outputs,
            primary.name() if primary else "",
            {
                s.name(): (s.manufacturer(), s.model())
                for s in QGuiApplication.screens()
            },
        )

    def install_destinations(self, session):
        self.display_names = self.display_aliases(session)
        detected = destinations.detected_commands(self.display_names, self.workspaces)
        router = session.router
        router.vocabulary = Vocabulary(
            router.centers, router.vocabulary.tables, detected=detected
        )

    @Slot()
    def refreshDestinations(self):
        was_available = self.i3
        if self.x11 and not self.i3:
            self.i3 = i3_available()
        rows = self.read_workspaces()
        if (
            was_available != self.i3
            or rows != self.workspaces
            or self.display_names != self.display_aliases(self.session)
        ):
            self.workspaces = rows
            self.install_destinations(self.session)
            self.stateChanged.emit()

    @Slot(result="QVariantList")
    def installedApps(self):
        return launcher.installed_apps()

    @Slot(int, int, result=str)
    def describeHotkey(self, key, modifiers):
        chord = QKeySequence(key | modifiers).toString(QKeySequence.PortableText)
        try:
            key_symbols(chord)
        except ValueError:
            self.show(Result("Enter the X11 key names for this shortcut.", "error"))
            return ""
        return chord

    @property
    def can_request(self):
        return bool(
            self.tracker
            and self.model
            and self.devices.camera
            and not (self.guide or self.proposal or self.practice or self.hands.testing)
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
    def beginSetup(self):
        if (
            self.settings_error
            or self.devices.camera
            or self.devices.mic
            or ("camera" in self.devices.active or "mic" in self.devices.active)
        ):
            return
        self.clear_message()
        self.playback.stop()
        self.selectPhraseApp("")
        self.setup_pending = True
        self.stateChanged.emit()

    @Slot()
    def finishSetup(self):
        self.setup_pending = False
        self.playback.stop()
        self.clear_message()
        try:
            data_path().mkdir(parents=True, mode=0o700, exist_ok=True)
            (data_path() / "setup-complete").touch(mode=0o600)
        except OSError:
            self.show(
                Result(
                    "Could not save setup progress. Setup will reopen next time.",
                    "error",
                )
            )
        self.stateChanged.emit()

    @Slot()
    def detectCameras(self):
        cameras = workers.cameras()
        if self.devices.cameras != cameras:
            self.devices.cameras = cameras
            self.load_preview()
            self.stateChanged.emit()

    def load_preview(self):
        self.idle_path, self.idle_map = preview_map(
            self.prefs, self.screens, self.devices.cameras
        ) or (None, None)

    @property
    def saved_path(self):
        if self.devices.camera:
            return self.map_path if self.model else None
        return self.idle_path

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
            self.load_preview()
            self.workspaces = self.read_workspaces()
            self.install_destinations(self.session)
            self.stateChanged.emit()
        except ERRORS as exc:
            self.error(exc)

    def accuracy(self):
        # An offline hint can supply scores but never authorize tracking.
        model = self.proposal or (self.model if self.devices.camera else self.idle_map)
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
                    "targets": model.targets.get(s.name, []),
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
            "pairs": check.pairs,
            "shifts": check.shifts,
            "landed": check.landed,
            "spacing": PAIR_SPACING,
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
        vocab = self.session.router.vocabulary
        editable = prefs.explicit.get("vocabulary", {})
        if self.phrase_app:
            editable = editable.get("applications", {}).get(self.phrase_app, {})
        apps = set(self.found_apps) | set(vocab.applications)
        if self.phrase_app:
            apps.add(self.phrase_app)
        model = self.proposal or self.model
        accuracy = self.accuracy()
        labels = self.session.labels
        return {
            **self.devices.summary(),
            "version": self.version,
            "setupPending": self.setup_pending and not self.settings_error,
            "path": str(prefs.path),
            "saved": prefs.saved is not None,
            "settingsError": self.settings_error,
            "profile": profile,
            "defaultProfile": prefs.config.default,
            "profiles": ["base", *prefs.config.profiles],
            "level": prefs.router.level,
            "options": asdict(options),
            "feedback": asdict(settings.feedback),
            "cues": asdict(settings.cues),
            "customCues": bool(prefs.cue_edits()),
            "appearance": asdict(settings.appearance),
            "compact": self.compact,
            "whistle": self.whistles.settings(),
            "timing": asdict(settings.timing),
            "triggers": list(settings.controls.triggers),
            "gestures": settings.controls.gestures,
            "hand": self.hands.settings(),
            "disabled": list(settings.controls.disabled_actions),
            "resolutions": list(CHOICES["resolution"]),
            "framings": list(CHOICES["framing"]),
            "modifiers": list(CHOICES["modifiers"]),
            "voiceTest": self.voice_test,
            "phraseApp": self.phrase_app,
            "phraseApps": sorted(apps),
            "phrases": vocab.for_app(self.phrase_app).entries(editable),
            "voiceTargets": list(
                dict.fromkeys(
                    [
                        *vocab.targets,
                        *EFFECTS,
                        *("workspace " + row["id"] for row in self.workspaces),
                    ]
                )
            ),
            "vocabulary": vocab.tables,
            "displayNames": self.display_names,
            "workspaces": self.workspaces,
            "explicit": editable,
            "shortcuts": shortcuts,
            "conflicts": self.keys.failed if self.keys else [],
            "keysAvailable": self.x11 and (not self.devices.camera or bool(self.keys)),
            "screens": [
                {**asdict(s), "label": labels.get(s.name, s.name)} for s in self.screens
            ],
            "layoutOK": prefs.matches(self.screens),
            "calibrated": self.model is not None,
            "savedMap": self.saved_path.stem if self.saved_path else "",
            "review": self.proposal is not None,
            "reviewMode": self.calibration_mode if self.proposal else "",
            "accuracy": accuracy,
            "idleAccuracy": []
            if self.devices.camera or "camera" in self.devices.active
            else accuracy,
            "rounds": self.rounds if self.map_path == self.practice_path else {},
            "basis": model.basis if model else "",
            "attention": self.attention,
            "canRequest": self.can_request,
            "canEnable": self.can_request and self.x11,
            "control": self.session.enabled,
            "rehearsing": self.session.rehearsing,
            "confirmActions": list(settings.controls.confirm_actions),
            "whistleConfirm": options.confirm_whistle
            or "whistle" in settings.controls.confirm_sources,
            "voiceConfirm": "hotkey"
            in self.session.router.settings.controls.confirm_sources,
            "customEffects": any(
                scope.enabled.get(key, True) and key in scope.commands
                for scope in (vocab, *vocab.applications.values())
                for key in scope.effects
            ),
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
        if self.captured_dot:
            return self.captured_dot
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
        pair = g.step.pair
        now = now_ms()
        trail = []
        if g.flight and now < g.flight.end:
            u, v = g.flight.at(now)
            trail = [list(g.flight.at(now - delta)) for delta in range(24, 169, 24)]
            pair = ()
        return {
            "active": True,
            "screen": screen.name,
            "x": u,
            "y": v,
            "trail": trail,
            "progress": g.progress,
            "status": g.status,
            "poseProgress": g.pose_progress,
            "manual": g.manual,
            "number": len(g.samples) + 1,
            "total": len(g.steps),
            "phase": g.phase,
            "cue": g.cue,
            "instruction": g.instruction,
            "pose": g.step.pose is not None,
            "neighbor": [2 * pair[0] - u, 2 * pair[1] - v] if pair else [],
            "paused": g.paused,
            "hint": "Follow the light" if trail and g.status != "lost" else g.hint,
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
        # All four ring views share these animated coordinates. Actions,
        # confirmation and dwell use only the tracker point.
        if not point:
            self.reticle.clear()
        if point:
            x, y = self.reticle.position(self.tracker, now_ms())
            holding = point.trusted and point.progress > 0
            display = display_at(self.screens, x, y)
            # Never draw a closed hold at a point still in transit.
            landed = (point.x - x) ** 2 + (point.y - y) ** 2 <= 16
            self.marker = {
                "status": "hold" if holding else "aim",
                "progress": min(point.progress, 1 if landed else 0.9) if holding else 0,
                "screen": display.name if display else "",
                "x": x,
                "y": y,
                "opacity": round(self.reticle.opacity, 2),
            }
        elif not self.tracker or self.capturing:
            self.marker = {}
        elif self.marker:
            if self.marker["status"] != "lost":
                self.marker = dict(self.marker, status="lost", progress=0, opacity=1)
                self.marker_until = now_ms() + 350
            elif now_ms() >= self.marker_until:
                self.marker = {}
        summary = {
            "marker": self.marker,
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
            "testSeconds": max(
                0,
                (max(self.whistles.deadline, self.voice_until) - now_ms() + 999)
                // 1000,
            ),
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
            "sensitive": bool(pending and pending[1]["action"] in SENSITIVE),
            "onTarget": session.on_target(now_ms()),
            "prompt": prompt,
            "canGesture": self.devices.hands and session.gesture_allowed,
            "canWhistle": session.can_confirm("whistle"),
            "handReady": session.hand.neutral,
            "handProgress": session.hand.progress
            if session.bindings.get(session.hand.label) == "confirm"
            else 0.0,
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
        if result.kind == "confirm":
            # Drop a partial whistle and any held hand before accepting a response.
            self.session.hand.reset()
            if self.devices.mic and not self.devices.mic_once:
                self.stop_speech()
        text = result.message
        if result.response and result.action != "reply":
            text += " · " + result.response
        self._message = {"kind": result.kind, "text": text}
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
        self.whistles.settle("cancel")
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
            or pending[1]["action"] not in ("type", "scroll", "hotkey")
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
        self.playback.close()
        self.voice_test = {}
        self.voice_until = 0
        self.whistles.reset()
        self.hands.testing = False
        self.hands.reset()
        self.enable_keys()
        self.close_lens()
        self.session.clear()
        self.tracker = self.guide = self.proposal = self.practice = None
        self.captured_dot = None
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
        self.reticle.clear()
        self.marker = {}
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
        mode = "hand-camera" if self.hands.on_page else "preview"
        self.devices.send("camera", mode if self.mirror else "hide")
        self.refresh_live()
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
        self.calibration_mode = "calibrate" if mode == "detailed" else mode
        self.tracker = self.proposal = None
        self.guide = Guide(
            self.screens,
            now_ms(),
            previous=self.model if mode in ("recenter", "check") else None,
            check_only=mode == "check",
        )
        self.playback.guide_start()
        self.instruct()
        self.guideChanged.emit()

    def instruct(self, repeat=False):
        self.playback.stop_guide()
        self.guide_help_at = 0
        self.guide_help_text = ""
        self.guide_reminder = False
        if self.guide and not self.captured_dot:
            self.playback.guide_prompt(self.guide.prompt(repeat))

    def guide_help(self, now):
        """Read the current correction once it settles, without queuing old advice."""
        g = self.guide
        if not g or self.captured_dot or g.paused:
            return
        if g.status == "lost":
            hint, delay = "Keep both eyes in view.", 1800
        elif g.step.pose and g.status in ("adjust", "moving"):
            hint, delay = g.hint + ".", 300
        else:
            self.guide_help_text = ""
            return
        if hint != self.guide_help_text:
            self.guide_help_text = hint
            self.guide_help_at = now + delay
            self.guide_reminder = False
        if now < self.guide_help_at or self.playback.busy:
            return
        if self.guide_reminder and g.status == "adjust":
            hint += " Press Enter to use this pose, or Space to skip."
        self.playback.guide_prompt(hint)
        self.guide_reminder = True
        self.guide_help_at = now + 8000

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
        self.playback.stop_guide()
        self.captured_dot = None
        self.guide = None
        self.guideChanged.emit()
        if not self.proposal:
            self.use_map()
        self.navigate.emit("Calibration")
        self.stateChanged.emit()

    def advance_guide(self, now):
        if self.captured_dot and now >= self.capture_until:
            if self.playback.kind == "guide-tap" and now < self.capture_until + 450:
                return
            self.captured_dot = None
            if self.guide.result:
                self.proposal = self.guide.result
                self.finish_setup()
                self.playback.guide_prompt("Calibration complete. Review the results.")
            else:
                # Give the next dot time to appear even after a slow fit or
                # a queue of frames belonging to the previous target.
                self.guide.reveal(now)
                self.instruct()
                self.guideChanged.emit()
        elif (
            self.guide
            and not self.captured_dot
            and self.guide.flight
            and now <= self.guide.flight.end + 175
        ):
            # Follow the presentation clock, independent of camera cadence.
            self.guideChanged.emit()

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
        self.reticle.clear()
        self.marker = {}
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
        self.refreshDestinations()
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
        self.whistles.hint = {}
        meaning = session.whistle_meaning(pattern)
        if meaning == "ignore":
            return
        try:
            outcome = self.run_whistle(stamp, pattern, meaning, retry)
        except ERRORS:
            self.whistles.heard(pattern, meaning, kind="error")
            raise
        if isinstance(outcome, Result):
            self.whistles.heard(pattern, meaning, kind=outcome.kind)
        elif outcome:
            self.whistles.heard(pattern, meaning, outcome)

    def run_whistle(self, stamp, pattern, meaning, retry):
        session = self.session
        busy = self.aim or session.armed or session.pending or session.router.speech
        if retry:
            if not busy and meaning == "arm" and self.devices.mic_mode == "voice":
                self.show(Result(WHISTLE_AGAIN))
                return "Try a quieter pause"
            return None
        if meaning == "mic_off":
            self.operate("mic-off")
            return None
        if meaning in ("preview", "stop"):
            self.operate(meaning)
            return "Switched to Preview" if meaning == "preview" else None
        if meaning == "cancel":
            if busy or self.lens:
                self.cancel()
                self.show(Result("Cancelled by whistle", "cancel"))
                return "Request cancelled"
            return "Nothing to cancel"
        if meaning == "confirm":
            if not session.pending:
                return "Nothing to confirm"
            if not session.can_confirm("whistle"):
                return "Whistle approval is off for this action"
            if stamp <= session.pending[0] - session.router.settings.timing.confirm_ms:
                return "Wait for the confirmation request"
            return self.operate("confirm")
        if busy:
            return "Another request is in progress"
        if meaning == "arm":
            if self.devices.mic_mode == "voice":
                self.arm("whistle", after_melody=pattern not in ("rise", "fall"))
                return "Voice activated"
            self.show(Result("Voice is off. Start voice to speak a command."))
            return "Voice is off"
        if meaning == "lens":
            self.zoom(at=stamp)
            return "Lens requested"
        if meaning == "toggle":
            if not self.lens and (self.compact or self.window.property("canHide")):
                self.operate("toggle")
                return "Panel hidden" if self.compact else "Panel shown"
            return "Panel unavailable"
        result = session.melody(now_ms(), stamp, pattern, lens=bool(self.lens))
        if result:
            if result.kind != "confirm":
                self.close_lens()
            self.show(result)
        return result

    def frame(self, ms, features, reason, picture):
        if (
            not self.devices.camera
            or self.hands.testing
            or now_ms() - ms > self.prefs.router.settings.gaze.stale_ms
        ):
            return
        self.frame_times.append(ms)
        self.reason = reason or "Both eyes in view"
        if reason == FACE_CHANGED:
            # A new subject must earn a new hold, including hand approval.
            self.session.history.clear()
            self.session.hand.reset()
            if self.aim or self.session.pending or self.session.armed or self.lens:
                self.cancel()
        if self.mirror and picture:
            self.images.mirror(*picture)
        if self.guide:
            if self.captured_dot:
                return
            current = self.guideState
            try:
                self.guide.push(
                    ms, features, reason, allow_capture=self.playback.kind != "guide"
                )
            except (ValueError, ArithmeticError) as exc:
                self.finish_setup()
                self.error(exc)
                return
            if len(self.guide.samples) == current["number"]:
                # Guide advances on capture. Present the completed hold at
                # its original location, including the very last check.
                self.captured_dot = dict(
                    current, progress=1.0, status="hold", hint="Captured"
                )
                self.capture_until = now_ms() + CAPTURE_MS
                self.playback.guide_tap()
            elif len(self.guide.samples) < current["number"] - 1:
                self.playback.guide_prompt("Keep your head still. Repeat this pair.")
            self.guideChanged.emit()
        elif self.tracker and ms >= self.ignore_until and not self.capturing:
            point = self.tracker.push(ms, features, reason)
            if not point:
                self.reticle.clear()
            self.session.observe(ms, self.lens.project(point) if self.lens else point)

    @Slot()
    def clearVoiceTest(self):
        if self.devices.mic_mode == "voice-test":
            self.finish_test()
        if self.voice_test:
            self.voice_test = {}
            self.stateChanged.emit()

    @Slot()
    def testVoice(self):
        if self.settings_error or self.guide or self.practice or self.devices.testing:
            return
        if self.proposal:
            self.show(Result("Save or discard your gaze calibration first.", "error"))
            return
        self.stop()
        self.clear_message()
        try:
            self.devices.start_mic(self.prefs.router.settings, "voice-test")
            self.timer.setInterval(32)
            self.stateChanged.emit()
        except ERRORS as exc:
            self.error(exc)

    def finish_test(self, *, keep_result=False):
        if self.devices.mic_mode == "voice-test":
            if not keep_result:
                self.voice_test = {}
            self.devices.stop("mic")
            self.voice_until = 0
            self.timer.setInterval(100)
            self.stateChanged.emit()
            self.refresh_live()
        else:
            self.whistles.finish()

    def test_event(self, kind, data):
        # Serial zero belongs exclusively to this isolated microphone worker.
        if kind == "microphone":
            self.voice_until = now_ms() + 8000
            self.devices.send("mic", (0, self.voice_until))
        elif kind == "armed":
            self.voice_test = {"prompt": "Speak now"}
        elif kind == "onset":
            self.voice_test = {"prompt": "Listening… Pause to finish."}
        elif kind == "final":
            text = data[2]
            vocab = self.session.router.vocabulary.for_app(self.phrase_app)
            entry = next(
                (e for e in vocab.entries() if e["phrase"] == phrase_key(text)), None
            )
            if entry and vocab.resolve(text):
                entry.pop("value", None)
                self.voice_test = dict(entry, heard=text)
            else:
                self.voice_test = {
                    "heard": text,
                    "prompt": "Phrase disabled"
                    if entry and not entry["enabled"]
                    else "No matching phrase",
                }
            self.finish_test(keep_result=True)
            return
        elif kind in ("gap", "timeout", "overrun", "early"):
            self.voice_test = {
                "prompt": "Try again. Say one short phrase after Speak now."
            }
            self.finish_test(keep_result=True)
            return
        else:
            return
        self.stateChanged.emit()

    def handle(self, kind, data):
        if kind == "workspace":
            self.workspace.picture(now_ms(), *data)
            return
        if kind == "spectrum":
            self.workspace.spectrum(now_ms(), *data)
            return
        if self.devices.mic_mode == "voice-test" and kind in (
            "microphone",
            "armed",
            "onset",
            "final",
            "gap",
            "timeout",
            "overrun",
            "early",
        ):
            self.test_event(kind, data)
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
            self.idle_path, self.idle_map = self.map_path, self.model
            if self.model:
                remember_map(self.prefs, self.screens, self.map_path)
            self.use_map()
            if self.hands.testing:
                self.hands.sync_preview()
            elif self.hands.on_page:
                self.set_mirror(True)
            elif not self.model and not self.workspace.visible:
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
                self.voice_until = 0
                self.voice_test = {}
                self.cancel()
                if self.whistles.deadline:
                    self.finish_test()
            self.show(Result(reason, "error"))
        elif kind == "installed":
            self.show(Result(f"{data[0].capitalize()} model ready"))
        elif kind == "whistle_test":
            if self.devices.mic_mode == "practice":
                self.whistles.update(data[0])
            return
        elif kind == "whistle_end":
            if self.devices.mic_mode == "practice":
                self.finish_test()
            return
        elif kind == "microphone":
            if self.devices.testing:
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
                if self.hands.testing:
                    self.hands.practice(False)
                self.show(Result(data[2], "error"))
        elif kind == "hand":
            self.hands.observe(now_ms(), *data)
            return
        elif kind == "whistle_progress":
            self.whistles.progress(*data)
            return
        elif kind == "whistle_unassigned":
            stamp, pattern = data
            if self.accepts_whistles(stamp):
                self.whistles.heard(pattern, "", "No matching command")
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
            self.workspace.expire(now)
            self.hands.expire(now)
            self.whistles.tick(now)
            if self.voice_until and now >= self.voice_until:
                self.test_event("timeout", ())
            if self.tracker:
                self.tracker.expire(now)
            self.advance_guide(now)
            if self.guide and self.guide.expire(now):
                self.guideChanged.emit()
            self.guide_help(now)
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
        if compact and (
            self.setup_pending
            or self.guide
            or self.practice
            or self.devices.testing
            or self.hands.testing
        ):
            raise ValueError("Finish practice or calibration before hiding Ambient.")
        # Hiding or restoring the panel can change which window is under gaze.
        self.cancel()
        self.clear_message()
        if self.mirror:
            self.set_mirror(False)
        self.reset_gaze()
        self.compact = compact
        self.refresh_live()
        self.stateChanged.emit()

    def operate(self, action):
        result = None
        self.playback.arm_after = False
        if action == "mic-off":
            if self.devices.testing:
                self.finish_test()
            elif self.devices.mic or "mic" in self.devices.active:
                self.cancel()
                self.devices.stop("mic")
                self.whistles.clear_match()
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
        if self.hands.testing and action not in (
            "camera",
            "stop",
            "show",
            "refresh",
            "dismiss",
            "get-hands",
            "get-gaze",
            "cancel-download",
            "inputs",
        ):
            if action in ("cancel", "preview"):
                self.hands.practice(False)
            return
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
        # A command button selects the verb. Sample gaze only after the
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
                self.finish_test()
            elif action == "dismiss":
                self.clear_message()
            return
        elif action == "cancel":
            playing = self.playback.busy or bool(self.guide)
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
        elif self.guide:
            if (
                self.captured_dot
                and action != "back"
                and (action != "pause-guide" or self.guide.result)
            ):
                return
            if action == "pause-guide":
                self.captured_dot = None
                self.guide.toggle_pause(now_ms())
            elif action == "back" and not self.guide.paused:
                self.captured_dot = None
                self.guide.back(now_ms())
            elif action == "skip" and not self.guide.paused:
                self.guide.skip_poses(now_ms())
            elif action == "confirm-pose":
                self.guide.confirm_pose(now_ms())
            else:
                return
            if action == "confirm-pose":
                self.playback.stop_guide()
                if self.guide.manual:
                    self.playback.guide_prompt("Look at the dot and hold still.")
            else:
                self.instruct(repeat=True)
            self.guideChanged.emit()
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
            self.playback.stop_guide()
            store_map(self.map_path, self.proposal)
            remember_map(self.prefs, self.screens, self.map_path)
            self.model, self.proposal = self.proposal, None
            self.idle_path, self.idle_map = self.map_path, self.model
            self.use_map()
            self.show(Result("Calibration saved for this camera and layout."))
            self.navigate.emit("Workspace")
        elif action == "discard":
            self.playback.stop_guide()
            self.proposal = None
            self.use_map()
        elif action == "forget" and not self.proposal:
            if not self.devices.camera and "camera" in self.devices.active:
                return
            path = self.saved_path
            if not path:
                return
            self.cancel()
            self.devices.stop("mic")
            self.session.clear()
            path.unlink(missing_ok=True)
            self.rounds.clear()
            self.idle_path = None
            self.idle_map = self.model = self.proposal = self.tracker = None
            try:
                preview_path(self.prefs, self.screens).unlink(missing_ok=True)
            except OSError:
                pass  # The hint alone cannot restore a deleted map.
            self.show(Result("Saved calibration removed."))
        elif action in ("rehearse", "control", "preview"):
            self.cancel()
            # Leave an existing continuous input alone. An input started
            # for this rehearsal should end with it, even during startup.
            if self.session.rehearsing and self.rehearsal_mic:
                self.devices.stop("mic")
            self.rehearsal_mic = False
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
            result = self.session.confirm(now_ms())
            self.whistles.settle(result.kind)
            self.show(result)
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
        elif action in (
            "get-gaze",
            "get-voice",
            "get-hands",
            "get-speech",
        ):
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
            self.load_preview()
            self.session = self.new_session()
            self.show(Result("Settings reloaded. Start the camera when ready."))
        elif action == "copy-path":
            QGuiApplication.clipboard().setText(str(self.prefs.path))
            self.show(Result("Configuration path copied."))
        else:
            raise ValueError("That action is currently unavailable.")
        self.stateChanged.emit()
        self.refresh_live()
        return result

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
        self.rehearsal_mic = self.session.rehearsing

    def control(self, action):
        try:
            if action != "status":
                self.operate(action)
        except ERRORS as exc:
            # A camera can disappear between opening Hands and pressing
            # Preview. A synchronous startup failure has no worker to stop.
            if (
                action == "camera"
                and self.hands.testing
                and "camera" not in self.devices.active
            ):
                self.hands.practice(False)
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
            self.phrase_app = ""
            self.stop()
            self.model = self.map_path = None
            self.load_preview()
            self.session = self.new_session()
            self.show(
                Result(f"Using {self.prefs.profile}. Start the camera when ready.")
            )
        except ERRORS as exc:
            self.error(exc)
        self.stateChanged.emit()

    @Slot(str, int, int)
    def moveDock(self, name, x, y):
        if self.settings_error or not self.compact:
            return
        screen = next((s for s in self.screens if s.name == name), None)
        if not screen:
            return
        try:
            self.prefs.edit(
                {
                    "appearance.dock_screen": name,
                    "appearance.dock_position": "free",
                    "appearance.dock_x": max(0, min(x, screen.width - 1)),
                    "appearance.dock_y": max(0, min(y, screen.height - 1)),
                }
            )
            self.stateChanged.emit()
        except ERRORS as exc:
            self.show(Result(str(exc), "error"))

    @Slot()
    def resetCues(self):
        if self.settings_error or self.practice or self.devices.testing or self.guide:
            return
        try:
            if edits := self.prefs.cue_edits():
                self.prefs.edit(removals=edits)
                self.playback.cues_changed()
                self.stateChanged.emit()
        except ERRORS as exc:
            self.show(Result(str(exc), "error"))

    @Slot(str, "QVariant")
    def edit(self, key, value):
        if self.settings_error or self.practice or self.devices.testing:
            return
        try:
            # QML's Math.round still crosses the QVariant boundary as a double.
            if isinstance(value, float) and value.is_integer():
                value = int(value)
            was_on = "camera" in self.devices.active
            self.prefs.edit({key: value})
            if (
                key.startswith(("appearance.", "feedback.", "cues."))
                or key == "desktop.cues"
            ):
                if key == "feedback.calibration_audio":
                    if self.guide:
                        self.instruct(repeat=True)
                    elif not value:
                        self.playback.stop_guide()
                elif key.startswith("feedback."):
                    self.playback.stop()
                elif key.startswith("cues.") or key == "desktop.cues":
                    self.playback.cues_changed()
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
                self.load_preview()
            if key == "desktop.framing" and was_on:
                self.devices.reframe(value)
                self.proposal = self.images.preview = None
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
                self.whistles.clear()
            self.session = self.new_session()
            if hand_change:
                self.devices.update_hands(self.prefs.router)
            if key in (
                "desktop.show_marker",
                "desktop.smoothing_ms",
                "desktop.dwell_ms",
            ):
                self.session.enabled = previous
            if key in ("desktop.shortcuts", "desktop.modifiers"):
                self.enable_keys()
            self.use_map()
            if key == "level" and self.prefs.router.level < 2:
                self.show(
                    Result(
                        "Camera disabled. You can still practice voice and whistles."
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

    @Slot()
    def scanApps(self):
        try:
            self.found_apps = actuation.open_applications(self.own_windows())
            if not self.found_apps:
                self.show(Result("Open an app in i3, then refresh the list."))
            self.stateChanged.emit()
        except ERRORS as exc:
            self.error(exc)

    @Slot(str, result=bool)
    def selectPhraseApp(self, name):
        if self.devices.testing:
            return False
        app = application_key(name)
        if name and not app:
            self.show(
                Result("Enter an application class, up to 128 characters.", "error")
            )
            return False
        self.phrase_app = app
        self.voice_test = {}
        self.stateChanged.emit()
        return True

    @property
    def phrase_path(self):
        if self.phrase_app:
            return "vocabulary.applications." + json.dumps(
                self.phrase_app, ensure_ascii=False
            )
        return "vocabulary"

    @Slot(str, result=str)
    def phraseKey(self, words):
        return normalize(words)

    @Slot(str, str, str, str, result=bool)
    @Slot(str, str, str, str, str, result=bool)
    def phrase(self, name, target, response, original, value=""):
        vocab = self.session.router.vocabulary.for_app(self.phrase_app)
        key = normalize(name)
        if original and original not in vocab.commands:
            self.show(Result("Reopen the phrase before editing it.", "error"))
            return False
        if original == "type" and key != original:
            self.show(Result("Type is reserved for dictation.", "error"))
            return False
        creating = key != original
        if not key or not name.isprintable() or creating and key in vocab.commands:
            self.show(Result("Enter a new, distinct phrase.", "error"))
            return False
        quoted = json.dumps(key, ensure_ascii=False)
        group = "phrases" if creating else "actions"
        edits = {
            f"{self.phrase_path}.{group}.{quoted}": [target, value]
            if target in EFFECTS
            else target,
            f"{self.phrase_path}.responses.{quoted}": response.strip(),
        }
        if creating and original:
            # Leave the old words available to re-enable. Write both changes
            # together so a rejected replacement never disables the original.
            old = json.dumps(original, ensure_ascii=False)
            edits[f"{self.phrase_path}.enabled.{old}"] = False
            edits[f"{self.phrase_path}.enabled.{quoted}"] = vocab.enabled.get(
                original, True
            )
        return self.save_commands(edits)

    @Slot(str, bool)
    def enablePhrase(self, name, enabled):
        self.enablePhrases([name], enabled)

    @Slot("QStringList", bool)
    def enablePhrases(self, names, enabled):
        vocab = self.session.router.vocabulary.for_app(self.phrase_app)
        edits = {
            f"{self.phrase_path}.enabled."
            + json.dumps(name, ensure_ascii=False): enabled
            for name in names
            if name in vocab.commands and vocab.enabled.get(name, True) != enabled
        }
        if edits:
            self.save_commands(edits)

    def phrase_overrides(self, name):
        explicit = self.state["explicit"]
        quoted = json.dumps(normalize(name), ensure_ascii=False)
        return [
            f"{self.phrase_path}.{table}.{quoted}"
            for table in ("enabled", "responses", "actions")
            if normalize(name) in explicit.get(table, {})
        ]

    @Slot(str)
    def resetPhrase(self, name):
        if removals := self.phrase_overrides(name):
            self.save_commands({}, removals)

    @Slot(str, str, str, result=bool)
    def alias(self, group, name, target):
        if group not in ("outputs", "workspaces", "phrases"):
            return False
        if self.phrase_app and group != "phrases":
            return False
        key = (
            f"{self.phrase_path}.{group}.{json.dumps(name.strip(), ensure_ascii=False)}"
        )
        if not target:
            removals = [key]
            if group == "phrases":
                removals.extend(self.phrase_overrides(name))
            return self.save_commands({}, removals)
        if group == "workspaces":
            if target not in (row["id"] for row in self.workspaces):
                return False
            if target.isdecimal():
                target = int(target)
        return self.save_commands({key: target})

    def save_commands(self, edits, removals=()):
        if self.settings_error or self.practice or self.guide or self.devices.testing:
            return False
        try:
            self.prefs.edit(edits, removals)
            self.cancel()
            self.session = self.new_session()
            self.refresh_live()
            self.show(Result("Commands updated."))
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
