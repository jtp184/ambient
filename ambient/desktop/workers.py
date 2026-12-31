"""Bounded local workers. Only a single process owns each capture device."""

import math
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
    ids = {}
    for group in ("by-id", "by-path"):
        for alias in sorted((Path("/dev/v4l") / group).glob("*")):
            ids.setdefault(alias.resolve(), alias)
    devices = []
    for path in sorted(Path("/dev").glob("video[0-9]*")):
        if not path.name[5:].isdecimal() or not path.is_char_device():
            continue
        root = Path("/sys/class/video4linux") / path.name
        try:
            name = (root / "name").read_text().strip()
        except OSError:
            name = "USB camera"
        try:
            index = int((root / "index").read_text())
        except (OSError, ValueError):
            index = 0
        devices.append(
            {
                "id": str(ids.get(path, path)),
                "label": f"{name} · {path.name}",
                "path": str(path),
                "index": index,
            }
        )
    # UVC devices often expose a second node carrying only metadata.
    return sorted(devices, key=lambda d: (d["index"], int(Path(d["path"]).name[5:])))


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


def open_camera(options):
    import cv2

    devices = cameras()
    selected = pick_camera(options.camera, devices)
    width, height = map(int, options.resolution.split("x"))
    for device in devices if options.camera == "auto" else [selected]:
        cap = None
        try:
            cap = cv2.VideoCapture(device["path"], cv2.CAP_V4L2)
            if cap.isOpened():
                cap.set(cv2.CAP_PROP_BUFFERSIZE, 1)
                if width >= 1280:
                    cap.set(cv2.CAP_PROP_FOURCC, cv2.VideoWriter_fourcc(*"MJPG"))
                cap.set(cv2.CAP_PROP_FRAME_WIDTH, width)
                cap.set(cv2.CAP_PROP_FRAME_HEIGHT, height)
                cap.set(cv2.CAP_PROP_FPS, options.frame_rate)
                # A metadata-only or unsupported video node may open and
                # even allow a grab. Require an actual color image.
                ok, frame = cap.read()
                if ok and frame is not None and frame.ndim == 3 and frame.shape[2] == 3:
                    return cap, device
        except cv2.error:
            pass
        if cap is not None:
            cap.release()
    raise ValueError(
        "Camera unavailable. Close other camera apps or choose another input in Settings."
    )


def hand_reader(root):
    import mediapipe as mp

    require_models(root, "hands")
    vision = mp.tasks.vision
    opts = vision.GestureRecognizerOptions(
        base_options=mp.tasks.BaseOptions(model_asset_path=str(root / "gesture.task")),
        running_mode=vision.RunningMode.VIDEO,
        # Rank candidates before reducing them to one foreground pair.
        num_hands=4,
        # Keep following a smaller hand when its tracking region shifts.
        # Re-detecting it too often can report the same hand twice.
        min_tracking_confidence=0.30,
    )
    return vision.GestureRecognizer.create_from_options(opts)


def camera(pipe, root, settings, hands):
    from .eyes import face_reader

    options = settings.desktop
    require_models(root, "gaze")
    import cv2

    cv2.setNumThreads(1)
    with ExitStack() as stack:
        read_face = stack.enter_context(face_reader(root / "face.task"))
        hand_model = stack.enter_context(ExitStack())

        def configure_hands(serial, enabled):
            hand_model.close()
            recognizer = None
            problem = ""
            if enabled:
                try:
                    recognizer = hand_model.enter_context(hand_reader(root))
                except (ValueError, OSError, RuntimeError, ImportError):
                    problem = (
                        "Hands unavailable. Check the hand model in Settings → Devices."
                    )
            pipe.send(("hands", serial, recognizer is not None, problem))
            return recognizer

        cap, device = open_camera(options)
        stack.callback(cap.release)
        stream_camera(
            pipe,
            cap,
            device,
            options.frame_rate,
            read_face,
            configure_hands(0, True) if hands else None,
            options.framing,
            configure_hands=configure_hands,
        )


def camera_view(frame, framing):
    """Crop before face detection so a distant face fills more of its input.

    Preserve native pixels for eye measurements and show the exact same
    field of view in the mirror. Never interpolate a digitally enlarged eye.
    """
    if framing == "wide":
        return frame
    h, w = frame.shape[:2]
    side = min(w, h)
    if framing == "close":
        side = round(side * 0.70)
    left, top = (w - side) // 2, (h - side) // 2
    return frame[top : top + side, left : left + side]


