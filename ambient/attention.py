"""Short-lived replay features. No inference of a person's mental state."""

from collections import deque


class Attention:
    def __init__(self, settings):
        self.settings = settings
        self.inputs = deque(maxlen=128)
        self.blinks = deque(maxlen=32)
        self.fixation = None
        self.last_yaw = -1

    def observe(self, event, output):
        now = event.ms
        if event.kind == "input":
            self.inputs.append(now)
        if event.kind == "blink" and (not self.blinks or now - self.blinks[-1] >= 150):
            self.blinks.append(now)
        if event.kind == "yaw":
            if not output:
                self.fixation = None
            elif (
                not self.fixation
                or output != self.fixation[0]
                or now - self.last_yaw > self.settings.gaze.gap_ms
            ):
                self.fixation = (output, now)
            self.last_yaw = now

    def report(self, now):
        for history in (self.inputs, self.blinks):
            while history and history[0] <= now - 10000:
                history.popleft()
        stable = 0
        if self.fixation and now - self.last_yaw <= self.settings.gaze.stale_ms:
            stable = self.last_yaw - self.fixation[1]
        return dict(
            stable_ms=stable,
            inputs_10s=len(self.inputs),
            blinks_10s=len(self.blinks),
            recent_input=bool(
                self.inputs
                and self.settings.timing.quiet_ms
                and now - self.inputs[-1] <= self.settings.timing.quiet_ms
            ),
        )
