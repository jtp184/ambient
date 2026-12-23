"""Microphone to a plain text draft. No commands, whistles or desktop context."""

from collections import deque
from concurrent.futures import ThreadPoolExecutor

import numpy as np

from ..audio import FRAME_MS
from .speech import AudioFrames, detector, recognizer
from .workers import input_stream, now_ms

ONCE_SECONDS = 15


def seconds(options):
    return options.duration_s if options.continuous else ONCE_SECONDS


class Phrases:
    """Use pauses when possible. Bound even a continuous monologue in memory."""

    def __init__(self, vad, options):
        self.vad = vad
        self.quiet = round(options.note_pause_ms / FRAME_MS)
        self.prefix = deque(maxlen=12)
        self.reset()

    def reset(self):
        self.vad.reset()
        self.prefix.clear()
        self.frames = []
        self.voiced = self.silence = 0

    def flush(self, *, split=False):
        # Ignore an isolated impulse or an incomplete syllable at stop.
        result = None
        if self.voiced >= 4:
            result = np.concatenate(self.frames), split
        self.reset()
        return result

    def push(self, frame):
        if not np.isfinite(frame).all():
            raise ValueError("Microphone signal interrupted. Start dictation again.")
        score = self.vad(frame)
        if not 0 <= score <= 1:
            raise ValueError("Unable to detect speech.")
        if not self.frames:
            if score < 0.5:
                self.prefix.append(frame)
                return None
            self.frames.extend(self.prefix)
        self.frames.append(frame)
        if score < 0.35:
            self.silence += 1
        else:
            self.voiced += 1
            self.silence = 0
        if self.silence >= self.quiet:
            return self.flush()
        if len(self.frames) >= 240 and self.silence >= 4:
            return self.flush(split=True)
        if len(self.frames) >= 312:
            return self.flush(split=True)
        return None


class Transcripts:
    """One decoder off the capture thread with a bounded, ordered queue."""

    def __init__(self, pool, decode):
        self.pool = pool
        self.decode = decode
        self.pending = deque()

    def submit(self, segment):
        if segment:
            if len(self.pending) >= 3:
                raise ValueError("Dictation fell behind. Try shorter phrases.")
            samples, split = segment
            self.pending.append((self.pool.submit(self.decode, samples), split))

    def deliver(self, pipe, *, wait=False):
        while self.pending and (wait or self.pending[0][0].done()):
            future, split = self.pending.popleft()
            try:
                text = " ".join(future.result(timeout=12).split())
            except Exception:
                raise ValueError("Dictation stopped. Try a shorter phrase.") from None
            if text:
                pipe.send(("note", text, split))


def capture(pipe, stream, rate, block, vad, transcripts, deadline, options):
    frames = AudioFrames(rate)
    last_meter = 0
    while now_ms() < deadline:
        if pipe.poll():
            if pipe.recv() == "finish":
                break
            return False
        transcripts.deliver(pipe)
        data, overflow = stream.read(block)
        stamp = now_ms()
        if overflow or stream.read_available > rate * 0.2:
            raise ValueError("Audio interrupted. Check your note and start again.")
        if stamp - last_meter >= 100:
            rms = float(np.sqrt(np.mean(data**2)))
            pipe.send(("level", min(1.0, rms * 12)))
            last_meter = stamp
        for frame in frames.push(data):
            if phrase := vad.push(frame):
                transcripts.submit(phrase)
                if not options.continuous:
                    return True
    transcripts.submit(vad.flush())
    return True


def dictate(pipe, root, settings, deadline):
    import sounddevice as sd

    options = settings.notes
    if not 0 < deadline - now_ms() <= seconds(options) * 1000:
        raise ValueError("Dictation timed out. Start again when ready.")
    vad = Phrases(detector(root), options)
    decode = recognizer(root)
    if pipe.poll() or now_ms() >= deadline:
        pipe.send(("notes_done",))
        return
    with ThreadPoolExecutor(max_workers=1) as pool:
        transcripts = Transcripts(pool, decode)
        try:
            source, name, rate, block = input_stream(sd, settings.desktop.microphone)
            with source as stream:
                pipe.send(("microphone", name))
                if not capture(
                    pipe, stream, rate, block, vad, transcripts, deadline, options
                ):
                    return
        except sd.PortAudioError as exc:
            raise ValueError("Check the microphone in Settings.") from exc
        # Close capture before waiting for the last words.
        pipe.send(("notes_decoding",))
        transcripts.deliver(pipe, wait=True)
        pipe.send(("notes_done",))
