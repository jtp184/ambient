"""Personalized gaze coordinates on the virtual desktop, in Qt logical pixels."""

from dataclasses import asdict, dataclass, replace

import numpy as np


@dataclass(frozen=True)
class Screen:
    name: str
    x: int
    y: int
    width: int
    height: int

    @property
    def short(self):
        return min(self.width, self.height)

    def point(self, u, v):
        return self.x + u * self.width, self.y + v * self.height

    def contains(self, x, y, rx=0, ry=0):
        return (
            self.x + rx <= x < self.x + self.width - rx
            and self.y + ry <= y < self.y + self.height - ry
        )


def display_at(screens, x, y):
    hits = [s for s in screens if s.contains(x, y)]
    return hits[0] if len(hits) == 1 else None


@dataclass(frozen=True)
class Fixation:
    screen: Screen
    u: float
    v: float
    features: tuple
    frames: tuple = ()

    @property
    def point(self):
        return self.screen.point(self.u, self.v)


@dataclass(frozen=True)
class Accuracy:
    """Pixel errors on separate check targets. Radii include a fit-error floor."""

    median: float
    p90: float
    hits: int
    total: int
    rx: float
    ry: float
    noise: float

    def usable(self, screen):
        return (
            self.total >= 5
            and self.hits == self.total
            and self.p90 <= screen.short * 0.25
        )

    def precise(self, screen):
        return (
            self.usable(screen)
            and self.median <= screen.short * 0.10
            and self.p90 <= screen.short * 0.18
        )


# Features: yaw, pitch, horizontal and vertical iris offsets, face x, y,
# distance between eyes, roll, lid positions, aperture and the local dark
# center of the eyes. Floors keep nearly constant features from
# being amplified by normalization when fitting a small number of targets.
FLOOR = np.array(
    [4, 3, 0.03, 0.02, 0.06, 0.06, 0.04, 8, 0.025, 0.025, 0.035, 0.03, 0.02]
)
FEATURES = len(FLOOR)
BASES = {
    "Head and eyes": (0, 1, 2, 3),
    "Eyes": (2, 3),
    "Head": (0, 1),
    "Head, eyes and position": tuple(range(8)),
    "Eyes, lids and pose": tuple(range(FEATURES)),
    "Curved": (0, 1, 2, 3),
}


def design(z, basis):
    selected = z[..., BASES[basis]]
    if basis == "Curved":
        a, b = np.triu_indices(4)
        quadratic = selected[..., a] * selected[..., b]
        selected = np.concatenate((selected, 0.25 * quadratic), axis=-1)
    return selected


def array(values, shape):
    x = np.asarray(values, dtype=float)
    if x.shape != shape or not np.isfinite(x).all():
        raise ValueError("Invalid gaze calibration measurements")
    return x


