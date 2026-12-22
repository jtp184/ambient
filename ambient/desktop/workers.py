"""Bounded local workers. Only a single process owns each capture device."""

import multiprocessing as mp
import os
import time
from contextlib import ExitStack
from pathlib import Path

from .. import models


def now_ms():
    return time.monotonic_ns() // 1_000_000


def cameras():
    """Read device hints without opening cameras. Prefer persistent V4L names."""
    ids = {p.resolve(): p for p in Path("/dev/v4l/by-id").glob("*")}
    devices = []
    for path in sorted(Path("/dev").glob("video[0-9]*")):
        if not path.is_char_device():
            continue
        root = Path("/sys/class/video4linux") / path.name
        try:
            name = (root / "name").read_text().strip()
        except OSError:
            name = "USB camera"
        devices.append(
            {
                "id": str(ids.get(path, path)),
                "label": f"{name} · {path.name}",
                "path": str(path),
            }
        )
    return devices


def pick_camera(preference, devices):
    for device in devices:
        if preference in ("auto", device["id"], device["path"]):
            return device
    if preference == "auto":
        raise ValueError("Connect your camera, then choose Start camera.")
    raise ValueError("Your saved camera is disconnected. Choose a camera in Settings.")


def require_models(root, name):
    if any(
        state != "ok" for state in models.verify(root, models.GROUPS[name]).values()
    ):
        raise ValueError(f"Check the {name} model in Settings before starting.")


def camera(pipe, root, settings, hands):
    from .eyes import face_reader

    options = settings.desktop
    device = pick_camera(options.camera, cameras())
    require_models(root, "gaze")
    if hands:
        require_models(root, "hands")
    import cv2

    cv2.setNumThreads(1)
    width, height = map(int, options.resolution.split("x"))
    with ExitStack() as stack:
        read_face = stack.enter_context(face_reader(root / "face.task"))
        if hands:
            import mediapipe as mp

            vision = mp.tasks.vision
            opts = vision.GestureRecognizerOptions(
                base_options=mp.tasks.BaseOptions(
                    model_asset_path=str(root / "gesture.task")
                ),
                num_hands=2,
            )
            recognizer = stack.enter_context(
                vision.GestureRecognizer.create_from_options(opts)
            )
        cap = cv2.VideoCapture(device["path"], cv2.CAP_V4L2)
        stack.callback(cap.release)
        if not cap.isOpened():
            raise ValueError(
                "Camera unavailable. Close other camera apps or select another input in Settings."
            )
        cap.set(cv2.CAP_PROP_BUFFERSIZE, 1)
        if width >= 1280:
            cap.set(cv2.CAP_PROP_FOURCC, cv2.VideoWriter_fourcc(*"MJPG"))
        cap.set(cv2.CAP_PROP_FRAME_WIDTH, width)
        cap.set(cv2.CAP_PROP_FRAME_HEIGHT, height)
        cap.set(cv2.CAP_PROP_FPS, options.frame_rate)
        stream_camera(
            pipe,
            cap,
            device,
            options.frame_rate,
            read_face,
            recognizer if hands else None,
        )


def stream_camera(pipe, cap, device, rate, read_face, recognizer=None):
    """Drop surplus frames before decoding. Send a mirror only during alignment."""
    import cv2

    preview = False
    next_frame = next_hand = next_image = 0
    shape = None
    while True:
        while pipe.poll():
            cmd = pipe.recv()
            if cmd == "stop":
                return
            preview = cmd == "preview"
        if not cap.grab():
            raise ValueError(
                "Camera stopped sending frames. Reconnect it and start again."
            )
        ms = now_ms()
        if ms < next_frame:
            continue
        next_frame = (
            max(ms, next_frame) + 1000 / rate
            if not next_frame
            else max(ms, next_frame + 1000 / rate)
        )
        ok, frame = cap.retrieve()
        if not ok:
            raise ValueError("Camera frame could not be read. Try a lower resolution.")
        if shape is None:
            shape = frame.shape
            pipe.send(("camera", device["id"], shape[1], shape[0]))
        if frame.shape != shape:
            raise ValueError("Camera resolution changed. Start the camera again.")
        rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        features, reason = read_face(rgb)
        picture = None
        if preview and ms >= next_image:
            next_image = ms + 100
            thumb = cv2.resize(
                rgb,
                (416, round(416 * shape[0] / shape[1])),
                interpolation=cv2.INTER_AREA,
            )
            picture = (thumb.shape[1], thumb.shape[0], cv2.flip(thumb, 1).tobytes())
        pipe.send(("frame", ms, features, reason, picture))
        if recognizer and ms >= next_hand:
            import mediapipe as mp

            next_hand = ms + 100
            result = recognizer.recognize(
                mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb)
            ).gestures
            pipe.send(("hand", ms, hand_label(result)))


def hand_label(gestures):
    if not gestures:
        return "None"
    if any(g and g[0].category_name == "Open_Palm" for g in gestures):
        return "Open_Palm"
    if len(gestures) != 1 or not gestures[0]:
        return "Unknown"
    top = gestures[0][0]
    return top.category_name if top.score >= 0.70 else "Unknown"


def microphones(pipe):
    import sounddevice as sd

    pipe.send(
        ("inputs", [d["name"] for d in sd.query_devices() if d["max_input_channels"]])
    )


