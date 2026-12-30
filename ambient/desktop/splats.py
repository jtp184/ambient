"""Render and inspect the visible surfaces of one RGB-D camera exposure."""

from dataclasses import dataclass
from functools import cached_property
from math import cos, radians, sin

import numpy as np

# Bounds for relative inverse depth, in units of the orbit radius.
FAR, NEAR = 0.82, 1.22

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
    z = 1 / (FAR + (NEAR - FAR) * near)
    scale = z / max(width, height)
    return np.stack((u * scale, v[:, None] * scale, z - 1), axis=-1)


@dataclass(frozen=True)
class View:
    width: int
    height: int
    yaw: float
    pitch: float
    zoom: float

    def project(self, points):
        """Rotate around the scene center, then project to pixel coordinates."""
        x, y, z = points.T
        a, b = radians(self.yaw), radians(self.pitch)
        x, z = cos(a) * x + sin(a) * z, cos(a) * z - sin(a) * x
        y, z = cos(b) * y - sin(b) * z, cos(b) * z + sin(b) * y
        z += 1
        return x / z, y / z, z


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
    """Accumulate projected Gaussian footprints with soft depth testing.

    Group similar radii so each group only needs one separable convolution.
    A nearer sample outweighs a farther one in overlapping tails. Opacity
    comes from coverage independently of those visibility weights.
    """
    import cv2

    w, h = view.width, view.height
    samples, centers, _ = visible or visible_samples(view, projected)
    weights = np.exp(-26 * (projected[2][samples] - 1))
    # At nearly 1:1 scale, rounding can put adjacent centers two pixels
    # apart. A minimum footprint covers the gap without extending geometry.
    radii = np.broadcast_to(sigma, projected[2].shape)[samples].clip(0.75, 6)
    # Quantize to quarter-octaves, averaging within each occupied band.
    groups = np.rint(4 * np.log2(radii)).astype(np.int8)
    field = np.zeros((h, w, 4), np.float32)
    mass = np.zeros((h, w), np.float32)
    for group in np.unique(groups):
        take = groups == group
        radius = float(np.mean(radii[take]))
        kernel = 2 * round(2.6 * radius) + 1
        shape = (kernel, kernel)
        index = centers[take]
        # GaussianBlur normalizes to unit area. Scale by area to give each
        # sample the same peak opacity as its footprint grows or shrinks.
        area = 10 * radius**2
        weight = weights[take] * area
        colors = np.zeros((h * w, 4), np.float32)
        colors[index, :3] = rgb[samples[take]] * weight[:, None]
        colors[index, 3] = weight
        coverage = np.zeros(h * w, np.float32)
        coverage[index] = area
        field += cv2.GaussianBlur(colors.reshape(h, w, 4), shape, radius)
        mass += cv2.GaussianBlur(coverage.reshape(h, w), shape, radius)
    r, g, b, weight = cv2.split(field)
    np.maximum(weight, np.finfo(np.float32).tiny, out=weight)
    channels = [cv2.divide(c, weight, dtype=cv2.CV_8U) for c in (r, g, b)]
    return cv2.merge((*channels, cv2.convertScaleAbs(mass, alpha=255)))


@dataclass
class Cloud:
    points: np.ndarray
    rgb: np.ndarray
    near: np.ndarray
    size: tuple

    @cached_property
    def bounds(self):
        """Fit the full camera frustum so moving subjects cannot reframe a live view."""
        w, h = self.size
        f = max(w, h)
        return np.array(
            [
                (x * z / f, y * z / f, z - 1)
                for x in (-w / 2, w / 2)
                for y in (-h / 2, h / 2)
                for z in (1 / FAR, 1 / NEAR)
            ],
            np.float32,
        )

    @cached_property
    def radius(self):
        # Give each sample a spherical Gaussian covering the local source
        # pixel footprint. It grows with distance along the camera ray.
        return 0.57 * (self.points[:, 2] + 1) / max(self.size)

    def project(self, view):
        u, v, _ = view.project(self.bounds)
        scale = 0.95 * view.zoom * min(view.width / np.ptp(u), view.height / np.ptp(v))
        x, y, z = view.project(self.points)
        x = (x - (u.min() + u.max()) / 2) * scale + view.width / 2
        y = (y - (v.min() + v.max()) / 2) * scale + view.height / 2
        sigma = self.radius * scale / z
        return (x, y, z), scale / max(self.size), sigma


