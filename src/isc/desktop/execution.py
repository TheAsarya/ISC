"""Operation-local CPU fallback choice; workers never call GUI widgets directly."""

from threading import Event

from PySide6.QtCore import QObject, QTimer, Signal, Slot
from PySide6.QtWidgets import QMessageBox

from isc.services.super_resolution import ExecutionOptions
from isc.services.web_import import check_cancel


def preference(settings):
    value = settings.value("processing/upscale_backend", "auto") if settings is not None else "auto"
    return value if value in {"auto", "vulkan", "cpu"} else "auto"


class ExecutionChoice(QObject):
    requested = Signal(object)

    def __init__(self, parent):
        super().__init__(parent)
        self.requested.connect(self._show)
        self.boxes = set()

    def options(self, settings=None, *, mode=None):
        return ExecutionOptions(mode or preference(settings), self.ask)

    def ask(self, reason, cancel):
        check_cancel(cancel)
        request = {"reason": reason, "cancel": cancel, "done": Event(), "approved": False}
        self.requested.emit(request)
        while not request["done"].wait(0.1):
            check_cancel(cancel)
        check_cancel(cancel)
        return request["approved"]

    @Slot(object)
    def _show(self, request):
        if request["cancel"] is not None and request["cancel"].is_set():
            request["done"].set()
            return
        box = QMessageBox(
            QMessageBox.Icon.Question,
            "Vulkan unavailable",
            request["reason"].splitlines()[0][:240] + "\nRetry using ONNX CPU for this operation? "
            "Your application preference and project settings will not change.",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            self.parent(),
        )
        if len(request["reason"]) > 240 or "\n" in request["reason"]:
            box.setDetailedText(request["reason"])
        box.setDefaultButton(QMessageBox.StandardButton.No)
        self.boxes.add(box)
        timer = QTimer(box)

        def cancel_check():
            if request["cancel"] is not None and request["cancel"].is_set():
                box.reject()

        timer.timeout.connect(cancel_check)
        timer.start(100)

        def finished(value):
            request["approved"] = value == QMessageBox.StandardButton.Yes
            request["done"].set()
            self.boxes.discard(box)
            box.deleteLater()

        box.finished.connect(finished)
        box.open()
