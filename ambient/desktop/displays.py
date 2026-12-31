"""Discover the desktop and keep only the current in-memory preview and lens images."""

import re

from PySide6.QtCore import QPoint, Qt
from PySide6.QtGui import (
    QCursor,
    QGuiApplication,
    QImage,
    QPainterPath,
    QPainterPathStroker,
    QRegion,
)
from PySide6.QtQuick import QQuickImageProvider

from .actuation import i3
from .mapping import Screen


def screens():
    result = []
    for index, display in enumerate(QGuiApplication.screens(), 1):
        rect = display.geometry()
        name = display.name() or f"Display-{index}"
        if not re.fullmatch(r"[A-Za-z0-9_-]+", name):
            name = f"Display-{index}"
        result.append(Screen(name, rect.x(), rect.y(), rect.width(), rect.height()))
    if len(result) == 1 and QGuiApplication.platformName() == "xcb":
        # i3 can split a single X11 head into several logical outputs.
        try:
            physical = [o for o in i3("get_outputs") if o.get("active")]
            if (
                len(physical) > 1
                and QGuiApplication.primaryScreen().devicePixelRatio() == 1
            ):
                result = [Screen(o["name"], **o["rect"]) for o in physical]
        except (OSError, RuntimeError, ValueError, KeyError, TypeError):
            pass
    if not result or len({s.name for s in result}) != len(result):
        raise ValueError("Ambient needs uniquely named displays.")
    return sorted(result, key=lambda screen: (screen.x, screen.y))


def panel_geometry(displays, use_i3):
    """Center a quarter-area floating panel on the focused output."""
    focused = ""
    if use_i3:
        try:
            focused = next(
                (w["output"] for w in i3("get_workspaces") if w.get("focused")), ""
            )
        except (OSError, RuntimeError, ValueError, KeyError, TypeError):
            pass
    cursor = QCursor.pos()
    host = next((s for s in displays if s.name == focused), None)
    if not host:
        host = next(
            (s for s in displays if s.contains(cursor.x(), cursor.y())), displays[0]
        )
    width, height = host.width // 2, host.height // 2
    return {
        "width": width,
        "height": height,
        "x": host.x + (host.width - width) // 2,
        "y": host.y + (host.height - height) // 2,
    }


class Images(QQuickImageProvider):
    def __init__(self):
        super().__init__(QQuickImageProvider.ImageType.Image)
        self.preview = self.hands = self.lens = self.original = None
        self.version = self.hand_version = self.lens_version = 0
        self.workspace = None
        self.workspace_version = 0

    def requestImage(self, ident, size, requested_size):
        if ident.startswith("workspace/"):
            image = (
                self.workspace
                if ident == f"workspace/{self.workspace_version}"
                else None
            )
        elif ident.startswith("hands/"):
            image = self.hands
        else:
            image = self.lens if ident.startswith("lens/") else self.preview
        if image is None:
            return QImage()
        size.setWidth(image.width())
        size.setHeight(image.height())
        return image

    def mirror(self, width, height, pixels, *, hands=False, workspace=False):
        image = QImage(
            pixels, width, height, width * 3, QImage.Format.Format_RGB888
        ).copy()
        if workspace:
            self.workspace = image
            self.workspace_version += 1
        elif hands:
            self.hands = image
            self.hand_version += 1
        else:
            self.preview = image
            self.version += 1

    def capture(self, lens):
        display = QGuiApplication.screenAt(QPoint(lens.left, lens.top))
        if not display:
            raise ValueError("Display no longer connected.")
        rect = display.geometry()
        image = display.grabWindow(
            0, lens.left - rect.x(), lens.top - rect.y(), lens.width, lens.height
        )
        if image.isNull():
            raise ValueError("The precision lens needs X11 screen access.")
        self.original = image.toImage()

    def magnify(self, lens):
        if lens.parent:
            base = lens.parent
            sx = self.original.width() / base.width
            sy = self.original.height() / base.height
            self.lens = self.original.copy(
                round((lens.left - base.left) * sx),
                round((lens.top - base.top) * sy),
                round(lens.width * sx),
                round(lens.height * sy),
            )
        else:
            self.lens = self.original
        self.lens_version += 1

    def clear_lens(self):
        self.lens = self.original = None


def reticle_mask(size, status):
    """Keep the center dot and the live strokes on an uncomposited X11 desk."""
    c, r = size / 2, size * 0.4
    ellipse = QRegion.RegionType.Ellipse
    dot = QRegion(round(c) - 4, round(c) - 4, 8, 8, ellipse)
    if status == "hold":
        outer = QRegion(1, 1, size - 2, size - 2, ellipse)
        inner = QRegion(7, 7, size - 14, size - 14, ellipse)
        return outer.subtracted(inner).united(dot)
    path = QPainterPath()
    for i in range(4):
        if status == "lost":
            dx = (1 if i % 2 else -1) * r / 2**0.5
            dy = (1 if i < 2 else -1) * r / 2**0.5
            path.moveTo(c + dx * 0.55, c + dy * 0.55)
            path.lineTo(c + dx, c + dy)
        else:
            path.arcMoveTo(c - r, c - r, 2 * r, 2 * r, 90 * i - 19)
            path.arcTo(c - r, c - r, 2 * r, 2 * r, 90 * i - 19, 38)
    outline = QPainterPathStroker()
    outline.setCapStyle(Qt.RoundCap)
    outline.setWidth(6)
    for polygon in outline.createStroke(path).toFillPolygons():
        dot = dot.united(QRegion(polygon.toPolygon()))
    return dot


def overlay_mask(window):
    # X11 without a compositor displays transparent window backgrounds as
    # opaque rectangles. Shape the outside of controls and leave targets clear.
    if window.objectName() in ("dock", "status"):
        radius = min(18, window.height() / 2)
        path = QPainterPath()
        path.addRoundedRect(0, 0, window.width(), window.height(), radius, radius)
        window.setMask(QRegion(path.toFillPolygon().toPolygon()))
        return
    if window.objectName() == "marker":
        window.setMask(reticle_mask(window.width(), window.property("markerStatus")))
        return
    w, h = window.width(), window.height()
    outer = QRegion(0, 0, w, h)
    inner = QRegion(3, 3, w - 6, h - 6)
    window.setMask(outer.subtracted(inner))
