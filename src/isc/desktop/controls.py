"""Small accessible secondary actions shared by the desktop."""

from PySide6.QtWidgets import QStyle, QToolButton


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
