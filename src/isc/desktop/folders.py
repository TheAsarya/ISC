"""Open an existing target ancestor without creating an output directory."""

from PySide6.QtCore import QUrl
from PySide6.QtGui import QDesktopServices


def open_existing_folder(path):
    path = path.absolute()
    while True:
        try:
            if path.is_dir():
                return QDesktopServices.openUrl(QUrl.fromLocalFile(str(path)))
        except OSError:
            pass
        if path.parent == path:
            return False
        path = path.parent