@dataclass
class Surface(Cloud):
    """One sample per camera ray, with shallow relief for the orbit view."""

    detail: np.ndarray

    @cached_property
    def light(self):
        """Local surface slopes for a subtle sidelight as the view turns."""
        import cv2

        smooth = cv2.GaussianBlur(self.detail, (0, 0), 2.2)
        return tuple(
            cv2.Sobel(smooth, -1, dx, dy, scale=max(self.size) * 0.05)
            .ravel()
            .clip(-1, 1)
            * self.near
            for dx, dy in ((1, 0), (0, 1))
        )

    @cached_property
    def clean(self):
        """Remove foreground fringes from the receding side of depth edges."""
        import cv2

        w, h = self.size
        near = self.near.reshape(h, w)
        mask = cv2.dilate(near, np.ones((9, 9), np.uint8)) - near > 0.22
        rgb = self.rgb.reshape(h, w, 3)
        weight = np.exp(-12 * near)
        valid = weight * ~mask
        sums = cv2.GaussianBlur(np.dstack((rgb * valid[..., None], valid)), (19, 19), 4)
        replace = mask & (sums[..., 3] > 0.015 * weight)
        colors = rgb.copy()
        colors[replace] = np.rint(sums[replace, :3] / sums[replace, 3:])
        return colors.reshape(-1, 3)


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
        return np.minimum(100, np.abs(mean - colors).mean(axis=2))

    front = cost(near >= high - 0.07)
    back = cost(near <= low + 0.07)
    closer = near + 0.004 * (back - front) > (low + high) / 2
    return np.where(edges, np.where(closer, high, low), near)


def relief(near):
    """Strengthen shallow curves without pulling silhouettes into the background."""
    import cv2

    # A single global disparity scale gives most of its range to the jump
    # from a face to the room. Boost small, coherent variations *within*
    # a surface separately. Keep the original map for picking and focus.
    broad = cv2.bilateralFilter(near, 19, 0.075, 7)
    detail = cv2.GaussianBlur(near - broad, (9, 9), 2).clip(-0.035, 0.035) * near
    return (near + detail).clip(0, 1), detail


