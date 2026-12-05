"""Graphical slot interaction; local and browser transport interpretation is shared."""

from pathlib import Path

from PySide6.QtCore import QEvent, QPoint, QRectF, QSize, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QIcon, QPainter, QPen, QPixmap, QPolygon
from PySide6.QtWidgets import QFrame, QHBoxLayout, QLabel, QStyle, QToolButton, QVBoxLayout

from isc.core.models import SlotId


class CardPreview(QLabel):
    """Existing thumbnail plus an optional, noninteractive saved-crop outline."""

    def __init__(self):
        super().__init__("Drop one local image\nor use Browse")
        self.manual_crop = None
        self.show_crop = False

    def image_rect(self):
        pixmap = self.pixmap()
        if pixmap is None or pixmap.isNull():
            return QRectF()
        size = pixmap.deviceIndependentSize()
        area = self.contentsRect()
        return QRectF(
            area.x() + (area.width() - size.width()) / 2,
            area.y() + (area.height() - size.height()) / 2,
            size.width(),
            size.height(),
        )

    def crop_rect(self):
        image = self.image_rect()
        crop = self.manual_crop
        if not crop or image.isEmpty():
            return QRectF()
        return QRectF(
            image.x() + crop.x * image.width(),
            image.y() + crop.y * image.height(),
            crop.width * image.width(),
            crop.height * image.height(),
        )

    def paintEvent(self, event):
        super().paintEvent(event)
        rect = self.crop_rect()
        if not self.show_crop or rect.isEmpty():
            return
        painter = QPainter(self)
        painter.setClipRect(self.contentsRect())
        painter.setPen(QPen(QColor("#182230"), 4))
        painter.drawRect(rect)
        painter.setPen(QPen(QColor("#ffbf32"), 2))
        painter.drawRect(rect)


