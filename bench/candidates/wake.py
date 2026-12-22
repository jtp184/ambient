"""Adapt normalized PCM frames to a single 80 ms wake-word model."""

import numpy as np

from ambient.audio import SIZE


class WakeDetector:
    def __init__(self, model, threshold=0.5):
        if not 0 < threshold <= 1:
            raise ValueError("Expected a probability threshold")
        self.model = model
        self.threshold = threshold
        self.reset()

    def reset(self):
        self.model.reset()
        self.buffer = np.empty(0, dtype=np.int16)
        self.quiet = 0
        self.latched = False

    def push(self, frame):
        if np.shape(frame) != (SIZE,) or not np.isfinite(frame).all():
            self.reset()
            raise ValueError("Expected 512 finite mono samples")
        pcm = (np.clip(frame, -1, 1) * 32767).astype(np.int16)
        samples = np.concatenate([self.buffer, pcm])
        if len(samples) < 1280:
            self.buffer = samples
            return False
        self.buffer = samples[1280:].copy()
        scores = self.model.predict(samples[:1280])
        if len(scores) != 1:
            raise ValueError("Expected one wake-word model")
        score = float(next(iter(scores.values())))
        if not 0 <= score <= 1:
            self.reset()
            raise ValueError("Invalid wake score")
        if self.latched:
            self.quiet = self.quiet + 1 if score < self.threshold / 2 else 0
            if self.quiet >= 5:
                self.latched = False
            return False
        if score >= self.threshold:
            self.latched = True
            self.quiet = 0
            return True
        return False
