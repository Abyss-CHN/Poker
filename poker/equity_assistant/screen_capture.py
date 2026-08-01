"""Screen capture backends for absolute virtual-desktop regions."""

from dataclasses import dataclass
from typing import Protocol

from PIL import Image, ImageGrab

from .models import ScreenRegion


class ScreenCaptureBackend(Protocol):
    def capture(self, region: ScreenRegion) -> Image.Image:
        """Capture an absolute screen region as a PIL image."""


class QtScreenCapture:
    """Capture in the same logical coordinate system used by the Qt selector.

    Each monitor segment is grabbed separately so mixed-DPI screens are mapped
    through their own QScreen instead of passing Qt logical coordinates to a
    physical-pixel Windows API.
    """

    def capture(self, region: ScreenRegion) -> Image.Image:
        from PIL.ImageQt import fromqimage
        from PyQt6.QtCore import QRect, Qt
        from PyQt6.QtGui import QGuiApplication, QImage, QPainter

        requested = QRect(region.x, region.y, region.width, region.height)
        canvas = QImage(region.width, region.height, QImage.Format.Format_RGBA8888)
        canvas.fill(Qt.GlobalColor.transparent)
        painter = QPainter(canvas)
        covered_area = 0
        for screen in QGuiApplication.screens():
            intersection = requested.intersected(screen.geometry())
            if intersection.isEmpty():
                continue
            local = intersection.translated(-screen.geometry().topLeft())
            pixmap = screen.grabWindow(
                0, local.x(), local.y(), local.width(), local.height()
            )
            destination = intersection.translated(-requested.topLeft())
            painter.drawPixmap(destination, pixmap, pixmap.rect())
            covered_area += intersection.width() * intersection.height()
        painter.end()
        if covered_area != region.width * region.height:
            raise ValueError("screen region lies outside the current virtual desktop")
        return fromqimage(canvas).convert("RGB")


class PillowScreenCapture:
    """Capture Windows virtual-desktop regions using Pillow."""

    def capture(self, region: ScreenRegion) -> Image.Image:
        return ImageGrab.grab(
            bbox=(region.x, region.y, region.right, region.bottom),
            all_screens=True,
        )


@dataclass
class StaticScreenCapture:
    """Deterministic capture backend used by tests and offline demos."""

    image: Image.Image
    virtual_origin_x: int = 0
    virtual_origin_y: int = 0

    def capture(self, region: ScreenRegion) -> Image.Image:
        left = region.x - self.virtual_origin_x
        top = region.y - self.virtual_origin_y
        right = left + region.width
        bottom = top + region.height
        if left < 0 or top < 0 or right > self.image.width or bottom > self.image.height:
            raise ValueError("screen region lies outside the static virtual desktop")
        return self.image.crop((left, top, right, bottom))
