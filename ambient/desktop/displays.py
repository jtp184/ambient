"""Discover the desktop and keep only the current in-memory alignment and lens images."""

import re

from PySide6.QtCore import QPoint
from PySide6.QtGui import QGuiApplication, QImage, QPainterPath, QRegion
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


class Images(QQuickImageProvider):
    def __init__(self):
        super().__init__(QQuickImageProvider.ImageType.Image)
        self.preview = self.lens = self.original = None
        self.version = self.lens_version = 0

    def requestImage(self, ident, size, requested_size):
        image = self.lens if ident.startswith("lens/") else self.preview
        if image is None:
            return QImage()
        size.setWidth(image.width())
        size.setHeight(image.height())
        return image

    def mirror(self, width, height, pixels):
        self.preview = QImage(
            pixels, width, height, width * 3, QImage.Format.Format_RGB888
        ).copy()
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
        ellipse = QRegion.RegionType.Ellipse
        outer = QRegion(1, 1, 36, 36, ellipse)
        inner = QRegion(7, 7, 24, 24, ellipse)
    else:
        w, h = window.width(), window.height()
        outer = QRegion(0, 0, w, h)
        inner = QRegion(3, 3, w - 6, h - 6)
    window.setMask(outer.subtracted(inner))
