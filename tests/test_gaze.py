import numpy as np
import pytest

from bench.candidates.gaze import angle


def test_angle_softmax():
    scores = np.zeros((1, 90))
    scores[0, 48] = 1e4
    assert angle(scores) == 12
    assert angle(scores - 10000) == 12
    with pytest.raises(ValueError):
        angle(scores.flatten())
    with pytest.raises(ValueError):
        angle(scores * np.nan)