def eye_centers(features, width, height):
    """Recover both eye centers in the unmirrored face detector view."""
    u, v, distance, roll = features[4:8]
    angle = math.radians(roll)
    dx = math.cos(angle) * distance * width / 2
    dy = math.sin(angle) * distance * width / 2
    return [(width * u - dx, height * v - dy), (width * u + dx, height * v + dy)]


def mirror_frame(rgb, features):
    """Mark only the two detected eye locations on the alignment thumbnail."""
    import cv2

    scale = 416 / max(rgb.shape[:2])
    thumb = cv2.resize(rgb, None, fx=scale, fy=scale, interpolation=cv2.INTER_AREA)
    height, width = thumb.shape[:2]
    if features:
        span, roll = features[6] * width, features[7]
        for u, v in eye_centers(features, width, height):
            x, y = round(u), round(v)
            axes = (max(10, round(0.38 * span)), max(8, round(0.26 * span)))
            for start in (-50, 130):
                for color, stroke in (((12, 28, 24), 4), ((155, 241, 207), 2)):
                    cv2.ellipse(
                        thumb,
                        (x, y),
                        axes,
                        roll,
                        start,
                        start + 100,
                        color,
                        stroke,
                        cv2.LINE_AA,
                    )
    return width, height, cv2.flip(thumb, 1).tobytes()


def hand_frame(rgb):
    """Bound a clean, full-frame mirror without changing its aspect ratio."""
    import cv2

    scale = 768 / max(rgb.shape[:2])
    if scale < 1:
        rgb = cv2.resize(rgb, None, fx=scale, fy=scale, interpolation=cv2.INTER_LINEAR)
    height, width = rgb.shape[:2]
    return width, height, cv2.flip(rgb, 1).tobytes()


def workspace_eyes(full, view, features):
    """Undo the detector crop before mirroring the two eye markers."""
    if not features:
        return []
    h, w = full.shape[:2]
    ch, cw = view.shape[:2]
    left, top = (w - cw) // 2, (h - ch) // 2
    return [
        [(w - left - x) / w, (top + y) / h] for x, y in eye_centers(features, cw, ch)
    ]


def stream_camera(
    pipe,
    cap,
    device,
    rate,
    read_face,
    recognizer=None,
    framing="wide",
    *,
    configure_hands=None,
):
    """Drop surplus frames before decoding. Only explicit previews receive pixels."""
    import cv2

    preview = False
    hand_preview = 0
    workspace = 0
    next_frame = next_image = 0
    shape = None
    announce = True
    while True:
        while pipe.poll():
            cmd = pipe.recv()
            if cmd == "stop":
                return
            if isinstance(cmd, tuple) and cmd[0] == "framing":
                framing = cmd[1]
                announce = True
            elif isinstance(cmd, tuple) and cmd[0] == "hands" and configure_hands:
                recognizer = configure_hands(*cmd[1:])
            elif isinstance(cmd, tuple) and cmd[0] == "hand-preview":
                hand_preview = cmd[1]
                preview = False
            elif isinstance(cmd, tuple) and cmd[0] == "workspace":
                workspace = cmd[1]
            else:
                preview = cmd if cmd in ("preview", "hand-camera") else False
                hand_preview = 0
        if not cap.grab():
            raise ValueError(
                "Camera stopped sending frames. Reconnect it and start again."
            )
        ms = now_ms()
        if ms < next_frame:
            continue
        # VIDEO mode requires strictly increasing timestamps, even after a stall.
        next_frame = max(ms + 1, (next_frame or ms) + 1000 / rate)
        ok, frame = cap.retrieve()
        if not ok:
            raise ValueError("Camera frame could not be read. Try a lower resolution.")
        if shape is None:
            shape = frame.shape
        if frame.shape != shape:
            raise ValueError("Camera resolution changed. Start the camera again.")
        if announce:
            pipe.send(("camera", device["id"], shape[1], shape[0], framing))
            announce = False
        # Gaze and desktop commands are suspended in the hand mirror. Spend
        # that frame budget on the full view and send one synchronized sample.
        full = None
        hands = []
        if not (hand_preview and recognizer):
            view = camera_view(frame, framing)
            rgb = cv2.cvtColor(view, cv2.COLOR_BGR2RGB)
            if view is frame:
                full = rgb
            features, reason = read_face(rgb)
            picture = None
            if preview and ms >= next_image:
                next_image = ms + 100
                if preview == "hand-camera":
                    if full is None:
                        full = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
                    picture = mirror_frame(full, None)
                else:
                    picture = mirror_frame(rgb, features)
            pipe.send(("frame", ms, features, reason, picture))
        preview_due = (
            workspace and not hand_preview and not preview and ms >= next_image
        )
        if full is None and (preview_due or recognizer):
            full = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        if recognizer:
            import mediapipe as mp

            result = recognizer.recognize_for_video(
                mp.Image(image_format=mp.ImageFormat.SRGB, data=full), ms
            )
            hands = hand_sample(result, shape[1] / shape[0])
            if hand_preview:
                pipe.send(("hand", ms, hands, hand_frame(full), hand_preview))
            else:
                pipe.send(("hand", ms, hands))
        if preview_due:
            # Gaze and hand commands still get every sample. Only the visible
            # mirror receives pixels, at most ten times a second, with marks
            # from this exposure even if gaze uses a smaller crop.
            next_image = ms + 100
            eyes = workspace_eyes(full, view, features)
            wires = [(hand.side, hand.wire) for hand in hands if hand.wire]
            pipe.send(("workspace", workspace, ms, hand_frame(full), eyes, wires))


