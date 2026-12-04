"""Compact recipe editor with original/crop and asynchronous output comparison."""

from copy import deepcopy
from dataclasses import asdict, replace
from threading import Event

from PySide6.QtCore import QObject, QRunnable, Qt, QThreadPool, Signal, Slot
from PySide6.QtGui import QImage, QPixmap
from PySide6.QtWidgets import (
    QApplication,
    QCheckBox,
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QFormLayout,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QProgressBar,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QSpinBox,
    QSplitter,
    QVBoxLayout,
    QWidget,
)

from isc.core.models import FormatPreference, ProcessingPreferences
from isc.core.processing import (
    BACKGROUND_MODELS,
    FORMATS,
    RESIZES,
    effective_recipe,
    largest_crop,
    lock_crop,
    set_slot_processing,
    slot_processing,
)
from isc.desktop.crop import CropCanvas
from isc.services.background import (
    BackgroundUnavailable,
    descriptor,
    download_model,
    model_path,
    verified_model,
)
from isc.services.contracts import describe_validation_error
from isc.services.imaging import source_signature
from isc.services.processing import OUTPUT_PREVIEWS, preview_output
from isc.services.projects import project_data


class PreviewSignals(QObject):
    completed = Signal(int, bool, object, object, object)
    progress = Signal(int, int, str)
    done = Signal(object)


class PreviewTask(QRunnable):
    def __init__(self, serial, original, source, recipe, operation=None):
        super().__init__()
        self.serial, self.original, self.source, self.recipe = serial, original, source, recipe
        self.signals = PreviewSignals()
        self.operation = operation
        self.cancel = Event()
        self.finished = False

    def run(self):
        signature = source_signature(self.source) if self.source is not None else None
        try:

            def progress(value, message):
                self.signals.progress.emit(self.serial, value, message)

            cache_key = (
                OUTPUT_PREVIEWS.key(self.source, self.recipe) if not self.operation else None
            )
            result = (
                self.operation(self.cancel, progress)
                if self.operation
                else preview_output(self.source, self.recipe, self.cancel, progress)
            )
            if not self.operation and cache_key != OUTPUT_PREVIEWS.key(self.source, self.recipe):
                raise ValueError("Source or model changed during preview; refresh again")
            if not self.operation and not self.original and not self.cancel.is_set():
                OUTPUT_PREVIEWS.put(self.source, self.recipe, result)
            self.signals.completed.emit(self.serial, self.original, result, None, signature)
        except Exception as error:
            self.signals.completed.emit(self.serial, self.original, None, error, signature)
        finally:
            self.finished = True
            self.signals.done.emit(id(self))


class ProcessingJobs(QObject):
    """Application-owned workers; closing a dialog never joins a running task."""

    def __init__(self):
        super().__init__(QApplication.instance())
        self.pool = QThreadPool(self)
        self.pool.setMaxThreadCount(1)
        self.original_pool = QThreadPool(self)
        self.original_pool.setMaxThreadCount(1)
        self.tasks = {}

    def start(self, task, completed, progress):
        self.tasks[id(task)] = task
        task.signals.setParent(self)
        task.signals.completed.connect(completed)
        task.signals.progress.connect(progress)
        task.signals.done.connect(self.release)
        pool = self.original_pool if task.original else self.pool
        pool.start(task)

    @Slot(object)
    def release(self, key):
        task = self.tasks.pop(key, None)
        if task:
            task.signals.deleteLater()


_JOBS = None


def processing_jobs():
    global _JOBS
    if _JOBS is None:
        _JOBS = ProcessingJobs()
    return _JOBS


class FitPreview(QLabel):
    """Scale the complete output to available space; never clip a fixed-size pixmap."""

    def __init__(self):
        super().__init__("Original loaded; refresh output preview")
        self.full_pixmap = None
        self.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.setMinimumSize(250, 240)
        self.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Expanding)

    def set_source_pixmap(self, pixmap):
        self.full_pixmap = pixmap
        self.fit()

    def fit(self):
        if self.full_pixmap:
            self.setPixmap(
                self.full_pixmap.scaled(
                    self.contentsRect().size(),
                    Qt.AspectRatioMode.KeepAspectRatio,
                    Qt.TransformationMode.SmoothTransformation,
                )
            )

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self.fit()

    def clear(self):
        self.full_pixmap = None
        super().clear()


