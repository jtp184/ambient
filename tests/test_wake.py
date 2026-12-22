import numpy as np
import pytest

from bench.candidates.wake import WakeDetector


class Stub:
    def __init__(self, scores):
        self.scores = scores

    def reset(self):
        self.frames = []

    def predict(self, samples):
        assert len(samples) == 1280
        result = self.scores[len(self.frames)]
        self.frames.append(samples.copy())
        return {"jarvis": result}


def test_exact_pcm_and_release():
    model = Stub([0.9, 0.9, 0, 0, 0, 0, 0, 0.7])
    wake = WakeDetector(model)
    audio = np.linspace(-1.2, 1.2, 512 * 20)
    hits = [i for i, frame in enumerate(audio.reshape(-1, 512), 1) if wake.push(frame)]
    assert hits == [3, 20]
    np.testing.assert_array_equal(
        np.concatenate(model.frames), (np.clip(audio, -1, 1) * 32767).astype(np.int16)
    )


def test_discontinuity_clears_remainder():
    wake = WakeDetector(Stub([0.9]))
    wake.push(np.zeros(512))
    with pytest.raises(ValueError):
        wake.push(np.full(512, np.nan))
    for i in range(2):
        assert not wake.push(np.ones(512))
    assert wake.push(np.ones(512))