def palm_depth(wire, world=None):
    """Estimate Z / focal length from the palm's projected scale.

    Image coordinates are in frame heights. World landmarks are relative
    to each palm, so their absolute z coordinates cannot rank hands. Compare
    widths and lengths in the image plane to compensate for a turned wrist.
    """
    from statistics import median

    if len(wire) != 21 or (world is not None and len(world) != 21):
        return None
    estimates = []
    for a, b in ((0, 5), (0, 9), (0, 13), (0, 17), (5, 17)):
        projected = math.dist(wire[a], wire[b])
        span = (
            math.hypot(world[a].x - world[b].x, world[a].y - world[b].y)
            if world is not None
            else 1
        )
        if projected > 1e-4 and math.isfinite(span) and span > 1e-5:
            estimates.append(span / projected)
    return median(estimates) if len(estimates) >= 3 else None


def foreground_hands(hands, depths):
    """Keep a close left/right pair together. Never invent a handedness."""
    from dataclasses import replace

    if len(hands) <= 1:
        return hands
    if not all(depths):
        # Fall back to apparent palm size for *all* candidates so the
        # comparisons still use the same units.
        depths = [palm_depth(h.wire) for h in hands]
    if all(depths):
        closest = min(depths)
        # Allow natural depth differences between a person's two hands.
        # Duplicate detections of the same side compete more directly.
        candidates = list(zip(hands, depths, strict=True))
        best = {}
        for hand, z in candidates:
            best[hand.side] = min(best.get(hand.side, z), z)
        hands = [
            hand
            for hand, z in candidates
            if z <= closest * 1.30 and z <= best[hand.side] * 1.12
        ]
    if len(hands) > 2 or (len(hands) == 2 and hands[0].side == hands[1].side):
        # An unresolved crowd must neither trigger a pose nor count as a
        # release. Keep two wires for the "side unclear" preview.
        return [replace(hand, side="") for hand in hands[:2]]
    return hands


def hand_sample(result, aspect):
    from itertools import zip_longest

    from ..gestures import POSES, Hand, signature

    # Keep the model's subject-relative handedness. Only the wire is mirrored.
    hands = []
    depths = []
    for gestures, sides, points, world in zip_longest(
        result.gestures,
        result.handedness,
        result.hand_landmarks,
        result.hand_world_landmarks,
        fillvalue=(),
    ):
        side = ""
        if (
            sides
            and sides[0].score >= 0.70
            and sides[0].category_name in ("Left", "Right")
        ):
            side = sides[0].category_name.lower()
        wire = [[(1 - p.x) * aspect, p.y] for p in points]
        if len(wire) != 21 or not all(
            math.isfinite(v) for point in wire for v in point
        ):
            wire = []
        label = "Unknown"
        if gestures:
            top = gestures[0]
            if wire and top.category_name in POSES and top.score >= 0.70:
                label = top.category_name
        shape = signature([(p.x, p.y, p.z) for p in world]) if wire else []
        hands.append(Hand(side, label, wire, shape))
        depths.append(palm_depth(wire, world))
    return foreground_hands(hands, depths)


def microphones(pipe):
    import sounddevice as sd

    pipe.send(
        ("inputs", [d["name"] for d in sd.query_devices() if d["max_input_channels"]])
    )


