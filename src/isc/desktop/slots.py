"""Graphical local-file slot interaction. Browser payload handling is deliberately absent."""

from pathlib import Path

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import QFrame, QHBoxLayout, QLabel, QPushButton, QVBoxLayout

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
        layout.addWidget(self.heading)
        self.context = QLabel(context)
        self.context.setWordWrap(True)
        layout.addWidget(self.context)
        self.preview = QLabel("Drop one local image\nor browse below")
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
        actions = QHBoxLayout()
        self.browse_button = QPushButton("Browse…")
        self.browse_button.clicked.connect(lambda: self.browse_requested.emit(self.slot))
        actions.addWidget(self.browse_button)
        self.clear_button = QPushButton("Clear")
        self.clear_button.setEnabled(False)
        self.clear_button.clicked.connect(lambda: self.clear_requested.emit(self.slot))
        actions.addWidget(self.clear_button)
        layout.addLayout(actions)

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
