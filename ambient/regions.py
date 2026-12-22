"""Per-display calibration for offline region studies, never pointer actuation."""

import numpy as np


def pairs(values):
    a = np.asarray(values, dtype=float)
    if a.ndim != 2 or a.shape[1] != 2 or not np.isfinite(a).all():
        raise ValueError("Expected finite pairs")
    return a


class RegionMap:
    def __init__(self, angles, points):
        x, y = pairs(angles), pairs(points)
        if len(x) != len(y) or len(x) < 9 or np.max(abs(x)) > 180:
            raise ValueError("Need nine or more matching angle/target pairs")
        if np.min(y) < 0 or np.max(y) > 1 or np.min(np.ptp(y, axis=0)) < 0.5:
            raise ValueError("Targets must span the normalized display")
        self.origin = x.mean(axis=0)
        self.scale = x.std(axis=0)
        if self.scale.min() < 0.1:
            raise ValueError("Insufficient angular variation")
        design = self.design(x)
        if np.linalg.cond(design) > 50 or np.linalg.matrix_rank(y - y.mean(axis=0)) < 2:
            raise ValueError("Degenerate calibration")
        self.weights = np.linalg.lstsq(design, y, rcond=None)[0]
        # Analytic leave-one-out residuals for a linear fit.
        leverage = (design * np.linalg.pinv(design).T).sum(axis=1)
        if leverage.max() >= 0.999:
            raise ValueError("Calibration depends on one sample")
        errors = (design @ self.weights - y) / (1 - leverage[:, None])
        self.margin = np.quantile(abs(errors), 0.9, axis=0)

    def design(self, x):
        return np.column_stack(((x - self.origin) / self.scale, np.ones(len(x))))

    def center_offset(self, fixations):
        """Estimate normalized drift from a separate known center fixation."""
        x = pairs(fixations)
        if len(x) < 5 or np.max(abs(x)) > 180:
            raise ValueError("Expected five or more center observations")
        return np.median(self.design(x) @ self.weights, axis=0) - 0.5

    def predict(self, angles, *, guard=True, grid=(3, 3), offset=(0, 0)):
        if len(grid) != 2 or any(type(n) is not int or not 1 <= n <= 10 for n in grid):
            raise ValueError("Invalid grid")
        x = pairs(angles)
        xy = self.design(x) @ self.weights - offset
        valid = ((xy >= 0) & (xy < 1)).all(axis=1) & (abs(x) <= 180).all(axis=1)
        if guard:
            # Withhold predictions whose uncertainty reaches any cell boundary.
            for axis, n in enumerate(grid):
                edges = np.arange(n + 1) / n
                distance = abs(xy[:, axis, None] - edges).min(axis=1)
                valid &= distance > self.margin[axis]
        result = np.full(len(x), -1, dtype=int)
        cells = (xy[valid] * grid).astype(int)
        result[valid] = cells[:, 1] * grid[0] + cells[:, 0]
        return result
