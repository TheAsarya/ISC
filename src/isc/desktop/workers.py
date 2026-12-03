"""A bounded QThreadPool adapter. Widgets and pixmaps are only touched by the UI thread."""

from pathlib import Path

from PySide6.QtCore import QObject, QRunnable, Signal

from isc.services.imaging import ImagePreview, Inspection
from isc.services.thumbnails import PreviewCache


class InspectionSignals(QObject):
    completed = Signal(str, int, int, object)


class InspectionTask(QRunnable):
    def __init__(
        self, asset_id: str, generation: int, request: int, path: Path, cache: PreviewCache
    ):
        super().__init__()
        self.asset_id = asset_id
        self.generation = generation
        self.request = request
        self.path = path
        self.cache = cache
        self.signals = InspectionSignals()

    def run(self):
        try:
            result = self.cache.get(self.path)
        except Exception as error:
            result = ImagePreview(Inspection("unreadable", message=f"Inspection failed: {error}"))
        self.signals.completed.emit(self.asset_id, self.generation, self.request, result)


class BackgroundSignals(QObject):
    progress = Signal(int, str)
    completed = Signal(object, object)


class BackgroundTask(QRunnable):
    def __init__(self, operation):
        super().__init__()
        from threading import Event

        self.cancel = Event()
        self.operation = operation
        self.signals = BackgroundSignals()

    def run(self):
        try:
            result = self.operation(self.cancel, self.signals.progress.emit)
            self.signals.completed.emit(result, None)
        except Exception as error:
            self.signals.completed.emit(None, error)
