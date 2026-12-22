from bench.candidates.objects import Detection, identify


def test_identify():
    a = Detection("tool", 0.8, 0.1, 0.1, 0.7, 0.7)
    b = Detection("box", 0.9, 0.6, 0.6, 1, 1)
    weak = Detection("noise", 0.2, 0.1, 0.1, 0.7, 0.7)
    assert identify([a, b, weak], 0.2, 0.2) == a
    assert identify([a, b, weak], 0.9, 0.9) == b
    for x, y in [(0.65, 0.65), (0, 0), (float("nan"), 0.3), (1.1, 0.5)]:
        assert identify([a, b], x, y) is None
