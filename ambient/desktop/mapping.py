"""Personalized gaze coordinates on the virtual desktop, in Qt logical pixels."""

from dataclasses import asdict, dataclass, field, replace

import numpy as np

# Same center-to-center spacing as 44 px controls in pointing practice.
PAIR_SPACING = 52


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
    pair: tuple = ()  # Shared normalized midpoint of two neighboring targets.

    @property
    def point(self):
        return self.screen.point(self.u, self.v)

    def sections(self, count):
        """Robust observations from consecutive parts of a single hold."""
        if len(self.frames) < count:
            return [self.features] * count
        return [np.median(part, axis=0) for part in np.array_split(self.frames, count)]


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
    pairs: int = 0
    shifts: int = 0
    landed: int = 0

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


def valid_targets(rows, check):
    """Only expose well-formed optional plot data to the display map."""
    if not isinstance(rows, list) or len(rows) != check.total:
        return False
    for row in rows:
        if (
            not isinstance(row, dict)
            or row.keys() != {"u", "v", "x", "y", "hit", "error"}
            or type(row["hit"]) is not bool
            or type(row["error"]) is not int
            or not 0 <= row["error"] < 2**31
        ):
            return False
        for key in ("u", "v", "x", "y"):
            value = row[key]
            low, high = (0, 1) if key in ("u", "v") else (-100, 100)
            if type(value) not in (int, float) or not low <= value <= high:
                return False
    return sum(row["hit"] for row in rows) == check.hits


def pair_indices(samples):
    groups = {}
    for index, p in enumerate(samples):
        if p.pair:
            groups.setdefault((p.screen, p.pair), []).append(index)
    if any(len(group) != 2 for group in groups.values()):
        raise ValueError("Complete both dots in each pair.")
    return np.asarray(list(groups.values()), dtype=int).reshape(-1, 2)


