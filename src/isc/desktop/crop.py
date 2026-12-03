"""Oriented-original crop interaction; preview scaling never changes saved coordinates."""

from dataclasses import replace

from PySide6.QtCore import QPointF, QRectF, Qt, Signal
from PySide6.QtGui import QColor, QPainter, QPen
from PySide6.QtWidgets import QWidget

from isc.core.models import CropRect
from isc.core.processing import largest_crop


class CropCanvas(QWidget):
    changed = Signal(object)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setMinimumSize(300, 240)
        self.setMouseTracking(True)
        self.image = None
        self.original_size = (1, 1)
        self.crop = CropRect(0, 0, 1, 1)
        self.ratio = None
        self.drag = None
        self.setAccessibleName("Crop on oriented original; drag inside to move or edges to resize")

    def set_image(self, image, original_size):
        self.image, self.original_size = image, original_size
        self.update()

    def reset_crop(self):
        self.crop = largest_crop(*self.original_size, self.ratio)
        self.changed.emit(self.crop)
        self.update()

    def image_rect(self):
        w, h = self.original_size
        scale = min(max(1, self.width() - 16) / w, max(1, self.height() - 16) / h)
        return QRectF(
            (self.width() - w * scale) / 2, (self.height() - h * scale) / 2, w * scale, h * scale
        )

    def crop_rect(self):
        r = self.image_rect()
        c = self.crop
        return QRectF(
            r.x() + c.x * r.width(),
            r.y() + c.y * r.height(),
            c.width * r.width(),
            c.height * r.height(),
        )

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.fillRect(self.rect(), QColor("#c7ccd4"))
        if self.image is not None:
            painter.drawImage(self.image_rect(), self.image)
        rect = self.crop_rect()
        painter.setPen(QPen(QColor("#ffbf32"), 2))
        painter.drawRect(rect)
        for point in (
            rect.topLeft(),
            rect.topRight(),
            rect.bottomLeft(),
            rect.bottomRight(),
            QPointF(rect.center().x(), rect.top()),
            QPointF(rect.center().x(), rect.bottom()),
            QPointF(rect.left(), rect.center().y()),
            QPointF(rect.right(), rect.center().y()),
        ):
            painter.fillRect(QRectF(point.x() - 4, point.y() - 4, 8, 8), QColor("#ffbf32"))

    def mousePressEvent(self, event):
        if event.button() != Qt.MouseButton.LeftButton:
            return
        p = event.position()
        rect = self.crop_rect()
        edges = ""
        if abs(p.x() - rect.left()) <= 10:
            edges += "l"
        elif abs(p.x() - rect.right()) <= 10:
            edges += "r"
        if abs(p.y() - rect.top()) <= 10:
            edges += "t"
        elif abs(p.y() - rect.bottom()) <= 10:
            edges += "b"
        if edges or rect.contains(p):
            self.drag = (p, self.crop, edges or "move")

    def mouseMoveEvent(self, event):
        if not self.drag:
            return
        start, old, edges = self.drag
        rect = self.image_rect()
        dx = (event.position().x() - start.x()) / rect.width()
        dy = (event.position().y() - start.y()) / rect.height()
        if edges == "move":
            self.crop = replace(
                old,
                x=max(0, min(1 - old.width, old.x + dx)),
                y=max(0, min(1 - old.height, old.y + dy)),
            )
        else:
            left, top, right, bottom = old.x, old.y, old.x + old.width, old.y + old.height
            if "l" in edges:
                left = max(0, min(right - 0.001, left + dx))
            if "r" in edges:
                right = min(1, max(left + 0.001, right + dx))
            if "t" in edges:
                top = max(0, min(bottom - 0.001, top + dy))
            if "b" in edges:
                bottom = min(1, max(top + 0.001, bottom + dy))
            width, height = right - left, bottom - top
            if self.ratio:
                normalized = self.ratio * self.original_size[1] / self.original_size[0]
                if edges in {"t", "b"}:
                    width = height * normalized
                else:
                    height = width / normalized
                # Anchor the opposite edge/corner, then shrink to remain inside the image.
                anchor_x = old.x + old.width if "l" in edges else old.x
                anchor_y = old.y + old.height if "t" in edges else old.y
                max_w = anchor_x if "l" in edges else 1 - anchor_x
                max_h = anchor_y if "t" in edges else 1 - anchor_y
                factor = min(1, max_w / width, max_h / height)
                width, height = width * factor, height * factor
                left = anchor_x - width if "l" in edges else anchor_x
                top = anchor_y - height if "t" in edges else anchor_y
            self.crop = CropRect(left, top, width, height)
        self.changed.emit(self.crop)
        self.update()

    def mouseReleaseEvent(self, event):
        self.drag = None
