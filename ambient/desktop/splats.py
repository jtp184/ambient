"""Small CPU renderer for the display diagram and single-view RGB-D scenes."""

from dataclasses import dataclass
from functools import cached_property
from math import cos, radians, sin

import numpy as np

# Far to near. Keep the ordering distinguishable by lightness as well as hue.
STOPS = np.array(
    [(37, 32, 83), (70, 83, 166), (28, 157, 168), (139, 233, 195), (255, 207, 124)],
    dtype=np.float32,
)
PALETTE = np.column_stack(
    [np.interp(np.linspace(0, 4, 256), range(5), channel) for channel in STOPS.T]
).astype(np.uint8)


def depth_color(near):
    return PALETTE[np.rint(255 * near).astype(np.uint8)]


def backproject(near):
    """Lift pixel centers into a pinhole camera, looking down positive Z.

    Focal length is one long edge. Bound disparity to a comfortable relief
    around the pivot at unit depth. Neither the focal length nor Z is metric.
    """
    height, width = near.shape
    u = np.arange(width, dtype=np.float32) + (0.5 - width / 2)
    v = np.arange(height, dtype=np.float32) + (0.5 - height / 2)
    z = 1 / (0.82 + 0.4 * near)
    scale = z / max(width, height)
    return np.stack((u * scale, v[:, None] * scale, z - 1), axis=-1)


@dataclass(frozen=True)
class View:
    width: int
    height: int
    yaw: float
    pitch: float
    zoom: float

    def project(self, points, distance):
        """Rotate around the scene center, then project to pixel coordinates."""
        x, y, z = points.T
        a, b = radians(self.yaw), radians(self.pitch)
        x, z = cos(a) * x + sin(a) * z, cos(a) * z - sin(a) * x
        y, z = cos(b) * y - sin(b) * z, cos(b) * z + sin(b) * y
        z += distance
        p = distance / z
        return x * p, y * p, z


def visible_samples(view, projected):
    """Keep the nearest sample per pixel for rendering and landmark visibility."""
    x, y, z = projected
    w, h = view.width, view.height
    keep = (x >= 0) & (x < w) & (y >= 0) & (y < h) & (z > 0)
    index = y[keep].astype(np.int32) * w + x[keep].astype(np.int32)
    depth = z[keep]
    # A cheap z-buffer also keeps the reverse side of a thin object hidden.
    closest = np.full(w * h, np.inf, np.float32)
    np.minimum.at(closest, index, depth)
    front = depth == closest[index]
    return np.flatnonzero(keep)[front], index[front], closest.reshape(h, w)


def splat(view, projected, rgb, sigma, visible=None):
    """Screen-space Gaussian splats with soft depth testing.

    Equal-size kernels let us scatter visible centers once, then convolve
    color and weight together. A nearer sample outweighs a farther one in
    overlapping tails. Coverage is independent of that visibility weight.
    """
    import cv2

    w, h = view.width, view.height
    samples, centers, _ = visible or visible_samples(view, projected)
    weights = np.exp(-26 * (projected[2][samples] - 1))
    field = np.zeros((h * w, 4), np.float32)
    field[centers, :3] = rgb[samples] * weights[:, None]
    field[centers, 3] = weights
    mass = np.zeros(h * w, np.float32)
    mass[centers] = 1
    sigma = min(5.0, max(0.65, sigma))
    kernel = 2 * round(2.6 * sigma) + 1
    shape = (kernel, kernel)
    filtered = cv2.GaussianBlur(field.reshape(h, w, 4), shape, sigma)
    mass = cv2.GaussianBlur(mass.reshape(h, w), shape, sigma)
    # Reuse the scatter buffer for the four planes instead of allocating
    # another full-size float image on every orbit step.
    r, g, b, weight = cv2.split(filtered, tuple(field.reshape(4, h, w)))
    # Avoid undefined RGB in fully transparent pixels (0/0 varies by OpenCV).
    np.maximum(weight, np.finfo(np.float32).tiny, out=weight)
    colors = [cv2.divide(c, weight, dtype=cv2.CV_8U) for c in (r, g, b)]
    opacity = cv2.convertScaleAbs(mass, alpha=255 * (8 * sigma**2))
    return cv2.merge((*colors, opacity))