def held_out_errors(centered, inverse, residual, pairs, sections):
    """Leave out every section of a hold and both neighbors of a pair together."""
    n = len(centered)
    rows = np.arange(n).reshape(-1, sections)
    singles = np.delete(rows, pairs.ravel(), axis=0)
    neighbors = rows[pairs].reshape(-1, 2 * sections)
    errors = np.empty_like(residual)
    for group in (singles, neighbors):
        if not len(group):
            continue
        # Block form of the hat-matrix identity, including the intercept.
        # The quick pass has one row per group, the usual leave-one-out fit.
        blocks = centered[group] @ inverse.T[group].transpose(0, 2, 1) + 1 / n
        errors[group] = np.linalg.solve(
            np.eye(group.shape[1]) - blocks, residual[group]
        )
    return errors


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
    targets: dict = field(default_factory=dict)

    @classmethod
    def fit(cls, samples):
        """Choose a mapping by leaving out entire fixations, never individual frames.

        A detailed pass has time for three shorter observations of each
        target. Give every hold equal influence regardless of frame rate.
        The later accuracy check stays independent of fitting and model choice.
        """
        n = len(samples)
        screens = {p.screen for p in samples}
        by_screen = {
            s: [i for i, p in enumerate(samples) if p.screen == s] for s in screens
        }
        if not screens or any(len(indices) < 9 for indices in by_screen.values()):
            raise ValueError("Look at all nine targets on each display.")
        x = array([p.features for p in samples], (n, FEATURES))
        y = array([p.point for p in samples], (n, 2))
        pairs = pair_indices(samples)
        origin = x.mean(axis=0)
        scale = np.maximum(x.std(axis=0), FLOOR)
        z = (x - origin) / scale
        if np.linalg.matrix_rank(z[:, :4], tol=0.015) < 2:
            raise ValueError("The eye positions barely changed. Try the targets again.")
        if len(pairs):
            # The head exercises alone can vary both axes while the user
            # ignores every other dot. Compare to always guessing the center.
            center_error = {
                s: np.linalg.norm(y[indices] - s.point(0.5, 0.5), axis=1).mean()
                / s.short
                for s, indices in by_screen.items()
            }
        sections = 1
        if len(pairs) and all(len(p.frames) >= 9 for p in samples):
            sections = 3
            parts = array(
                [p.sections(sections) for p in samples], (n, sections, FEATURES)
            )
            z = (parts.reshape(-1, FEATURES) - origin) / scale
            y = np.repeat(y, sections, axis=0)
        short = np.array([p.screen.short for p in samples])
        best, model = np.inf, None
        for basis in BASES:
            if basis == "Curved" and n < 16:
                continue
            matrix = design(z, basis)
            centered = matrix - matrix.mean(axis=0)
            for penalty in (0.08, 0.8):
                ridge = centered.T @ centered + sections * penalty * np.eye(
                    centered.shape[1]
                )
                inverse = np.linalg.solve(ridge, centered.T)
                weights = inverse @ (y - y.mean(axis=0))
                intercept = y.mean(axis=0) - matrix.mean(axis=0) @ weights
                residuals = held_out_errors(
                    centered, inverse, matrix @ weights + intercept - y, pairs, sections
                ).reshape(n, sections, 2)
                error = np.linalg.norm(residuals, axis=2) / short[:, None]
                score = np.median(error) + np.quantile(error, 0.9)
                if len(pairs):
                    if all(
                        error[indices].mean() >= center_error[s]
                        for s, indices in by_screen.items()
                    ):
                        continue
                    # A constant local offset cancels. Penalize a collapsed,
                    # reversed or exaggerated step between adjacent controls.
                    a, b = pairs.T
                    shift = np.linalg.norm(residuals[b] - residuals[a], axis=2)
                    score += np.median(shift / short[a, None])
                if score >= best:
                    continue
                best = score
                fit_error = {}
                for screen, indices in by_screen.items():
                    fit_error[screen.name] = np.quantile(
                        abs(residuals[indices]), 0.75, axis=(0, 1)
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
        return replace(self, intercept=self.intercept + delta, checks={}, targets={})

    def check_pairs(self, samples):
        """Test relative motion and absolute accuracy on fresh pairs independently.

        Both halves of the hold must agree. A single good median can hide
        drift between the beginning and end of the hold.
        """
        pairs = pair_indices(samples)
        shifts = landed = 0
        for a, b in pairs:
            errors = []
            for p in (samples[a], samples[b]):
                features = [p.features, *p.sections(2)]
                estimates = np.array([self.estimate(f) for f in features])
                if not all(
                    p.screen.contains(*xy) and self.in_range(f)
                    for xy, f in zip(estimates, features)
                ):
                    break
                errors.append(estimates - p.point)
            else:
                if (
                    np.linalg.norm(errors[1] - errors[0], axis=1).max()
                    < PAIR_SPACING / 2
                ):
                    shifts += 1
                if np.linalg.norm(errors, axis=2).max() < PAIR_SPACING / 2:
                    landed += 1
        return len(pairs), shifts, landed

    def validate(self, samples):
        checks = {}
        targets = {}
        for s in {p.screen for p in samples}:
            display = [p for p in samples if p.screen == s]
            points = [p for p in display if not p.pair]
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
            # Keep only the five normalized check locations for the review
            # and idle display map. No camera features or frames are saved.
            targets[s.name] = [
                {
                    "u": p.u,
                    "v": p.v,
                    "x": float((x - s.x) / s.width),
                    "y": float((y - s.y) / s.height),
                    "hit": bool(s.contains(x, y) and self.in_range(p.features)),
                    "error": round(float(error)),
                }
                for p, (x, y), error in zip(points, predicted, distances, strict=True)
            ]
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
                sum(t["hit"] for t in targets[s.name]),
                len(points),
                *map(float, radii),
                float(np.quantile(noise, 0.8)) if noise else 0.0,
                *self.check_pairs(display),
            )
        if self.fit_error.keys() != checks.keys():
            raise ValueError("The display layout changed. Run calibration again.")
        return replace(self, checks=checks, targets=targets)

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
        checks, errors, targets = {}, {}, {}
        for screen in screens:
            name = screen.name
            errors[name] = array(data["fit_error"][name], (2,)).tolist()
            check = Accuracy(**data["checks"][name])
            numbers = array(list(asdict(check).values()), (10,))
            if (
                np.any(numbers < 0)
                or any(
                    type(n) is not int
                    for n in (check.pairs, check.shifts, check.landed)
                )
                or max(check.shifts, check.landed) > check.pairs
                or check.hits > check.total
                or check.median > check.p90
                or min(check.rx, check.ry) < 10
            ):
                raise ValueError("Invalid calibration accuracy")
            checks[name] = check
            # Older maps have only aggregate accuracy. Ignore a malformed
            # optional illustration without invalidating a usable map.
            rows = data.get("targets")
            if isinstance(rows, dict) and valid_targets(rows.get(name), check):
                targets[name] = rows[name]
        return cls(
            basis=basis,
            **args,
            weights=array(data["weights"], (size, 2)),
            intercept=array(data["intercept"], (2,)),
            fit_error=errors,
            checks=checks,
            targets=targets,
        )
