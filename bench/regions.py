"""Synthetic calibration and held-out targets across monitor aspect ratios."""

import numpy as np

from bench.candidates.regions import RegionMap


def experiment(span, drift):
    totals = np.zeros((4, 3), int)
    for seed in range(50):
        rng = np.random.default_rng(seed)
        train = np.repeat(
            np.array([(i / 8, j / 8) for i in (1, 4, 7) for j in (1, 4, 7)]), 5, axis=0
        )
        test = rng.uniform(0, 1, (500, 2))

        def observe(points):
            return (points - 0.5) * span + rng.normal(0, 1.5, points.shape)

        model = RegionMap(observe(train), train)
        x = observe(test) + drift
        strip = (3, 1) if span[0] > span[1] else (1, 3)
        offset = model.center_offset(observe(np.full((9, 2), 0.5)) + drift)
        for i, (guard, grid, shift) in enumerate(
            (
                (False, (3, 3), 0),
                (True, (3, 3), 0),
                (True, strip, 0),
                (True, strip, offset),
            )
        ):
            cells = (test * grid).astype(int)
            expected = cells[:, 1] * grid[0] + cells[:, 0]
            pred = model.predict(x, guard=guard, grid=grid, offset=shift)
            totals[i] += np.array(
                [
                    (pred == expected).sum(),
                    ((pred >= 0) & (pred != expected)).sum(),
                    (pred < 0).sum(),
                ]
            )
    return totals


if __name__ == "__main__":
    for span in ((48, 20), (18, 32)):
        for drift in ((0, 0), (1, 4)):
            print(
                span,
                drift,
                "correct, wrong, abstain % (plain, guarded, strips, recentered strips)",
                np.round(experiment(span, drift) / 250, 2),
            )