@dataclass
class Cloud:
    points: np.ndarray
    rgb: np.ndarray
    near: np.ndarray
    spacing: float
    screens: dict

    def project(self, view):
        """Fit all visible surfaces before applying the user's zoom."""
        distance = 1.85 if self.screens else 1.0
        x, y, z = view.project(self.points, distance)
        left, right = x.min(), x.max()
        top, bottom = y.min(), y.max()
        scale = (
            0.91
            * view.zoom
            * min(
                view.width / max(0.01, right - left),
                view.height / max(0.01, bottom - top),
            )
        )

        def fit(u, v, d):
            return (
                (u - (left + right) / 2) * scale + view.width / 2,
                (v - (top + bottom) / 2) * scale + view.height / 2,
                d,
            )

        # Project the corners with the same transform as the splats. Include
        # Z so a moving gaze marker can be projected without a new render.
        quads = {}
        for name, corners in self.screens.items():
            u, v, d = fit(*view.project(corners, distance))
            quads[name] = np.column_stack((u / view.width, v / view.height, d)).tolist()
        return fit(x, y, z), scale * self.spacing, quads

    def render(self, view, *, depth=False, focus=None):
        projected, spacing, quads = self.project(view)
        colors = self.rgb
        if depth:
            z = projected[2]
            colors = depth_color((z.max() - z) / max(1e-6, np.ptp(z)))
        if focus is not None:
            colors = colors * emphasis(self.near, focus)[:, None]
        return splat(view, projected, colors, spacing * 0.68), quads


def emphasis(near, focus):
    """Dim layers outside the selected band without changing the depth map."""
    return 0.18 + 0.82 * np.exp(-0.5 * ((near - focus) / 0.095) ** 2)


def separate_edges(colors, near):
    """Keep a blurred depth boundary from turning into a veil of floating points."""
    import cv2

    window = np.ones((7, 7), np.uint8)
    low = cv2.erode(near, window)
    high = cv2.dilate(near, window)
    edges = high - low > 0.22

    # RGB often has a sharper edge than the depth estimate. Use the colors
    # on each side to break ties between the two candidate surfaces.
    def cost(mask):
        sums = cv2.boxFilter(
            np.dstack((colors * mask[:, :, None], mask)).astype(np.float32),
            -1,
            window.shape,
            normalize=False,
        )
        count = sums[:, :, 3:]
        mean = np.where(count > 0, sums[:, :, :3] / np.maximum(1, count), colors)
        return np.minimum(100, np.abs(mean - colors).mean(axis=2)), mean

    front, _ = cost(near >= high - 0.07)
    back, background = cost(near <= low + 0.07)
    closer = near + 0.004 * (back - front) > (low + high) / 2
    # Mixed background colors would otherwise leave a second silhouette.
    mixed = edges & ~closer & (back > 8)
    colors[mixed] = background[mixed]
    return np.where(edges, np.where(closer, high, low), near)


def background_layer(colors, near):
    """Extend visible far surfaces just behind depth discontinuities.

    A small change of viewpoint exposes parts of the background hidden in
    the input. Copy the nearest interior sample on the far side of an edge.
    Only fill the band that parallax can expose, with at most one extra
    sample per ray. These approximations never participate in picking.
    """
    import cv2

    indices = np.full(near.shape, -1, np.int32)
    flat = near.ravel()
    for level in (0.16, 0.32, 0.48, 0.64, 0.80):
        # Erosion keeps the colors of mixed edge pixels out of the back layer.
        background = cv2.erode((near <= level).astype(np.uint8), None)
        origins = np.flatnonzero(background)
        if not origins.size:
            continue
        distance, labels = cv2.distanceTransformWithLabels(
            1 - background, cv2.DIST_L2, 5, labelType=cv2.DIST_LABEL_PIXEL
        )
        source = origins[labels - 1]
        gap = near - flat[source]
        extend = (
            (indices < 0) & (gap > 0.13) & (distance < max(near.shape) * 0.15 * gap)
        )
        indices[extend] = source[extend]
    mask = indices >= 0
    chosen = indices[mask]
    layer = np.zeros_like(near)
    layer[mask] = flat[chosen]
    # Soften copied texture where it stretches behind a silhouette.
    fill = colors.copy()
    fill[mask] = colors.reshape(-1, 3)[chosen]
    smooth = cv2.GaussianBlur(fill, (9, 9), 2)
    return backproject(layer)[mask], smooth[mask], flat[chosen]


