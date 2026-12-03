"""Desktop-only persistent dialog locations, independent of document data."""

from pathlib import Path

from PySide6.QtCore import QSettings


class DialogDirectories:
    def __init__(self, settings=None):
        self.settings = settings if settings is not None else QSettings("ISC", "Image Set Creator")

    def directory(self, kind):
        value = self.settings.value(f"dialogs/{kind}", "")
        path = Path(value) if value else Path.home()
        return path if path.is_dir() else Path.home()

    def remember(self, kind, selected):
        self.settings.setValue(f"dialogs/{kind}", str(Path(selected).absolute().parent))
        self.settings.sync()