class SlotCard(QFrame):
    browse_requested = Signal(object)
    clear_requested = Signal(object)
    file_dropped = Signal(object, object)
    web_dropped = Signal(object, object)
    processing_requested = Signal(object)
    add_requested = Signal(object)
    drop_rejected = Signal(str)

    def __init__(self, slot: SlotId, label: str, context: str, parent=None, *, description=None):
        super().__init__(parent)
        self.slot = slot
        self.setObjectName("slot-card")
        self.setProperty("slotId", f"{slot.set_id}/{slot.image_type_id}/{slot.index}")
        self.setAcceptDrops(True)
        self.setMinimumWidth(240)
        self.setMaximumWidth(360)
        layout = QVBoxLayout(self)
        self.heading = QLabel(f"{label} · {slot.index}")
        self.heading.setObjectName("slot-title")
        self.heading.setWordWrap(True)
        heading_row = QHBoxLayout()
        heading_row.addWidget(self.heading, 1)
        self.processing_button = QToolButton()
        self.processing_button.setIcon(
            self.style().standardIcon(QStyle.StandardPixmap.SP_FileDialogDetailedView)
        )
        self.processing_button.setToolTip(
            "Crop, compare output and override removal/model for this image"
        )
        self.processing_button.setAccessibleName(f"Edit output processing: {label} {slot.index}")
        self.processing_button.clicked.connect(lambda: self.processing_requested.emit(self.slot))
        self.browse_button = QToolButton()
        self.browse_button.setIcon(self.style().standardIcon(QStyle.StandardPixmap.SP_DirOpenIcon))
        self.browse_button.setAccessibleName(f"Browse image: {label} {slot.index}")
        self.browse_button.setToolTip("Browse or replace image")
        self.browse_button.clicked.connect(lambda: self.browse_requested.emit(self.slot))
        self.clear_button = QToolButton()
        self.clear_button.setIcon(
            self.style().standardIcon(QStyle.StandardPixmap.SP_DialogDiscardButton)
        )
        self.clear_button.setAccessibleName(f"Clear assignment: {label} {slot.index}")
        self.clear_button.setToolTip("Clear assignment (keeps source file)")
        self.clear_button.setEnabled(False)
        self.clear_button.clicked.connect(lambda: self.clear_requested.emit(self.slot))
        for button in (self.browse_button, self.clear_button):
            button.setIconSize(QSize(16, 16))
            button.setFixedSize(28, 28)
            heading_row.addWidget(button)
        self.description_button = None
        self.description = None
        if description:
            self.description_button = QToolButton()
            self.description_button.setObjectName("description-toggle")
            self.description_button.setIcon(
                self.style().standardIcon(QStyle.StandardPixmap.SP_MessageBoxInformation)
            )
            self.description_button.setCheckable(True)
            self.description_button.setIconSize(QSize(16, 16))
            self.description_button.setFixedSize(28, 28)
            self.description_button.setToolTip("Show or hide description")
            self.description_button.setAccessibleName(f"Show description: {label} {slot.index}")
            heading_row.addWidget(self.description_button)
        heading_row.addWidget(self.processing_button)
        self.add_button = QToolButton()
        self.add_button.setText("+")
        self.add_button.setFixedSize(28, 28)
        self.add_button.setAccessibleName(f"Add another {label} slot")
        self.add_button.setToolTip(f"Add another {label} slot")
        self.add_button.clicked.connect(lambda: self.add_requested.emit(self.slot))
        self.add_button.hide()
        heading_row.addWidget(self.add_button)
        layout.addLayout(heading_row)
        self.context = QLabel(context)
        self.context.setWordWrap(True)
        layout.addWidget(self.context)
        if description:
            self.description = QLabel(description)
            self.description.setObjectName("field-description")
            self.description.setTextFormat(Qt.TextFormat.PlainText)
            self.description.setWordWrap(True)
            self.description.setTextInteractionFlags(
                Qt.TextInteractionFlag.TextSelectableByMouse
                | Qt.TextInteractionFlag.TextSelectableByKeyboard
            )
            self.description.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
            self.description.setStyleSheet("padding: 6px; background: #e4ecfa; border-radius: 4px;")
            self.description.hide()
            layout.addWidget(self.description)
            self.description_button.toggled.connect(self.description.setVisible)
            self.description_button.toggled.connect(
                lambda expanded: self.description_button.setAccessibleName(
                    f"{'Hide' if expanded else 'Show'} description: {label} {slot.index}"
                )
            )
        self.preview = CardPreview()
        self.preview.setObjectName("image-preview")
        self.preview.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.preview.setMinimumSize(210, 150)
        self.crop_indicator = QToolButton(self.preview)
        badge = QPixmap(18, 18)
        badge.fill(Qt.GlobalColor.transparent)
        painter = QPainter(badge)
        painter.setPen(QPen(QColor("#204d86"), 2))
        painter.drawPolyline(QPolygon([QPoint(5, 1), QPoint(5, 13), QPoint(17, 13)]))
        painter.drawPolyline(QPolygon([QPoint(1, 5), QPoint(13, 5), QPoint(13, 17)]))
        painter.end()
        self.crop_indicator.setIcon(QIcon(badge))
        self.crop_indicator.setIconSize(QSize(18, 18))
        self.crop_indicator.setCheckable(True)
        self.crop_indicator.toggled.connect(self._toggle_crop)
        self.crop_indicator.setFixedSize(26, 26)
        self.crop_indicator.move(8, 8)
        self.crop_indicator.setStyleSheet(
            "background: #f4f7fc; border: 1px solid #aebdd2; border-radius: 3px;"
        )
        self.crop_indicator.setToolTip("Manual crop configured")
        self.crop_indicator.setAccessibleName("Manual crop configured")
        self.crop_indicator.hide()
        layout.addWidget(self.preview)
        self.source = QLabel("No image assigned")
        self.source.setWordWrap(True)
        layout.addWidget(self.source)
        self.destination = QLabel("Destination pending")
        self.destination.setObjectName("destination-name")
        self.destination.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        self.destination.setWordWrap(True)
        layout.addWidget(self.destination)
        self.feedback = QLabel("")
        self.feedback.setWordWrap(True)
        self.feedback.setObjectName("slot-feedback")
        layout.addWidget(self.feedback)
        status_row = QHBoxLayout()
        self.processing_info = QLabel()
        self.processing_info.setWordWrap(True)
        self.processing_info.setTextFormat(Qt.TextFormat.PlainText)
        status_row.addWidget(self.processing_info, 1)
        self.status_details_button = QToolButton()
        self.status_details_button.setText("…")
        self.status_details_button.setCheckable(True)
        self.status_details_button.setToolTip("Show source and predicted output details")
        self.status_details_button.setAccessibleName(
            f"Source and predicted output details: {label} {slot.index}"
        )
        status_row.addWidget(self.status_details_button)
        layout.addLayout(status_row)
        self.status_details = QLabel()
        self.status_details.setTextFormat(Qt.TextFormat.PlainText)
        self.status_details.setWordWrap(True)
        self.status_details.setTextInteractionFlags(
            Qt.TextInteractionFlag.TextSelectableByMouse
            | Qt.TextInteractionFlag.TextSelectableByKeyboard
        )
        self.status_details.hide()
        self.status_details_button.toggled.connect(self.status_details.setVisible)
        layout.addWidget(self.status_details)
        self._height_timer = QTimer(self)
        self._height_timer.setSingleShot(True)
        self._height_timer.timeout.connect(self._fit_height)
        self._height_timer.start(0)

    def set_crop(self, crop):
        changed = crop != self.preview.manual_crop
        self.preview.manual_crop = crop
        if changed:
            self.crop_indicator.setChecked(crop is not None)
        self.crop_indicator.setVisible(crop is not None)
        self.preview.update()

    def _toggle_crop(self, shown):
        self.preview.show_crop = shown
        action = "Hide" if shown else "Show"
        text = f"Manual crop configured — {action} crop rectangle"
        self.crop_indicator.setToolTip(text)
        self.crop_indicator.setAccessibleName(text)
        self.preview.update()

    def _fit_height(self):
        layout = self.layout()
        height = max(layout.minimumSize().height(), layout.totalHeightForWidth(self.width()))
        self.setMinimumHeight(height)

    def event(self, event):
        result = super().event(event)
        if event.type() in {QEvent.Type.LayoutRequest, QEvent.Type.Resize} and hasattr(
            self, "_height_timer"
        ):
            self._height_timer.start(0)
        return result

    def dragEnterEvent(self, event):
        mime = event.mimeData()
        if (
            mime.hasUrls()
            or mime.hasImage()
            or mime.hasHtml()
            or mime.hasText()
            or any(fmt.startswith("image/") for fmt in mime.formats())
        ):
            event.acceptProposedAction()
        else:
            event.ignore()

    def dropEvent(self, event):
        from isc.desktop.drops import interpret_drop
        from isc.services.assets import AssetError

        self.last_drop_formats = tuple(event.mimeData().formats())
        try:
            source = interpret_drop(event.mimeData())
        except (AssetError, ValueError) as error:
            self.drop_rejected.emit(str(error))
            event.ignore()
            return
        if isinstance(source, Path):
            self.file_dropped.emit(self.slot, source)
        else:
            self.web_dropped.emit(self.slot, source)
        event.acceptProposedAction()
