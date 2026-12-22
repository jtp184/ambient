"""Convert consecutive hand classifier labels to one intentional gesture edge."""


class HandFilter:
    def __init__(self, controls):
        self.settings = controls
        self.reset()

    def reset(self):
        self.neutral = False
        self.last = -1
        self.label = None
        self.count = 0

    def observe(self, ms, label):
        if label == "Open_Palm":
            self.reset()
            return label
        if ms <= self.last:
            return
        if ms - self.last > self.settings.hand_gap_ms:
            self.reset()
        self.last = ms
        self.count = self.count + 1 if self.label == label else 1
        self.label = label
        if label == "None" and self.count == self.settings.release_samples:
            self.neutral = True
            return label
        if (
            label in ("Thumb_Up", "Thumb_Down")
            and self.neutral
            and self.count >= self.settings.hand_samples
        ):
            self.neutral = False
            return label
