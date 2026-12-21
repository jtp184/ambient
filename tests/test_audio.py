import numpy as np
import pytest

from ambient.audio import SIZE, Endpoint


class Score:
    def reset(self):
        pass

    def __call__(self, frame):
        return frame[0]


def frame(x):
    return np.full(SIZE, x, dtype="f")


def test_history_is_bounded_and_copied():
    ep = Endpoint(Score(), preroll=2, quiet=2)
    reused = frame(0)
    for v in [0.1, 0.2, 0.3]:
        reused.fill(v)
        assert ep.push(reused) is None
    reused.fill(0)
    assert ep.push(frame(0.9)).kind == "onset"
    for v in [0.1, 0.4, 0]:
        assert ep.push(frame(v)) is None
    result = ep.push(frame(0))
    assert result.kind == "final"
    np.testing.assert_allclose(result.samples[::SIZE], [0.2, 0.3, 0.9, 0.1, 0.4, 0, 0])
    assert not ep.audio and not ep.history


def test_long_utterance_never_returns_partial_transcript():
    ep = Endpoint(Score(), limit=4, quiet=2)
    events = [ep.push(frame(1)) for _ in range(4)]
    assert [e.kind for e in events if e] == ["onset", "cancel"]
    assert not ep.audio


@pytest.mark.parametrize("bad", [np.zeros(42), frame(np.nan), frame(2)])
def test_reset_on_bad_frame(bad):
    ep = Endpoint(Score())
    ep.push(frame(1))
    with pytest.raises(ValueError):
        ep.push(bad)
    assert not ep.audio and not ep.history
