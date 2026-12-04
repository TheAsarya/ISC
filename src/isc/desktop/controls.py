"""Accessible controls shared by the desktop."""

from PySide6.QtCore import QPointF, Qt
from PySide6.QtGui import QWheelEvent
from PySide6.QtWidgets import (
    QAbstractScrollArea,
    QApplication,
    QComboBox,
    QSizePolicy,
    QStyle,
    QToolButton,
)


class ProcessingComboBox(QComboBox):
    """Bound closed controls; wheel scrolls settings unless a popup is open."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setSizeAdjustPolicy(self.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon)
        self.setMinimumContentsLength(14)
        self.setMinimumWidth(0)
        self.setMaximumWidth(self.fontMetrics().horizontalAdvance("M") * 25)
        self.setSizePolicy(QSizePolicy.Policy.Maximum, QSizePolicy.Policy.Fixed)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.option_help = ""
        self.currentTextChanged.connect(self._describe_selection)

    def set_option_help(self, text, options=None):
        self.option_help = text
        for index in range(self.count()):
            hint = (options or {}).get(self.itemText(index), text)
            self.setItemData(index, hint, Qt.ItemDataRole.ToolTipRole)
        self._describe_selection(self.currentText())

    def _describe_selection(self, text):
        hint = self.currentData(Qt.ItemDataRole.ToolTipRole) or self.option_help
        explanation = f"{text}: {hint}" if hint else text
        self.setToolTip(explanation)
        self.setAccessibleDescription(explanation)

    def showPopup(self):
        width = (
            max(
                (
                    self.fontMetrics().horizontalAdvance(self.itemText(i))
                    for i in range(self.count())
                ),
                default=0,
            )
            + 48
        )
        self.view().setMinimumWidth(min(width, self.screen().availableGeometry().width() - 24))
        self.view().setTextElideMode(Qt.TextElideMode.ElideNone)
        self.view().setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        super().showPopup()

    def wheelEvent(self, event):
        if self.view().isVisible():
            super().wheelEvent(event)
            return
        ancestor = self.parentWidget()
        while ancestor is not None and not isinstance(ancestor, QAbstractScrollArea):
            ancestor = ancestor.parentWidget()
        if ancestor is not None:
            viewport = ancestor.viewport()
            forwarded = QWheelEvent(
                QPointF(viewport.mapFromGlobal(event.globalPosition().toPoint())),
                event.globalPosition(),
                event.pixelDelta(),
                event.angleDelta(),
                event.buttons(),
                event.modifiers(),
                event.phase(),
                event.inverted(),
                event.source(),
                event.pointingDevice(),
            )
            QApplication.sendEvent(viewport, forwarded)
            event.accept()
        else:
            event.ignore()


def icon_button(parent, label, icon=QStyle.StandardPixmap.SP_FileDialogDetailedView):
    button = QToolButton(parent)
    button.setIcon(parent.style().standardIcon(icon))
    button.setAutoRaise(True)
    button.setAccessibleName(label)
    button.setToolTip(label)
    return button


def fit_screen(dialog, width=1120, height=800):
    available = dialog.screen().availableGeometry().size()
    dialog.resize(
        min(width, int(available.width() * 0.94)), min(height, int(available.height() * 0.94))
    )
