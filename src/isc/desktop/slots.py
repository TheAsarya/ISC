"""Graphical local-file slot interaction. Browser payload handling is deliberately absent."""

from pathlib import Path

from PySide6.QtCore import QSize, Qt, Signal
from PySide6.QtWidgets import QFrame, QHBoxLayout, QLabel, QStyle, QToolButton, QVBoxLayout

from isc.core.models import SlotId


class SlotCard(QFrame):
    browse_requested = Signal(object)
    clear_requested = Signal(object)
    file_dropped = Signal(object, object)
    drop_rejected = Signal(str)

    def __init__(self, slot: SlotId, label: str, context: str, parent=None):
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
        layout.addLayout(heading_row)
        self.context = QLabel(context)
        self.context.setWordWrap(True)
        layout.addWidget(self.context)
        self.preview = QLabel("Drop one local image\nor use Browse")
        self.preview.setObjectName("image-preview")
        self.preview.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.preview.setMinimumSize(210, 150)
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

    def dragEnterEvent(self, event):
        mime = event.mimeData()
        if mime.hasUrls() and all(url.isLocalFile() for url in mime.urls()):
            event.acceptProposedAction()
        else:
            event.ignore()

    def dropEvent(self, event):
        urls = event.mimeData().urls()
        if len(urls) != 1 or not urls[0].isLocalFile():
            self.drop_rejected.emit(
                "Drop exactly one local file onto a slot. "
                "Bulk and browser drops are not implemented."
            )
            event.ignore()
            return
        self.file_dropped.emit(self.slot, Path(urls[0].toLocalFile()))
        event.acceptProposedAction()
