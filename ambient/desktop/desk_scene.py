"""A camera-free scene built from the current logical display rectangles."""

import numpy as np

from .splats import Cloud

# World units are relative to the span of the displays, not physical sizes.
STEP = 1 / 420


def axis(length):
    return np.linspace(0, length, max(2, round(length / STEP)), dtype=np.float32)


def wallpaper(x, y):
    """Continue the Workspace wave across the whole display array."""
    wave = y - 0.53 - 0.13 * np.sin(8 * x) + 0.065 * np.cos(14 * x)
    band = np.exp(-((wave / (0.19 + 0.09 * np.sin(15 * x))) ** 2))
    thread = (0.5 + 0.5 * np.cos(190 * wave + 6 * np.sin(9 * x))) ** 3
    glow = np.exp(-((wave + 0.09) ** 2) * 145)
    return (
        np.array([16, 41, 55])
        + (1 - y[:, :, None]) * (15, 27, 27)
        + (band * (0.26 + 0.84 * thread) + glow * 0.57)[:, :, None] * (114, 156, 128)
    )


class Desk:
    def __init__(self):
        self.parts = []
        self.colors = []
        self.feet = []

    def add(self, x, y, z, rgb):
        points = np.stack(np.broadcast_arrays(x, y, z), axis=-1)
        self.parts.append(points.reshape(-1, 3))
        self.colors.append(np.broadcast_to(rgb, points.shape).reshape(-1, 3))

    def block(self, x, y, z, w, h, d, top, front, edge):
        """Sample the top, front and two sides of a box facing the viewer."""
        u, v, t = axis(w) + x, axis(h) + y, axis(d) + z
        self.add(u, y, t[:, None], top)
        if front:
            self.add(u, v[:, None], z, front)
        for side in (x, x + w):
            self.add(side, v[:, None], t, edge)

    def table(self, width, y):
        x, z = np.meshgrid(axis(width) - width / 2, axis(0.54) - 0.405)
        # Remove occluded table samples so fine objects don't show through.
        glow = np.exp(-((x * 2) ** 2 + ((z + 0.05) * 5) ** 2))
        mouse = ((x - 0.247) / 0.035) ** 2 + ((z + 0.24) / 0.054) ** 2
        covered = mouse < 1
        shade = 0.28 * np.exp(-0.7 * mouse)
        for cx, cz, w, d in [*self.feet, (-0.024, -0.253, 0.36, 0.134)]:
            dx, dz = np.abs(x - cx) - w / 2, np.abs(z - cz) - d / 2
            covered |= (dx < 0) & (dz < 0)
            shade += 0.29 * np.exp(-55 * (dx.clip(0) + dz.clip(0)))
        tone = (0.39 + 0.45 * glow - shade)[~covered, None]
        self.add(x[~covered], y, z[~covered], tone * (80, 127, 131))
        self.add(x[0], y + axis(0.022)[:, None], z.min(), (43, 68, 79))
        for side in (-width / 2, width / 2):
            self.add(side, y + axis(0.022), z[:, :1], (38, 54, 70))
        self.add(x[0], y, z.min(), (142, 182, 180))

        # Texture one continuous surface. The long key spans six columns.
        u, v = np.meshgrid(axis(0.36) - 0.005, axis(0.134) - 0.007)
        col, row = u / 0.025, v / 0.024
        space = (row < 1) & (col >= 3) & (col < 9)
        keys = ((col % 1 < 0.78) | space) & (v % 0.024 < 0.016)
        keys &= (row >= 0) & (row < 5) & (col >= 0) & (col < 14)
        accent = ((row >= 4) & (col < 1)) | ((row >= 2) & (row < 3) & (col >= 13))
        top = np.full((*keys.shape, 3), (34, 48, 61))
        top[keys] = (147, 178, 188)
        top[keys & accent] = (125, 255, 202)
        self.block(
            -0.204,
            y - 0.014,
            -0.32,
            0.36,
            0.014,
            0.134,
            top,
            (83, 106, 117),
            (66, 79, 92),
        )

        # Ellipsoid with a seam between the buttons and a lit scroll wheel.
        a, b = np.meshgrid(axis(0.07) - 0.035, axis(0.108) - 0.054)
        r = np.sqrt((1 - (a / 0.035) ** 2 - (b / 0.054) ** 2).clip(0))
        shell = (0.56 + 0.54 * r + 3 * a)[:, :, None] * (167, 194, 195)
        shell[(np.abs(a) < 0.002) & (b > 0)] = (50, 71, 81)
        shell[(np.abs(a) < 0.004) & (np.abs(b - 0.02) < 0.01)] = (118, 246, 197)
        m = r > 0
        self.add(0.247 + a[m], y - 0.028 * r[m], b[m] - 0.24, shell[m])

    def monitor(self, left, top, width, height, floor, canvas_width):
        x = left + width / 2
        bottom = top + height
        rim = min(0.009, 0.05 * min(width, height))
        base = min(0.15, width * 0.62)
        self.feet.append((x, 0.008, base, 0.12))
        self.block(
            x - 0.015,
            bottom,
            0.017,
            0.03,
            floor - bottom,
            0.026,
            (112, 138, 145),
            (104, 125, 135),
            (68, 91, 103),
        )
        self.block(
            x - base / 2,
            floor - 0.009,
            -0.052,
            base,
            0.009,
            0.12,
            (120, 145, 152),
            (62, 84, 94),
            (80, 98, 102),
        )
        self.block(
            left, top, 0, width, height, 0.027, (157, 184, 192), None, (75, 100, 115)
        )
        for side in (left, left + width - rim):
            self.add(side + axis(rim), top + axis(height)[:, None], 0, (56, 74, 82))
        for side in (top, bottom - rim):
            self.add(left + axis(width), side + axis(rim)[:, None], 0, (32, 48, 59))
        u, v = axis(width - 2 * rim), axis(height - 2 * rim)[:, None]
        rgb = wallpaper(0.5 + (u + left + rim) / canvas_width, v / (height - 2 * rim))
        self.add(left + rim + u, top + rim + v, -0.003, rgb)
        self.add(left + axis(width), top, 0, (190, 223, 220))
        self.add(x + axis(0.016) - 0.008, bottom - 0.004, -0.001, (184, 255, 220))
        return np.array(
            [
                (a, b, -0.003)
                for b in (top + rim, bottom - rim)
                for a in (left + rim, left + width - rim)
            ],
            dtype=np.float32,
        )


def display_cloud(screens):
    """Include gaps, negative origins, portrait outputs and stacked rows."""
    left, top = min(s.x for s in screens), min(s.y for s in screens)
    width = max(s.x + s.width for s in screens) - left
    height = max(s.y + s.height for s in screens) - top
    unit = max(width, height * 1.25)
    w, h = width / unit, height / unit
    span, floor = max(0.88, w + 0.18), h / 2 + 0.01
    desk = Desk()
    corners = {}
    for screen in screens:
        gap = min(0.005, min(screen.width, screen.height) / unit / 8)
        corners[screen.name] = desk.monitor(
            (screen.x - left) / unit - w / 2 + gap,
            (screen.y - top) / unit - h / 2 - 0.085 + gap,
            screen.width / unit - 2 * gap,
            screen.height / unit - 2 * gap,
            floor,
            w,
        )
    desk.table(span, floor)
    points = np.concatenate(desk.parts).astype(np.float32)
    colors = np.concatenate(desk.colors).clip(0, 255).astype(np.uint8)
    near = (0.14 - points[:, 2]) / 0.55
    return Cloud(points, colors, near, STEP, corners)
