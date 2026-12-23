"""The noise challenge must separate wrong bindings from abstentions."""

import numpy as np
import pytest

from bench.whistle_conditions import mix, score


def test_whole_clip_rms_and_no_source_mutation():
    signal = np.ones(200, dtype="f") * 0.1
    noise = np.ones(800, dtype="f") * 0.05
    result = mix(signal, noise, 20, 100)
    assert result[150] == pytest.approx(0.11)
    assert result[350] == pytest.approx(0.01)
    np.testing.assert_equal(noise, np.full_like(noise, 0.05))
    with pytest.raises(ValueError):
        mix(signal, np.zeros_like(noise), 20, 100)


def test_early_late_different_and_extra_activations_are_not_successes():
    def assess(*events):
        return score(events, "up-down", ["up-down", "fall"], 1000, 1720)

    assert assess(("up-down", 1300)) == "hit"
    assert assess() == "miss"
    assert assess(("up-down", 900)) == "timing or extra"
    assert assess(("up-down", 1730)) == "timing or extra"
    assert assess(("up-down", 1300), ("up-down", 1600)) == "timing or extra"
    assert assess(("up-up", 1310)) == "unassigned"
    assert assess(("up-down", 1300), ("fall", 1920)) == "different binding"