class Reconstruction:
    def __init__(self, rgb, near, marks=None):
        self.rgb, self.near = rgb, near
        self.marks = marks or {}
        self.last_view = None
        h, w = near.shape
        scale = min(1.0, 448 / max(w, h))
        self.size = max(1, round(w * scale)), max(1, round(h * scale))
        self.measured = self.size[0] * self.size[1]

    @cached_property
    def cloud(self):
        """Only build the 3D layers when the user first opens Splats."""
        import cv2

        # Sampling disparity at centers preserves foreground silhouettes.
        samples = cv2.resize(
            self.near, self.size, interpolation=cv2.INTER_NEAREST_EXACT
        )
        colors = cv2.resize(self.rgb, self.size, interpolation=cv2.INTER_AREA)
        samples = separate_edges(colors, samples)
        xyz, rgb, depth = background_layer(colors, samples)
        return Cloud(
            np.concatenate((backproject(samples).reshape(-1, 3), xyz)),
            np.concatenate((colors.reshape(-1, 3), rgb)),
            np.concatenate((samples.ravel(), depth)),
            1 / max(self.size),
            {},
        )

    def project(self, view):
        """Use the exact same projected centers for pixels, landmarks and picking."""
        if self.last_view != view:
            self.projection = self.cloud.project(view)
            self.visible = visible_samples(view, self.projection[0])
            self.last_view = view
        return self.projection

    def locate(self, u, v, view=None):
        """Map one normalized camera detection to this view and its relative depth."""
        if not (0 <= u < 1 and 0 <= v < 1):
            return None
        h, w = self.near.shape
        near = float(self.near[int(v * h), int(u * w)])
        if view is not None:
            (x, y, z), spacing, _ = self.project(view)
            w, h = self.size
            index = int(v * h) * w + int(u * w)
            col, row = int(x[index]), int(y[index])
            u = float(x[index] / view.width)
            v = float(y[index] / view.height)
            if not (0 <= u < 1 and 0 <= v < 1):
                return None
            # Hide a joint if rotation puts a nearer surface in front of it.
            r = max(1, round(spacing * 0.8))
            front = self.visible[2][
                max(0, row - r) : row + r + 1, max(0, col - r) : col + r + 1
            ]
            if z[index] - front.min() > 0.04:
                return None
        return [u, v, near]

    def landmarks(self, view=None):
        """Lift eye centers and each joint, keeping depth focus on the eyes or palm."""
        anchors = []
        for label, wire in self.marks.items():
            eyes = len(wire) == 2
            first, last = wire[0], wire[1 if eyes else 9]
            center = self.locate(
                (first[0] + last[0]) / 2, (first[1] + last[1]) / 2, view
            )
            if center is None:
                continue
            x, y, near = center
            anchors.append(
                {
                    "label": label,
                    "kind": "eyes" if eyes else "hand",
                    "x": x,
                    "y": y,
                    "near": near,
                    "points": [self.locate(u, v, view) for u, v in wire],
                }
            )
        return anchors

    def pick(self, mode, view, u, v):
        """Select the visible layer. Do not pick through holes or letterboxing."""
        if not (0 <= u < 1 and 0 <= v < 1):
            return None
        if mode != "splats":
            h, w = self.near.shape
            return float(self.near[int(v * h), int(u * w)])
        (x, y, z), spacing, _ = self.project(view)
        distance = (x - u * view.width) ** 2 + (y - v * view.height) ** 2
        close = np.flatnonzero(distance[: self.measured] < max(2, spacing) ** 2)
        if not close.size:
            return None
        best = close[np.argmin(z[close] + distance[close] * 0.005)]
        return float(self.cloud.near[best])

    def render(self, mode, view, focus=None):
        import cv2

        if mode == "splats":
            projected, spacing, _ = self.project(view)
            colors = self.cloud.rgb
            if focus is not None:
                colors = colors * emphasis(self.cloud.near, focus)[:, None]
            image = splat(view, projected, colors, spacing * 0.68, self.visible)
            # Antialias the cutoff where a foreground splat occludes a layer.
            return cv2.GaussianBlur(image, (3, 3), 0, dst=image)
        image = self.rgb if mode == "color" else depth_color(self.near)
        if focus is not None:
            amount = emphasis(self.near, focus)[:, :, None]
            if mode == "color":
                blurred = cv2.GaussianBlur(image, (0, 0), 6)
                image = image * amount + blurred * (1 - amount) * 0.5
            else:
                image = image * amount
            image = image.astype(np.uint8)
        return cv2.cvtColor(image, cv2.COLOR_RGB2RGBA)


def reconstruct(sample, estimator):
    picture, marks = sample
    width, height, pixels = picture
    rgb = np.frombuffer(pixels, np.uint8).reshape(height, width, 3)
    return Reconstruction(rgb, estimator(rgb), marks)


def preview(pipe, root, screens):
    """Render only on request. Keep the model and last RGB-D pair off the GUI."""
    import cv2

    cv2.setNumThreads(1)
    camera = focus = None
    anchors = []
    if screens:
        from .desk_scene import display_cloud

        desk = display_cloud(screens)
    else:
        from .depth import DepthEstimator

        estimator = DepthEstimator(root)
    pipe.send(("ready",))
    while (job := pipe.recv()) != "stop":
        settings, sample, selection = job
        mode, *parameters = settings
        view = View(*parameters)
        if sample:
            camera = reconstruct(sample, estimator)
            focus = None
        if camera:
            if isinstance(selection, tuple):
                focus = camera.pick(mode, view, *selection)
            elif selection is not None:
                focus = selection if selection >= 0 else None
            image = camera.render(mode, view, focus)
            anchors = camera.landmarks(view if mode == "splats" else None)
            count = len(camera.cloud.points) if mode == "splats" else 0
            quads = {}
        else:
            image, quads = desk.render(view, depth=mode == "depth")
            count = len(desk.points)
        height, width = image.shape[:2]
        pipe.send(
            (
                "rendered",
                (width, height, image.tobytes()),
                quads,
                anchors,
                count,
                focus,
            )
        )
        del image, job, sample
