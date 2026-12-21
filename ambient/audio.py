"""Bounded, device-independent 16 kHz mono utterance segmentation."""

from collections import deque
from dataclasses import dataclass

import numpy as np

SIZE = 512
FRAME_MS = 32


@dataclass(frozen=True)
class Segment:
    kind: str
    samples: np.ndarray | None = None


class Silero:
    def __init__(self, session):
        self.session = session
        self.reset()

    def reset(self):
        self.state = np.zeros((2, 1, 128), "f")
        self.context = np.zeros(64, "f")

    def __call__(self, frame):
        samples = np.concatenate((self.context, frame))
        score, self.state = self.session.run(
            None,
            dict(
                input=samples[None], state=self.state, sr=np.array(16000, dtype="int64")
            ),
        )
        self.context = frame[-64:].copy()
        return score.item()


class Endpoint:
    """Feed contiguous 32 ms frames only while listening. Reset on discontinuity."""

    def __init__(self, vad, *, preroll=15, quiet=10, limit=150):
        if not 0 <= preroll <= 30 or not 1 <= quiet < limit <= 156:
            raise ValueError("Invalid endpoint frame limits")
        self.vad = vad
        self.quiet = quiet
        self.limit = limit
        self.history = deque(maxlen=preroll)
        self.reset()

    def reset(self):
        self.history.clear()
        self.audio = []
        self.elapsed = self.silence = 0
        self.vad.reset()

    def push(self, frame):
        frame = np.array(frame, dtype="f", copy=True)
        if frame.shape != (SIZE,) or not np.isfinite(frame).all():
            self.reset()
            raise ValueError("Expected 512 finite mono samples")
        score = self.vad(frame)
        if not 0 <= score <= 1:
            self.reset()
            raise ValueError("Invalid speech probability")
        if not self.audio:
            if score < 0.5:
                self.history.append(frame)
                return
            self.audio = [*self.history, frame]
            self.history.clear()
            self.elapsed = 1
            return Segment("onset")
        self.audio.append(frame)
        self.elapsed += 1
        self.silence = self.silence + 1 if score < 0.35 else 0
        if self.elapsed >= self.limit:
            self.reset()
            return Segment("cancel")
        if self.silence >= self.quiet:
            result = Segment("final", np.concatenate(self.audio))
            self.reset()
            return result
