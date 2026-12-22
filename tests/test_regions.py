import numpy as np
import pytest

from bench.candidates.regions import RegionMap

POINTS = np.array([(x, y) for y in (0.1, 0.5, 0.9) for x in (0.1, 0.5, 0.9)])


def test_calibrated_grid():
    angles = POINTS * np.array([-40, 20]) + [8, 3]
    model = RegionMap(angles, POINTS)
    assert list(model.predict(angles)) == list(range(9))
    assert model.predict([[60, 5]])[0] == -1
    with pytest.raises(ValueError):
        model.predict([[np.nan, 0]])


def test_uncertainty():
    rng = np.random.default_rng(1)
    model = RegionMap(POINTS * 30 + rng.normal(0, 0.5, POINTS.shape), POINTS)
    assert model.predict([[10, 15]])[0] == -1
    assert model.predict([[15, 15]])[0] == 4


def test_reject_bad_calibration():
    for bad in (POINTS[:4], np.zeros_like(POINTS), np.repeat(POINTS[:, :1], 2, axis=1)):
        with pytest.raises(ValueError):
            RegionMap(bad, POINTS)


def test_recenter_strips():
    model = RegionMap(POINTS * 30, POINTS)
    offset = model.center_offset([[22, 19]] * 5)
    assert (
        list(model.predict(POINTS * 30 + [7, 4], grid=(3, 1), offset=offset))
        == [0, 1, 2] * 3
    )
    with pytest.raises(ValueError):
        model.predict(POINTS, grid=(0, 3))