class ProcessingDialog(QDialog):
    def __init__(self, document, slot, source, parent=None, scope="image type in set"):
        super().__init__(parent)
        self.setWindowTitle("Output processing — original retained according to project policy")
        self.resize(1280, 900)
        self.resize(self.size().boundedTo(self.screen().availableGeometry().size() * 0.94))
        self.project = deepcopy(document.project)
        self.slot, self.source = slot, source
        self.instance = next(s for s in self.project.sets if s.id == slot.set_id)
        template = next(
            t.template
            for t in self.project.templates
            if t.template.template_id == self.instance.template_id
        )
        self.image_type = next(t for t in template.image_types if t.id == slot.image_type_id)
        self.serial = 0
        self.closed = False
        self.tasks = []
        self.jobs = processing_jobs()
        self.output_state = "Original"
        self.building = True
        layout = QVBoxLayout(self)
        settings = QGroupBox("Processing settings")
        form = QFormLayout(settings)
        self.settings_toggle = QPushButton("⚙")
        self.settings_toggle.setMaximumWidth(32)
        self.settings_toggle.setAccessibleName("Show processing settings")
        self.settings_toggle.setToolTip("Show/hide output, model and scope settings")
        self.settings_toggle.clicked.connect(lambda: settings.setVisible(not settings.isVisible()))
        layout.addWidget(self.settings_toggle)
        settings_scroll = QScrollArea()
        settings_scroll.setWidgetResizable(True)
        settings_scroll.setWidget(settings)
        settings_scroll.setMaximumHeight(300)
        settings_scroll.setVisible(False)
        self.settings_toggle.clicked.disconnect()
        self.settings_toggle.clicked.connect(
            lambda: settings_scroll.setVisible(not settings_scroll.isVisible())
        )
        self.scope = QComboBox()
        self.scope.addItems(["project", "set", "image type in set"])
        self.scope.setCurrentText(scope)
        form.addRow("Defaults / override scope", self.scope)
        self.format = QComboBox()
        self.format.addItems(["inherit", *FORMATS])
        form.addRow("Output format", self.format)
        self.effective = QLabel()
        self.effective.setWordWrap(True)
        form.addRow(self.effective)
        self.resize_mode = QComboBox()
        self.resize_mode.addItems(RESIZES)
        form.addRow("Resize", self.resize_mode)
        self.background_model = QComboBox()
        self.background_model.addItems(["inherit", *BACKGROUND_MODELS])
        form.addRow("Background model (scope)", self.background_model)
        self.scope_removal = QComboBox()
        self.scope_removal.addItems(["inherit", "enabled", "disabled"])
        form.addRow("Background removal (scope)", self.scope_removal)
        dimensions = QWidget()
        dimensions_layout = QHBoxLayout(dimensions)
        dimensions_layout.setContentsMargins(0, 0, 0, 0)
        self.width = QSpinBox()
        self.height = QSpinBox()
        for control in (self.width, self.height):
            control.setRange(0, 32768)
            control.setSpecialValueText("Inherit / template target")
            dimensions_layout.addWidget(control)
        form.addRow("Target width / height", dimensions)
        self.upscale = QCheckBox(
            "Allow upscaling (otherwise crop/fit can remain smaller; pad keeps canvas size)"
        )
        form.addRow(self.upscale)
        self.background = QLineEdit("#ffffff")
        form.addRow("Padding / opaque background (#RRGGBB or #RRGGBBAA)", self.background)
        encoders = QWidget()
        enc_layout = QHBoxLayout(encoders)
        enc_layout.setContentsMargins(0, 0, 0, 0)
        self.jpeg_quality = QSpinBox()
        self.webp_quality = QSpinBox()
        self.lossless = QCheckBox("WebP lossless")
        for label, control in [
            ("JPEG quality", self.jpeg_quality),
            ("WebP quality", self.webp_quality),
        ]:
            control.setRange(1, 100)
            control.setValue(90)
            enc_layout.addWidget(QLabel(label))
            enc_layout.addWidget(control)
        enc_layout.addWidget(self.lossless)
        form.addRow("Encoding", encoders)
        self.representative = QCheckBox(
            "Allow only the representative for pixel processing "
            "(first displayed frame/page or largest ICO; not complete animation/document)"
        )
        form.addRow(self.representative)
        inherit = QPushButton("Restore inheritance for this scope")
        inherit.clicked.connect(self._inherit)
        form.addRow(inherit)
        layout.addWidget(settings_scroll)
        split = QSplitter()
        original = QWidget()
        original_layout = QVBoxLayout(original)
        original_layout.addWidget(
            QLabel("Oriented original — move crop inside; drag edges/corners to resize")
        )
        self.canvas = CropCanvas()
        self.canvas.setEnabled(False)
        original_layout.addWidget(self.canvas)
        row = QHBoxLayout()
        self.use_crop = QCheckBox("Use crop rectangle for this slot")
        self.reset = QPushButton("↺")
        self.reset.setAccessibleName("Reset to largest crop")
        self.reset.setToolTip("Reset to largest crop")
        self.reset.setMaximumWidth(32)
        self.reset.setEnabled(False)
        self.use_crop.setEnabled(False)
        self.reset.clicked.connect(self.canvas.reset_crop)
        row.addWidget(self.use_crop)
        row.addWidget(self.reset)
        original_layout.addLayout(row)
        output = QWidget()
        output_layout = QVBoxLayout(output)
        self.output = FitPreview()
        self.output.setAlignment(Qt.AlignmentFlag.AlignCenter)
        output_layout.addWidget(self.output, 1)
        self.output_info = QLabel()
        self.output_info.setWordWrap(True)
        self.output_info.setTextInteractionFlags(
            Qt.TextInteractionFlag.TextSelectableByMouse
            | Qt.TextInteractionFlag.TextSelectableByKeyboard
        )
        info_scroll = QScrollArea()
        info_scroll.setWidgetResizable(True)
        info_scroll.setWidget(self.output_info)
        info_scroll.setMaximumHeight(80)
        output_layout.addWidget(info_scroll)
        self.remove_background = QCheckBox("Slot removal: inherit / enabled / disabled")
        self.remove_background.setTristate(True)
        self.remove_background.setToolTip(
            "Mixed state inherits; checked enables; unchecked disables. "
            "See effective removal/model above."
        )
        output_layout.addWidget(self.remove_background)
        self.slot_model = QComboBox()
        self.slot_model.addItems(["inherit", *BACKGROUND_MODELS])
        output_layout.addWidget(QLabel("Background model for this slot"))
        output_layout.addWidget(self.slot_model)
        prepare = QPushButton("⇩")
        prepare.setAccessibleName("Prepare background-removal model")
        prepare.setToolTip("Check/install selected background-removal model")
        prepare.setMaximumWidth(32)
        prepare.clicked.connect(self._prepare_model)
        output_layout.addWidget(prepare)
        split.addWidget(original)
        split.addWidget(output)
        layout.addWidget(split, 1)
        self.progress = QProgressBar()
        layout.addWidget(self.progress)
        self.status = QLabel()
        self.status.setWordWrap(True)
        layout.addWidget(self.status)
        cancel_preview = QPushButton("Cancel preview")
        cancel_preview.clicked.connect(self._cancel)
        preview_actions = QHBoxLayout()
        preview_actions.addWidget(cancel_preview)
        layout.addLayout(preview_actions)
        refresh_preview = QPushButton("⟳")
        refresh_preview.setAccessibleName("Refresh output preview")
        refresh_preview.setToolTip("Refresh output preview explicitly")
        refresh_preview.setMaximumWidth(32)
        refresh_preview.clicked.connect(lambda: self.request_preview())
        preview_actions.addWidget(refresh_preview)
        preview_actions.addStretch()
        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel
        )
        buttons.accepted.connect(self._accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)
        self._load_controls()
        self.building = False
        self.scope.currentIndexChanged.connect(self._load_controls)
        for control in (self.format, self.resize_mode, self.background_model, self.scope_removal):
            control.currentIndexChanged.connect(self._settings_changed)
        for control in (self.width, self.height, self.jpeg_quality, self.webp_quality):
            control.valueChanged.connect(self._settings_changed)
        for control in (self.upscale, self.lossless, self.representative):
            control.toggled.connect(self._settings_changed)
        self.background.textChanged.connect(self._settings_changed)
        self.canvas.changed.connect(self._crop_changed)
        self.use_crop.toggled.connect(self._slot_changed)
        self.remove_background.checkStateChanged.connect(self._slot_changed)
        self.slot_model.currentIndexChanged.connect(self._slot_changed)
        if source is not None:
            cached = OUTPUT_PREVIEWS.get(source, self.recipe())
            if cached:
                self._finished(self.serial, False, cached, None, source_signature(source))
            else:
                self.request_preview(original=True)
        else:
            self.status.setText("No source assigned. Settings can still be saved.")

    def recipe(self):
        return effective_recipe(self.project, self.instance, self.image_type, self.slot.index)

    def _layer(self, create=False):
        if self.scope.currentText() == "set":
            return self.instance.overrides
        if self.scope.currentText() == "image type in set":
            if create:
                return self.instance.overrides.setdefault("image_types", {}).setdefault(
                    self.image_type.id, {}
                )
            return self.instance.overrides.get("image_types", {}).get(self.image_type.id, {})
        return None

    def _load_controls(self, *args):
        previous = self.building
        self.building = True
        recipe = self.recipe()
        layer = self._layer()
        fmt = self.project.output.output_format if layer is None else None
        if layer is None:
            chosen = fmt.format if fmt.active else "inherit"
        else:
            chosen = (
                layer.get("output_format", {}).get("format", "preserve")
                if layer.get("output_format", {}).get("active")
                else "inherit"
            )
        self.format.setCurrentText(chosen)
        self.resize_mode.setCurrentText(recipe.resize)
        prefs = (
            asdict(self.project.output.processing) if layer is None else layer.get("processing", {})
        )
        self.background_model.setCurrentText(
            prefs.get("background_model")
            if prefs.get("active") and prefs.get("background_model")
            else "inherit"
        )
        slot = slot_processing(self.instance, self.slot.image_type_id, self.slot.index)
        self.slot_model.setCurrentText(slot.background_model or "inherit")
        self.width.setValue(prefs.get("width") or 0)
        self.height.setValue(prefs.get("height") or 0)
        self.upscale.setChecked(recipe.allow_upscale)
        self.background.setText(recipe.background)
        self.jpeg_quality.setValue(recipe.jpeg_quality)
        self.webp_quality.setValue(recipe.webp_quality)
        self.lossless.setChecked(recipe.webp_lossless)
        self.representative.setChecked(recipe.representative)
        self.scope_removal.setCurrentText(
            "inherit"
            if not prefs.get("active") or prefs.get("remove_background") is None
            else "enabled"
            if prefs["remove_background"]
            else "disabled"
        )
        self.remove_background.setCheckState(
            Qt.CheckState.PartiallyChecked
            if slot.remove_background is None
            else Qt.CheckState.Checked
            if slot.remove_background
            else Qt.CheckState.Unchecked
        )
        self.use_crop.setChecked(recipe.crop is not None)
        self.canvas.ratio = recipe.width / recipe.height if recipe.width and recipe.height else None
        if recipe.crop:
            self.canvas.crop = recipe.crop
        else:
            self.canvas.crop = largest_crop(*self.canvas.original_size, self.canvas.ratio)
        self.canvas.update()
        self.effective.setText(
            f"Effective format: {recipe.format} — from {recipe.format_origin}; "
            f"target {recipe.width or 'unset'} × {recipe.height or 'unset'}; "
            f"removal: {recipe.remove_background}; model: {recipe.background_model}"
        )
        self.building = previous

    def _settings_changed(self, *args):
        if self.building:
            return
        self._cancel()
        values = {
            "active": True,
            "resize": self.resize_mode.currentText(),
            "allow_upscale": self.upscale.isChecked(),
            "background": self.background.text(),
            "jpeg_quality": self.jpeg_quality.value(),
            "webp_quality": self.webp_quality.value(),
            "webp_lossless": self.lossless.isChecked(),
            "representative": self.representative.isChecked(),
        }
        if self.scope_removal.currentText() != "inherit":
            values["remove_background"] = self.scope_removal.currentText() == "enabled"
        if self.background_model.currentText() != "inherit":
            values["background_model"] = self.background_model.currentText()
        if self.width.value():
            values["width"] = self.width.value()
        if self.height.value():
            values["height"] = self.height.value()
        fmt = FormatPreference(
            self.format.currentText() != "inherit",
            self.format.currentText() if self.format.currentText() != "inherit" else "preserve",
        )
        if self.scope.currentText() == "project":
            self.project.output = replace(
                self.project.output, output_format=fmt, processing=ProcessingPreferences(**values)
            )
        else:
            layer = self._layer(True)
            layer["output_format"] = {"active": fmt.active, "format": fmt.format}
            layer["processing"] = values
        recipe = self.recipe()
        new_ratio = recipe.width / recipe.height if recipe.width and recipe.height else None
        if new_ratio != self.canvas.ratio:
            self.canvas.ratio = new_ratio
            if self.use_crop.isChecked():
                self.canvas.crop = lock_crop(
                    self.canvas.crop, *self.canvas.original_size, new_ratio
                )
                self._slot_changed()
            else:
                self.canvas.crop = largest_crop(*self.canvas.original_size, new_ratio)
            self.canvas.update()
        self.effective.setText(
            f"Effective format: {recipe.format} - from {recipe.format_origin}; "
            f"removal: {recipe.remove_background}; model: {recipe.background_model}"
        )
        # Explicit refresh only: edits invalidate output without scheduling pixel work.

    def _inherit(self):
        self._cancel()
        if self.scope.currentText() == "project":
            self.project.output = replace(
                self.project.output,
                output_format=FormatPreference(),
                processing=ProcessingPreferences(),
            )
        else:
            layer = self._layer(True)
            layer.pop("output_format", None)
            layer.pop("processing", None)
        self._load_controls()
        # Explicit refresh only: edits invalidate output without scheduling pixel work.

    def _crop_changed(self, rect):
        if self.building:
            return
        self.use_crop.setChecked(True)
        self._slot_changed()

    def _slot_changed(self, *args):
        if self.building:
            return
        self._cancel()
        old = slot_processing(self.instance, self.slot.image_type_id, self.slot.index)
        set_slot_processing(
            self.instance,
            replace(
                old,
                crop=self.canvas.crop if self.use_crop.isChecked() else None,
                remove_background=(
                    None
                    if self.remove_background.checkState() == Qt.CheckState.PartiallyChecked
                    else self.remove_background.isChecked()
                ),
                background_model=(
                    self.slot_model.currentText()
                    if self.slot_model.currentText() != "inherit"
                    else None
                ),
            ),
        )
        self.effective.setText(
            f"Effective format: {self.recipe().format}; "
            f"removal: {self.recipe().remove_background}; model: {self.recipe().background_model}"
        )
        # Explicit refresh only: edits invalidate output without scheduling pixel work.

    def _cancel(self, cancel_original=False):
        self.serial += 1
        for task in self.tasks:
            if cancel_original or not task.original:
                task.cancel.set()
        self.output_state = "Stale output"
        self.progress.setRange(0, 100)
        self.progress.setValue(0)
        self.output_info.setText("Stale output — refresh to apply current settings")
        pending = any(not task.finished for task in self.tasks)
        self.status.setText(
            "Cancellation requested; local processing may finish in background"
            if pending
            else "Output stale; refresh output preview when ready"
        )

    def request_preview(self, original=False):
        if self.source is None or self.closed:
            return
        self._cancel()
        serial = self.serial
        try:
            project_data(self.project)
        except Exception as error:
            self.status.setText(
                describe_validation_error(error) if hasattr(error, "absolute_path") else str(error)
            )
            return
        recipe = self.recipe()
        if original:
            recipe = replace(
                recipe,
                format="preserve",
                resize="none",
                crop=None,
                remove_background=False,
                jpeg_quality=90,
                webp_quality=90,
                webp_lossless=False,
            )
        if not original:
            cached = OUTPUT_PREVIEWS.get(self.source, recipe)
            if cached:
                self._finished(serial, False, cached, None, source_signature(self.source))
                return
        task = PreviewTask(serial, original, self.source, recipe)
        self.tasks[:] = [old for old in self.tasks if not old.finished]
        self.tasks.append(task)
        self.output_state = "Original" if original else "Processing"
        self.progress.setRange(0, 0)
        self.status.setText("Preparing original" if original else "Processing output preview…")
        self.jobs.start(task, self._finished, self._progress)

    @Slot(int, int, str)
    def _progress(self, serial, value, message):
        if not self.closed and serial == self.serial:
            self.progress.setRange(0, 0 if value < 0 else 100)
            if value >= 0:
                self.progress.setValue(value)
            self.status.setText(message)

    @Slot(int, bool, object, object, object)
    def _finished(self, serial, original, result, error, signature):
        if self.closed or (not original and serial != self.serial):
            return
        if source_signature(self.source) != signature:
            self.output_state = "Stale output"
            self.progress.setRange(0, 100)
            self.progress.setValue(0)
            self.output_info.setText("Stale output — source changed")
            self.status.setText("Source changed; refresh preview")
            return
        if error is not None:
            self.output_state = "Unavailable/failed output"
            self.progress.setRange(0, 100)
            self.status.setText(str(error))
            self.output_info.setText("Unavailable/failed output — previous image is not current")
            return
        self.canvas.set_image(QImage.fromData(result.original_png), result.original_size)
        self.canvas.setEnabled(True)
        self.reset.setEnabled(True)
        self.use_crop.setEnabled(True)
        if self.recipe().crop is None:
            self.canvas.crop = largest_crop(*result.original_size, self.canvas.ratio)
        if original:
            if self.output_state != "Processing":
                self.progress.setRange(0, 100)
                self.progress.setValue(100)
                self.status.setText("Original ready; refresh output preview explicitly")
            return
        image = QImage.fromData(result.output_png)
        self.output.set_source_pixmap(QPixmap.fromImage(image))
        self.output_state = "Current output"
        from isc.core.planning import ExtensionResolution, build_plan

        plan = build_plan(self.project, {self.slot: ExtensionResolution(result.result.format)})
        destination = next(
            (e.destination_preview for e in plan.entries if e.slot == self.slot), None
        )
        self.output_info.setText(
            f"Current output: {result.result.format} · "
            f"{result.result.width}×{result.result.height}\n"
            f"{result.result.representative}\nDestination: {destination or 'Naming unresolved'}\n"
            "Preview uses the inspected representative. Original is available on the left."
            + ("\n" + "\n".join(result.result.warnings) if result.result.warnings else "")
        )
        self.status.setText("Output preview ready; export uses this recipe.")
        self.progress.setRange(0, 100)
        self.progress.setValue(100)

    def _prepare_model(self):
        from importlib.util import find_spec

        selected = self.recipe().background_model
        model = descriptor(selected)
        required = (
            ("numpy", "onnxruntime", "rembg") if selected == "u2netp" else ("numpy", "onnxruntime")
        )
        if any(find_spec(name) is None for name in required):
            self.status.setText(
                f"{model.label}: install the optional background-removal extra first; "
                "see README setup."
            )
            return

        def check_installed(cancel, progress):
            try:
                verified_model(model_path(selected), selected, cancel)
                return (selected, True)
            except BackgroundUnavailable:
                return (selected, False)

        task = PreviewTask(self.serial, False, None, None, operation=check_installed)
        self.tasks.append(task)
        self.status.setText(f"Checking {model.label} installation…")
        self.jobs.start(task, self._model_checked, self._progress)

    @Slot(int, bool, object, object, object)
    def _model_checked(self, serial, original, result, error, signature):
        if self.closed:
            return
        if error:
            self.status.setText(str(error))
            return
        selected, ready = result
        model = descriptor(selected)
        if ready:
            self.status.setText(f"{model.label}: Already installed and ready")
            return
        if selected != self.recipe().background_model:
            self.status.setText(f"{model.label} not installed; selected model changed")
            return
        text = (
            f"{model.label} (~{model.size / 1_000_000:.1f} MB); {model.terms}\n"
            f"Download from {model.url}\n"
            f"Store outside projects: {model_path(selected)}\n"
            + (
                "CPU inference measured several GB of process memory; U2-NetP is lighter.\n"
                if selected == "inspyrenet-base"
                else ""
            )
            + "See docs/background-removal.md for model/software terms. Download now?"
        )
        if (
            QMessageBox.question(
                self,
                "First-use model download",
                text,
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                QMessageBox.StandardButton.No,
            )
            != QMessageBox.StandardButton.Yes
        ):
            return
        # Reuse the host's background service adapter for downloads, never GUI-thread I/O.
        if self.parent() is not None and hasattr(self.parent(), "_run_service"):
            self.parent()._run_service(
                f"Download {model.label}",
                lambda cancel, progress: download_model(cancel, progress, model_id=selected),
                lambda value, error: (
                    None
                    if self.closed
                    else self.status.setText(str(error))
                    if error
                    else self.status.setText("Model prepared; refresh output preview when ready")
                ),
            )

    def _accept(self):
        try:
            project_data(self.project)
            from isc.core.processing import crop_problem

            if problem := crop_problem(self.recipe().crop):
                raise ValueError(problem)
        except Exception as error:
            self.status.setText(
                describe_validation_error(error) if hasattr(error, "absolute_path") else str(error)
            )
            return
        self.accept()

    def done(self, result):
        pending = any(not task.finished for task in self.tasks)
        if pending and self.parent() is not None and hasattr(self.parent(), "statusBar"):
            self.parent().statusBar().showMessage(
                "Preview cancelled; pending local ONNX work may finish in background"
            )
        self.closed = True
        self._cancel(cancel_original=True)
        # Jobs/signals belong to the application. Closed/deleted receivers ignore late delivery.
        self.canvas.image = None
        self.output.clear()
        super().done(result)