def mic(pipe, root, settings, mode, deadline=0, calibration=None):
    from .speech import SpeechInput, endpoint, recognizer

    if mode == "practice":
        from .whistles import TEST_MS, Coach

        if not 0 < deadline - now_ms() <= TEST_MS:
            raise ValueError("Whistle practice timed out. Start again when ready.")
        if calibration is None:
            audio = Coach(settings.whistle)
        else:
            from .whistle_calibration import CalibrationCoach

            audio = CalibrationCoach(settings.whistle, calibration)
    elif mode in ("voice", "voice-test"):
        require_models(root, "voice")
        audio = SpeechInput(
            endpoint(root, pause_ms=settings.timing.command_pause_ms),
            recognizer(root),
            settings if mode == "voice" else None,
        )
    elif mode == "whistle":
        audio = SpeechInput(None, None, settings)
        if not audio.whistles:
            raise ValueError("Enable whistles in Commands first.")
    else:
        raise ValueError("Unknown microphone mode")
    stream_microphone(pipe, settings.desktop.microphone, audio, deadline)


def input_stream(sd, chosen):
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
    info = sd.query_devices(device, "input")
    rate = int(info["default_samplerate"])
    block = round(rate * 0.032)
    stream = sd.InputStream(
        device=device,
        channels=1,
        samplerate=rate,
        dtype="float32",
        blocksize=block,
        latency="low",
    )
    return stream, info["name"], rate, block


def stream_microphone(pipe, chosen, audio, deadline=0):
    import numpy as np
    import sounddevice as sd

    from .speech import AudioFrames

    try:
        source, name, rate, block = input_stream(sd, chosen)
        frames = AudioFrames(rate)
        with source as stream:
            pipe.send(("microphone", name))
            last_meter = last_spectrum = 0
            spectrum = None
            previous = None
            suspended = False
            while True:
                if deadline and now_ms() >= deadline:
                    pipe.send(("whistle_end",))
                    return
                while pipe.poll():
                    cmd = pipe.recv()
                    if cmd == "stop":
                        return
                    if isinstance(cmd, tuple) and cmd[0] == "spectrum":
                        # A display change must not reset the recognizers,
                        # consume a command or discard microphone samples.
                        from .spectrum import Spectrum

                        spectrum = Spectrum(rate, block, cmd[1]) if cmd[1] else None
                        continue
                    if deadline:
                        # Practice is a separate input path. Never arm here.
                        continue
                    frames.reset()
                    if cmd in ("suspend", "resume"):
                        # Drop all history and audio queued during playback.
                        # Keep draining the device while suspended, with no
                        # VAD, speech recognition or whistle detection.
                        suspended = cmd == "suspend"
                        previous = None
                        audio.cancel(gap=True)
                        if not suspended and (queued := stream.read_available):
                            stream.read(queued)
                    elif cmd == "cancel":
                        audio.cancel()
                    elif suspended:
                        pipe.send(("early", cmd[0]))
                    else:
                        # Audio queued while idle belongs to the previous state.
                        queued = stream.read_available
                        if queued:
                            discarded, _ = stream.read(queued)
                            audio.discarded(discarded)
                            del discarded
                        ready = audio.arm(*cmd)
                        pipe.send(("armed" if ready else "early", cmd[0]))
                data, overflow = stream.read(block)
                stamp = now_ms()
                queued = stream.read_available
                if suspended:
                    if stamp - last_meter >= 100:
                        pipe.send(("level", 0.0))
                        last_meter = stamp
                    continue
                if overflow or queued > rate * 0.2:
                    # A slow decode may have ended the previous request already.
                    # Never cancel its confirmation or an unrelated new arm.
                    serial = audio.serial
                    audio.cancel(gap=True)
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
                if spectrum and stamp - last_spectrum >= 60:
                    bands, peak = spectrum.measure(data)
                    pipe.send(("spectrum", spectrum.serial, stamp, bands, peak))
                    last_spectrum = stamp
                if audio.serial is None and not audio.whistles:
                    continue
                for ms, frame in frames.timed(data, stamp, queued):
                    if result := audio.push(ms, frame):
                        pipe.send(result)
                        if (
                            deadline
                            and result[1].get("calibration", {}).get("stage")
                            == "review"
                        ):
                            pipe.send(("whistle_end",))
                            return
                    if not deadline and audio.whistles:
                        progress = audio.progress()
                        if progress != previous:
                            pipe.send(("whistle_progress", ms, progress))
                            previous = progress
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

    def close(self, *, immediate=False):
        if immediate and self.process.is_alive():
            self.process.kill()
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
