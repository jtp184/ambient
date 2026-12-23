"""Start, monitor and stop the local processes owned by one desktop window."""

from .. import models
from . import workers


class Devices:
    def __init__(self):
        self.root = models.directory()
        self.active = {}
        self.camera = self.mic = None
        self.mic_mode = ""
        self.mic_once = False
        self.pending_framing = None
        self.pending_hands = None
        self.hand_serial = 0
        self.hands = False
        self.level = 0.0
        self.inputs = []
        self.download = ""
        self.progress = ""
        self.scan()

    def scan(self):
        self.cameras = workers.cameras()
        self.models, self.problems = models.inventory(self.root)

    def start_camera(self, router):
        if router.level < 2:
            raise ValueError(
                "Choose Watching or higher in Settings to start the camera."
            )
        self.cameras = workers.cameras()
        workers.pick_camera(router.settings.desktop.camera, self.cameras)
        hands = self.wants_hands(router)
        self.start("camera", workers.camera, self.root, router.settings, hands)
        self.hand_serial = 0
        self.pending_hands = True if hands else None

    def wants_hands(self, router):
        return (
            router.level >= 3
            and router.settings.controls.gestures
            and self.models["hands"] == "ready"
        )

    def update_hands(self, router):
        """Use the current camera. Ignore hand events until the latest change lands."""
        desired = self.wants_hands(router)
        current = self.hands if self.pending_hands is None else self.pending_hands
        if "camera" in self.active and current != desired:
            self.hands = False
            self.pending_hands = desired
            self.hand_serial += 1
            self.send("camera", ("hands", self.hand_serial, desired))

    def reframe(self, framing):
        self.stop("mic")
        self.send("camera", ("framing", framing))
        self.pending_framing = framing
        self.camera = None  # Wait for the first frame in the new coordinate system.

    @property
    def testing(self):
        return self.mic_mode == "practice"

    @property
    def dictating(self):
        return self.mic_mode == "notes"

    def start_mic(self, settings, mode="voice", deadline=0):
        if "mic" in self.active:
            raise ValueError("Turn off the microphone before switching inputs.")
        once = mode == "once"
        if once:
            mode = "voice"
        if mode == "practice":
            if self.camera or "camera" in self.active or not deadline:
                raise ValueError("Stop the camera before whistle practice.")
        elif mode == "notes":
            if not deadline:
                raise ValueError("Dictation needs a time limit.")
        elif not self.camera:
            raise ValueError("Start your camera first.")
        if mode == "whistle" and not (
            settings.desktop.whistle and "whistle" in settings.controls.triggers
        ):
            raise ValueError("Enable whistles in Commands first.")
        self.start("mic", workers.mic, self.root, settings, mode, deadline)
        self.mic_mode = mode
        self.mic_once = once

    def start(self, channel, target, *args):
        if channel not in self.active:
            self.active[channel] = workers.Worker(target, *args)

    def fetch(self, group):
        if self.download:
            raise ValueError("Finish the current download first.")
        self.start("models", workers.fetch, self.root, group)
        self.download = group
        self.progress = "Connecting…"

    def send(self, channel, message):
        if worker := self.active.get(channel):
            worker.send(message)

    def stop(self, channel):
        if channel == "camera":
            self.stop("mic")
            self.camera = None
            self.pending_framing = None
            self.pending_hands = None
            self.hands = False
        if channel == "mic":
            self.mic = None
            self.mic_mode = ""
            self.mic_once = False
            self.level = 0.0
        if channel == "models":
            self.download = self.progress = ""
        if worker := self.active.pop(channel, None):
            worker.close()

    def close(self):
        for channel in list(self.active):
            self.stop(channel)

    def events(self):
        for channel, worker in list(self.active.items()):
            if self.active.get(channel) != worker:
                continue
            timeout = {
                "models": 90000,
                "camera": 2500 if self.camera and not self.pending_hands else 20000,
                "mic": 3000 if self.mic and not self.dictating else 20000,
            }.get(channel, 10000)
            try:
                for msg in worker.events(timeout):
                    kind, *data = msg
                    if kind == "camera":
                        if self.pending_framing and data[-1] != self.pending_framing:
                            continue
                        self.pending_framing = None
                        self.camera = tuple(data)
                    elif kind == "hands":
                        if data[0] != self.hand_serial:
                            continue
                        self.hands = data[1]
                        self.pending_hands = None
                    elif kind == "hand" and not self.hands:
                        continue
                    elif kind == "microphone":
                        self.mic = data[0]
                    elif kind == "inputs":
                        self.inputs = list(dict.fromkeys(data[0]))
                        self.stop(channel)
                    elif kind == "level":
                        self.level = data[0]
                    elif kind == "progress":
                        done, total = data
                        self.progress = f"{done / 1e6:.1f} MB" + (
                            f" of {total / 1e6:.1f} MB" if total else ""
                        )
                    elif kind == "installed":
                        self.stop(channel)
                        self.scan()
                    yield kind, data
                    if self.active.get(channel) != worker:
                        break
            except (RuntimeError, OSError) as exc:
                self.stop(channel)
                yield "failure", (channel, str(exc))

    def summary(self):
        active = self.camera[0] if self.camera else None
        return {
            "models": self.models,
            "modelProblems": self.problems,
            "directory": str(self.root),
            "cameras": self.cameras,
            "cameraName": next(
                (c["label"] for c in self.cameras if c["id"] == active), ""
            ),
            "microphones": self.inputs,
            "searching": "inputs" in self.active,
            "download": self.download,
            "progress": self.progress,
            "camera": "on"
            if self.camera
            else "starting"
            if "camera" in self.active
            else "off",
            "resolution": f"{self.camera[1]} × {self.camera[2]}" if self.camera else "",
            "hands": self.hands and bool(self.camera),
            "changingHands": self.pending_hands is not None,
            "mic": "on" if self.mic else "starting" if "mic" in self.active else "off",
            "micName": self.mic or "",
            "micMode": self.mic_mode,
            "oneCommand": self.mic_once,
        }
