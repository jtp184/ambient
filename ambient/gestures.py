"""Convert consecutive hand classifier labels to one intentional gesture edge."""


class HandFilter:
    def __init__(self, controls, hold_ms=0):
        self.settings = controls
        self.hold_ms = hold_ms
        self.reset()

    def reset(self):
        self.neutral = False
        self.last = -1
        self.label = None
        self.count = 0
        self.since = -1

    @property
    def progress(self):
        if not self.neutral or self.label != "Thumb_Up":
            return 0.0
        return min(
            1.0,
            self.count / self.settings.hand_samples,
            (self.last - self.since) / self.hold_ms if self.hold_ms else 1.0,
        )

    def observe(self, ms, label):
        if label == "Open_Palm":
            self.reset()
            return label
        if ms <= self.last:
            return
        if ms - self.last > self.settings.hand_gap_ms:
            self.reset()
        self.last = ms
        if self.label != label:
            self.since = ms
        self.count = self.count + 1 if self.label == label else 1
        self.label = label
        if label == "None" and self.count == self.settings.release_samples:
            self.neutral = True
            return label
        if (
            label in ("Thumb_Up", "Thumb_Down")
            and self.neutral
            and self.count >= self.settings.hand_samples
            and ms - self.since >= self.hold_ms
        ):
            self.neutral = False
            return label
