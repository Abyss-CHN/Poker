"""Interactive frozen-screen rectangle selection for PyQt6."""

from typing import Optional

from PyQt6.QtCore import QPoint, QRect, Qt, pyqtSignal
from PyQt6.QtGui import QColor, QGuiApplication, QKeyEvent, QMouseEvent, QPainter, QPen, QPixmap
from PyQt6.QtWidgets import QWidget

from .models import DisplaySignature, ScreenRegion

MIN_REGION_SIZE = 12


def normalize_points(first: QPoint, second: QPoint) -> QRect:
    """Build an inclusive, normalized rectangle from any drag direction."""
    return QRect(first, second).normalized()


def virtual_geometry() -> QRect:
    screens = QGuiApplication.screens()
    if not screens:
        raise RuntimeError("no screen is available")
    geometry = QRect(screens[0].geometry())
    for screen in screens[1:]:
        geometry = geometry.united(screen.geometry())
    return geometry


def current_display_signature() -> DisplaySignature:
    geometry = virtual_geometry()
    screens = QGuiApplication.screens()
    scale = max((screen.devicePixelRatio() for screen in screens), default=1.0)
    screen_descriptors = tuple(
        sorted(
            f"{screen.name()}|{screen.geometry().x()},{screen.geometry().y()},"
            f"{screen.geometry().width()},{screen.geometry().height()}|"
            f"{screen.devicePixelRatio():.6f}|{screen.physicalSize().width():.3f},"
            f"{screen.physicalSize().height():.3f}"
            for screen in screens
        )
    )
    return DisplaySignature(
        geometry.width(),
        geometry.height(),
        scale,
        geometry.x(),
        geometry.y(),
        screen_descriptors,
    )


class RegionSelector(QWidget):
    """Top-level overlay that emits an absolute logical screen rectangle."""

    selected = pyqtSignal(object)
    cancelled = pyqtSignal()

    def __init__(self, frozen_desktop: QPixmap, geometry: Optional[QRect] = None) -> None:
        super().__init__(None)
        self.desktop_geometry = QRect(geometry or virtual_geometry())
        self.frozen_desktop = frozen_desktop
        self.start_point: Optional[QPoint] = None
        self.end_point: Optional[QPoint] = None
        self._committed = False
        self._cancel_emitted = False
        self.setWindowFlags(
            Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint
            | Qt.WindowType.Tool
        )
        self.setMouseTracking(True)
        self.setCursor(Qt.CursorShape.CrossCursor)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setGeometry(self.desktop_geometry)

    @property
    def selection_rect(self) -> QRect:
        if self.start_point is None or self.end_point is None:
            return QRect()
        return normalize_points(self.start_point, self.end_point)

    def showEvent(self, event) -> None:
        super().showEvent(event)
        self.activateWindow()
        self.setFocus()

    def paintEvent(self, event) -> None:
        del event
        painter = QPainter(self)
        painter.drawPixmap(self.rect(), self.frozen_desktop)
        painter.fillRect(self.rect(), QColor(0, 0, 0, 105))
        rectangle = self.selection_rect
        if rectangle.isValid():
            source = rectangle.intersected(self.rect())
            painter.drawPixmap(source, self.frozen_desktop, source)
            painter.setPen(QPen(QColor(0, 180, 255), 2))
            painter.drawRect(rectangle)
            painter.fillRect(rectangle, QColor(0, 180, 255, 32))

    def mousePressEvent(self, event: QMouseEvent) -> None:
        if event.button() == Qt.MouseButton.RightButton:
            self._cancel()
            return
        if event.button() == Qt.MouseButton.LeftButton:
            self.start_point = event.position().toPoint()
            self.end_point = self.start_point
            self.update()

    def mouseMoveEvent(self, event: QMouseEvent) -> None:
        if self.start_point is not None:
            self.end_point = event.position().toPoint()
            self.update()

    def mouseReleaseEvent(self, event: QMouseEvent) -> None:
        if event.button() != Qt.MouseButton.LeftButton or self.start_point is None:
            return
        self.end_point = event.position().toPoint()
        rectangle = self.selection_rect.intersected(self.rect())
        if rectangle.width() < MIN_REGION_SIZE or rectangle.height() < MIN_REGION_SIZE:
            self.start_point = None
            self.end_point = None
            self.update()
            return
        region = ScreenRegion(
            self.desktop_geometry.x() + rectangle.x(),
            self.desktop_geometry.y() + rectangle.y(),
            rectangle.width(),
            rectangle.height(),
        )
        self._committed = True
        self.selected.emit(region)
        self.close()

    def closeEvent(self, event) -> None:
        if not self._committed and not self._cancel_emitted:
            self._cancel_emitted = True
            self.cancelled.emit()
        super().closeEvent(event)

    def keyPressEvent(self, event: QKeyEvent) -> None:
        if event.key() == Qt.Key.Key_Escape:
            self._cancel()
            return
        super().keyPressEvent(event)

    def _cancel(self) -> None:
        if not self._cancel_emitted:
            self._cancel_emitted = True
            self.cancelled.emit()
        self.close()