def background(cloud):
    """Extend far colors a short way behind a nearer surface, on a coarse grid."""
    import cv2

    w, h = cloud.size
    size = max(1, w // 2), max(1, h // 2)
    near = cv2.resize(cloud.near.reshape(h, w), size)
    rgb = cv2.resize(cloud.clean.reshape(h, w, 3), size)
    # A normalized blur biased toward *far* samples avoids stretching
    # foreground colors across the opening when the camera orbits.
    weight = np.exp(-14 * near)
    field = np.dstack((rgb * weight[..., None], near * weight, weight))
    blur = cv2.GaussianBlur(field, (0, 0), max(1, max(size) * 0.046))
    far = blur[..., 3] / blur[..., 4]
    hidden = (near - far) > 0.06
    colors = blur[..., :3] / blur[..., 4:]
    return Cloud(backproject(far)[hidden], colors[hidden], far[hidden], size)


def fill_gaps(image, layer, view, focus, outline):
    """Composite a soft, translucent backing only under uncovered splats."""
    import cv2

    small = View(
        max(1, view.width // 4),
        max(1, view.height // 4),
        view.yaw,
        view.pitch,
        view.zoom,
    )
    projected, spacing, _ = layer.project(small)
    colors = layer.rgb
    if focus is not None:
        colors = colors * emphasis(layer.near, focus)[:, None]
    back = splat(small, projected, colors, max(1.2, spacing))
    back = cv2.resize(back, (view.width, view.height))
    inside = cv2.fillPoly(np.zeros(image.shape[:2], np.uint8), [outline], 1)
    holes = (image[..., 3] < 255) & (back[..., 3] > 0) & (inside > 0)
    front = image[holes].astype(np.float32)
    behind = back[holes].astype(np.float32)
    a = front[:, 3:]
    b = behind[:, 3:] * (1 - a / 255) * 0.985
    front[:, :3] = (front[:, :3] * a + behind[:, :3] * b) / (a + b)
    front[:, 3:] = a + b
    image[holes] = front


class Reconstruction:
    def __init__(self, rgb, near, marks=None):
        self.rgb, self.near = rgb, near
        self.marks = marks or {}
        self.last_view = None
        h, w = near.shape
        scale = min(1.0, 448 / max(w, h))
        self.size = max(1, round(w * scale)), max(1, round(h * scale))

    @cached_property
    def cloud(self):
        """One colored 3D Gaussian per observed ray, with no invented background."""
        import cv2

        # Sampling disparity at centers preserves foreground silhouettes.
        samples = cv2.resize(
            self.near, self.size, interpolation=cv2.INTER_NEAREST_EXACT
        )
        colors = cv2.resize(self.rgb, self.size, interpolation=cv2.INTER_AREA)
        samples = separate_edges(colors, samples)
        surface, detail = relief(samples)
        return Surface(
            backproject(surface).reshape(-1, 3),
            colors.reshape(-1, 3),
            samples.ravel(),
            self.size,
            detail,
        )

    @cached_property
    def backing(self):
        # Never part of the depth buffer, picking, focus or landmarks.
        return background(self.cloud)

    def outline(self, projected):
        """Clip the fill to the actual projected camera perimeter."""
        w, h = self.size
        edges = []
        for axis in projected[:2]:
            p = axis.reshape(h, w)
            edges.append(np.concatenate((p[0], p[:, -1], p[-1, ::-1], p[::-1, 0])))
        return np.column_stack(edges).astype(np.int32)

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
            near = float(self.cloud.near[index])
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
            points = [self.locate(u, v, view) for u, v in wire]
            if not any(points):
                continue
            # A zoomed fingertip can remain in view after the palm leaves
            # it. Keep visible joints but never offer a hidden focus target.
            x, y, near = center or (None, None, None)
            anchors.append(
                {
                    "label": label,
                    "kind": "eyes" if eyes else "hand",
                    "x": x,
                    "y": y,
                    "near": near,
                    "points": points,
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
        visible = self.visible[0]
        close = visible[distance[visible] < max(2, spacing) ** 2]
        if not close.size:
            return None
        best = close[np.argmin(z[close] + distance[close] * 0.005)]
        return float(self.cloud.near[best])

    def render(self, mode, view, focus=None):
        import cv2

        if mode == "splats":
            projected, _, sigma = self.project(view)
            colors = self.cloud.rgb
            orbit = view.yaw != 0 or view.pitch != 0
            if orbit:
                # Gentle view-dependent light on the local relief. Preserve
                # the camera colors straight on and on flat surfaces.
                dx, dy = self.cloud.light
                shade = 1 + 0.36 * (
                    sin(radians(view.yaw)) * dx - sin(radians(view.pitch)) * dy
                )
                colors = self.cloud.clean * shade[:, None]
            if focus is not None:
                colors = colors * emphasis(self.cloud.near, focus)[:, None]
            image = splat(view, projected, colors, sigma, self.visible)
            if orbit and len(self.backing.points):
                fill_gaps(image, self.backing, view, focus, self.outline(projected))
            return image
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


def reconstruct(sample, estimator, spatial=False):
    picture, marks = sample
    width, height, pixels = picture
    rgb = np.frombuffer(pixels, np.uint8).reshape(height, width, 3)
    scene = Reconstruction(rgb, estimator(rgb), marks)
    if spatial:
        _ = scene.backing, scene.cloud.light
    return scene


def preview(pipe, root):
    """One depth job may run alongside redraws of the displayed exposure."""
    from concurrent.futures import ThreadPoolExecutor

    import cv2

    from .depth import DepthEstimator

    cv2.setNumThreads(1)
    estimator = DepthEstimator(root)
    frames = {}
    pending = building = None
    pipe.send(("ready",))
    with ThreadPoolExecutor(max_workers=1) as inference:
        while True:
            if pending is not None:
                if pending.done():
                    frames[building] = (pending.result(), None)
                    pending = None
                    pipe.send(("estimated", building))
                elif not pipe.poll(0.008):
                    continue
            job = pipe.recv()
            if job == "stop":
                return
            if job[0] == "estimate":
                _, building, keep, sample, spatial = job
                # Pause can arrive during an estimate or even after rendering
                # starts. Keep the exact frame the panel is still showing.
                frames = {keep: frames[keep]} if keep in frames else {}
                pending = inference.submit(reconstruct, sample, estimator, spatial)
                del sample, job
                continue

            _, serial, settings, selection = job
            camera, focus = frames[serial]
            mode, *parameters = settings
            view = View(*parameters)
            if isinstance(selection, tuple):
                (source, *pose), u, v = selection
                focus = camera.pick(source, View(*pose), u, v)
            elif selection is not None:
                focus = selection if selection >= 0 else None
            frames[serial] = (camera, focus)
            image = camera.render(mode, view, focus)
            anchors = camera.landmarks(view if mode == "splats" else None)
            count = len(camera.cloud.points) if mode == "splats" else 0
            height, width = image.shape[:2]
            pipe.send(
                (
                    "rendered",
                    serial,
                    (width, height, image.tobytes()),
                    anchors,
                    count,
                    focus,
                )
            )
            del camera, image