@dataclass(frozen=True)
class GazeMap:
    basis: str
    origin: np.ndarray
    scale: np.ndarray
    weights: np.ndarray
    intercept: np.ndarray
    lower: np.ndarray
    upper: np.ndarray
    fit_error: dict
    checks: dict

    @classmethod
    def fit(cls, samples):
        """Choose a mapping by leaving out entire fixations, never individual frames.

        The hat matrix gives the leave-one-out residual for each target. Keep
        the later accuracy check independent of both fitting and model choice.
        """
        n = len(samples)
        screens = {p.screen for p in samples}
        if not screens or any(sum(p.screen == s for p in samples) < 9 for s in screens):
            raise ValueError("Look at all nine targets on each display.")
        x = array([p.features for p in samples], (n, FEATURES))
        y = array([p.point for p in samples], (n, 2))
        origin = x.mean(axis=0)
        scale = np.maximum(x.std(axis=0), FLOOR)
        z = (x - origin) / scale
        if np.linalg.matrix_rank(z[:, :4], tol=0.015) < 2:
            raise ValueError("The eye positions barely changed. Try the targets again.")
        short = np.array([p.screen.short for p in samples])
        best, model = np.inf, None
        for basis in BASES:
            if basis == "Curved" and n < 16:
                continue
            matrix = design(z, basis)
            centered = matrix - matrix.mean(axis=0)
            for penalty in (0.08, 0.8):
                ridge = centered.T @ centered + penalty * np.eye(centered.shape[1])
                inverse = np.linalg.solve(ridge, centered.T)
                weights = inverse @ (y - y.mean(axis=0))
                intercept = y.mean(axis=0) - matrix.mean(axis=0) @ weights
                leverage = np.sum(centered * inverse.T, axis=1) + 1 / n
                residuals = (matrix @ weights + intercept - y) / (1 - leverage[:, None])
                error = np.linalg.norm(residuals, axis=1) / short
                score = np.median(error) + np.quantile(error, 0.9)
                if score >= best:
                    continue
                best = score
                fit_error = {}
                for screen in screens:
                    subset = residuals[[p.screen == screen for p in samples]]
                    fit_error[screen.name] = np.quantile(
                        abs(subset), 0.75, axis=0
                    ).tolist()
                model = cls(
                    basis,
                    origin,
                    scale,
                    weights,
                    intercept,
                    x.min(axis=0),
                    x.max(axis=0),
                    fit_error,
                    {},
                )
        if model is None or best > 1.25:
            raise ValueError(
                "The targets were hard to distinguish. Check the camera position and retry."
            )
        return model

    def estimate(self, features):
        z = (array(features, (FEATURES,)) - self.origin) / self.scale
        return design(z, self.basis) @ self.weights + self.intercept

    def in_range(self, features):
        # Do not extrapolate from a user who has left the calibrated area.
        pad = np.maximum(1.3 * FLOOR, 0.25 * (self.upper - self.lower))
        return bool(
            np.all((self.lower - pad <= features) & (features <= self.upper + pad))
        )

    def recentered(self, samples):
        """Translate the whole desktop using fresh center fixations, then recheck."""
        delta = np.median(
            [p.point - self.estimate(p.features) for p in samples], axis=0
        )
        if (
            not np.isfinite(delta).all()
            or np.linalg.norm(delta) > min(p.screen.short for p in samples) * 0.35
        ):
            raise ValueError(
                "That shift is large. Run a full calibration from your new position."
            )
        return replace(self, intercept=self.intercept + delta, checks={})

    def validate(self, samples):
        checks = {}
        for s in {p.screen for p in samples}:
            points = [p for p in samples if p.screen == s]
            if len(points) < 5:
                raise ValueError("Complete the five checks on every display.")
            predicted = np.array([self.estimate(p.features) for p in points])
            errors = predicted - [p.point for p in points]
            radii = np.maximum.reduce(
                [
                    np.quantile(abs(errors), 0.9, axis=0),
                    np.array(self.fit_error[s.name]) * 0.65,
                    np.full(2, max(10, s.short * 0.012)),
                ]
            )
            distances = np.linalg.norm(errors, axis=1)
            # A check uses a median over a hold. A live frame is noisier.
            # Measure that difference here and retain only its magnitude.
            noise = [
                np.linalg.norm(self.estimate(frame) - xy)
                for p, xy in zip(points, predicted)
                for frame in p.frames
            ]
            checks[s.name] = Accuracy(
                float(np.median(distances)),
                float(np.quantile(distances, 0.9)),
                sum(
                    s.contains(*xy) and self.in_range(p.features)
                    for p, xy in zip(points, predicted)
                ),
                len(points),
                *map(float, radii),
                float(np.quantile(noise, 0.8)) if noise else 0.0,
            )
        if self.fit_error.keys() != checks.keys():
            raise ValueError("The display layout changed. Run calibration again.")
        return replace(self, checks=checks)

    def dump(self):
        return {
            key: value.tolist() if isinstance(value, np.ndarray) else value
            for key, value in asdict(self).items()
        }

    @classmethod
    def load(cls, data, screens):
        if not isinstance(data, dict) or data.get("basis") not in BASES:
            raise ValueError("Unknown gaze calibration")
        basis = data["basis"]
        size = design(np.zeros(FEATURES), basis).size
        args = {
            key: array(data[key], (FEATURES,))
            for key in ("origin", "scale", "lower", "upper")
        }
        if np.any(args["scale"] < FLOOR) or np.any(args["lower"] > args["upper"]):
            raise ValueError("Invalid calibration range")
        checks, errors = {}, {}
        for screen in screens:
            name = screen.name
            errors[name] = array(data["fit_error"][name], (2,)).tolist()
            check = Accuracy(**data["checks"][name])
            numbers = array(list(asdict(check).values()), (7,))
            if (
                np.any(numbers < 0)
                or check.hits > check.total
                or check.median > check.p90
                or min(check.rx, check.ry) < 10
            ):
                raise ValueError("Invalid calibration accuracy")
            checks[name] = check
        return cls(
            basis=basis,
            **args,
            weights=array(data["weights"], (size, 2)),
            intercept=array(data["intercept"], (2,)),
            fit_error=errors,
            checks=checks,
        )