def mic(pipe, root, settings, whistle):
    import numpy as np
    import sounddevice as sd

    from .speech import AudioFrames, SpeechInput, endpoint, recognizer

    require_models(root, "voice")
    cancel_contours = {
        direction
        for direction, meaning in (
            ("rise", settings.controls.rising),
            ("fall", settings.controls.falling),
        )
        if meaning == "cancel"
    }
    speech = SpeechInput(
        endpoint(root), recognizer(root), whistle, cancel_contours=cancel_contours
    )
    chosen = settings.desktop.microphone
    device = None
    if chosen != "default":
        matches = [
            i
            for i, d in enumerate(sd.query_devices())
            if d["max_input_channels"] and d["name"] == chosen
        ]
        if len(matches) != 1:
            raise ValueError("Choose a connected, unique microphone in Settings.")
        device = matches[0]
    try:
        info = sd.query_devices(device, "input")
        rate = int(info["default_samplerate"])
        frames = AudioFrames(rate)
        block = round(rate * 0.032)
        with sd.InputStream(
            device=device,
            channels=1,
            samplerate=rate,
            dtype="float32",
            blocksize=block,
            latency="low",
        ) as stream:
            pipe.send(("microphone", info["name"]))
            last_meter = 0
            while True:
                while pipe.poll():
                    cmd = pipe.recv()
                    if cmd == "stop":
                        return
                    frames.reset()
                    if cmd == "cancel":
                        speech.cancel()
                    else:
                        # Audio queued while idle belongs to the previous state.
                        queued = stream.read_available
                        if queued:
                            stream.read(queued)
                        speech.arm(*cmd)
                data, overflow = stream.read(block)
                stamp = now_ms()
                if overflow or stream.read_available > rate * 0.2:
                    # A slow decode may have ended the previous request already.
                    # Never cancel its confirmation or an unrelated new arm.
                    serial = speech.serial
                    speech.cancel()
                    frames.reset()
                    if serial is not None:
                        pipe.send(("gap", stamp, serial))
                    while stream.read_available >= block:
                        stream.read(block)
                    continue
                if stamp - last_meter >= 100:
                    rms = float(np.sqrt(np.mean(data**2)))
                    pipe.send(("level", min(1.0, rms * 12)))
                    last_meter = stamp
                if speech.serial is None and not whistle:
                    continue
                blocks = frames.push(data)
                for i, frame in enumerate(blocks):
                    ms = stamp - (len(blocks) - 1 - i) * 32
                    if result := speech.push(ms, frame):
                        pipe.send(result)
    except sd.PortAudioError as exc:
        raise ValueError(
            "Microphone unavailable. Check its permissions or choose another input."
        ) from exc


def fetch(pipe, root, group):
    last = 0

    def progress(done, total):
        nonlocal last
        if now_ms() - last >= 100:
            last = now_ms()
            pipe.send(("progress", done, total))
            if pipe.poll() and pipe.recv() == "stop":
                raise InterruptedError("Download cancelled")

    states = models.verify(root, models.GROUPS[group], fetch=True, progress=progress)
    if any(s != "ok" for s in states.values()):
        raise ValueError(
            f"Unexpected model in {root}. Move the mismatched file and retry."
        )
    pipe.send(("installed", group))


def run_worker(pipe, target, args):
    # Native libraries can write verbose device details. Keep them out of
    # the desktop session log and report actionable errors over the pipe.
    with open(os.devnull, "w") as sink:
        os.dup2(sink.fileno(), 2)
    try:
        target(pipe, *args)
    except (EOFError, BrokenPipeError):
        pass
    except (ValueError, OSError) as exc:
        pipe.send(("error", str(exc)))
    except ImportError as exc:
        pipe.send(("error", f"Missing {exc.name}. Reinstall ambient-local."))
    except Exception as exc:
        pipe.send(
            (
                "error",
                f"Could not start {target.__name__} ({type(exc).__name__}). Check Settings and try again.",
            )
        )
    finally:
        pipe.close()


class Worker:
    """A session-owned process. Stop and reap it even if native code blocks."""

    def __init__(self, target, *args):
        ctx = mp.get_context("spawn")
        self.pipe, child = ctx.Pipe()
        self.process = ctx.Process(
            target=run_worker, args=(child, target, args), daemon=True
        )
        self.process.start()
        child.close()
        self.last = now_ms()

    def send(self, cmd):
        self.pipe.send(cmd)

    def events(self, timeout=15000):
        for _ in range(32):
            if not self.pipe.poll():
                if not self.process.is_alive():
                    raise RuntimeError("Worker stopped. Start it again to reconnect.")
                if now_ms() - self.last > timeout:
                    raise TimeoutError(
                        "Device did not respond. Check the connection and try again."
                    )
                return
            try:
                msg = self.pipe.recv()
            except EOFError as exc:
                raise RuntimeError(
                    "Worker stopped. Check the device and try again."
                ) from exc
            if msg[0] == "error":
                raise RuntimeError(msg[1])
            self.last = now_ms()
            yield msg

    def close(self):
        try:
            self.send("stop")
        except (BrokenPipeError, OSError):
            pass
        self.pipe.close()
        self.process.join(0.2)
        if self.process.is_alive():
            self.process.kill()
            self.process.join()
        self.process.close()
