"""Compact recipe editor with original/crop and asynchronous output comparison."""

from copy import deepcopy
from dataclasses import asdict, replace
from threading import Event

from PySide6.QtCore import QObject, QRunnable, Qt, QThreadPool, QTimer, Signal, Slot
from PySide6.QtGui import QImage, QPixmap
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QProgressBar,
    QPushButton,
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
from isc.services.background import descriptor, download_model, model_path
from isc.services.contracts import describe_validation_error
from isc.services.imaging import source_signature
from isc.services.processing import preview_output
from isc.services.projects import project_data


class PreviewSignals(QObject):
    completed = Signal(int, bool, object, object, object)
    progress = Signal(int, int, str)


class PreviewTask(QRunnable):
    def __init__(self, serial, original, source, recipe, signals):
        super().__init__()
        self.serial, self.original, self.source, self.recipe = serial, original, source, recipe
        self.signals = signals
        self.cancel = Event()
        self.finished = False

    def run(self):
        signature = source_signature(self.source)
        try:

            def progress(value, message):
                self.signals.progress.emit(self.serial, value, message)

            result = preview_output(self.source, self.recipe, self.cancel, progress)
            self.signals.completed.emit(self.serial, self.original, result, None, signature)
        except Exception as error:
            self.signals.completed.emit(self.serial, self.original, None, error, signature)
        finally:
            self.finished = True


class ProcessingDialog(QDialog):
    def __init__(self, document, slot, source, parent=None, scope="image type in set"):
        super().__init__(parent)
        self.setWindowTitle("Output processing — original retained according to project policy")
        self.resize(1120, 820)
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
        self.pool = QThreadPool(self)
        self.pool.setMaxThreadCount(1)
        self.signals = PreviewSignals(self)
        self.signals.completed.connect(self._finished)
        self.signals.progress.connect(self._progress)
        self.building = True
        layout = QVBoxLayout(self)
        form = QFormLayout()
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
        layout.addLayout(form)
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
        self.reset = QPushButton("Reset to largest crop")
        self.reset.setEnabled(False)
        self.use_crop.setEnabled(False)
        self.reset.clicked.connect(self.canvas.reset_crop)
        row.addWidget(self.use_crop)
        row.addWidget(self.reset)
        original_layout.addLayout(row)
        output = QWidget()
        output_layout = QVBoxLayout(output)
        self.output = QLabel("Output preview pending")
        self.output.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.output.setMinimumSize(260, 200)
        output_layout.addWidget(self.output)
        self.output_info = QLabel()
        self.output_info.setWordWrap(True)
        output_layout.addWidget(self.output_info)
        self.remove_background = QCheckBox("Remove background for this slot (local optional model)")
        output_layout.addWidget(self.remove_background)
        self.slot_model = QComboBox()
        self.slot_model.addItems(["inherit", *BACKGROUND_MODELS])
        output_layout.addWidget(QLabel("Background model for this slot"))
        output_layout.addWidget(self.slot_model)
        prepare = QPushButton("Prepare background-removal model…")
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
        layout.addWidget(cancel_preview)
        refresh_preview = QPushButton("Refresh original and output preview")
        refresh_preview.clicked.connect(lambda: self.request_preview(original=True))
        layout.addWidget(refresh_preview)
        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel
        )
        buttons.accepted.connect(self._accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)
        self.timer = QTimer(self)
        self.timer.setSingleShot(True)
        self.timer.setInterval(250)
        self.timer.timeout.connect(self.request_preview)
        self._load_controls()
        self.building = False
        self.scope.currentIndexChanged.connect(self._load_controls)
        for control in (self.format, self.resize_mode, self.background_model):
            control.currentIndexChanged.connect(self._settings_changed)
        for control in (self.width, self.height, self.jpeg_quality, self.webp_quality):
            control.valueChanged.connect(self._settings_changed)
        for control in (self.upscale, self.lossless, self.representative):
            control.toggled.connect(self._settings_changed)
        self.background.textChanged.connect(self._settings_changed)
        self.canvas.changed.connect(self._crop_changed)
        self.use_crop.toggled.connect(self._slot_changed)
        self.remove_background.toggled.connect(self._slot_changed)
        self.slot_model.currentIndexChanged.connect(self._slot_changed)
        if source is not None:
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
        self.remove_background.setChecked(recipe.remove_background)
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
            f"background model: {recipe.background_model}"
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
            f"background model: {recipe.background_model}"
        )
        self.timer.start()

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
        self.timer.start()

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
                remove_background=self.remove_background.isChecked(),
                background_model=(
                    self.slot_model.currentText()
                    if self.slot_model.currentText() != "inherit"
                    else None
                ),
            ),
        )
        self.effective.setText(
            f"Effective format: {self.recipe().format}; "
            f"background model: {self.recipe().background_model}"
        )
        self.timer.start()

    def _cancel(self):
        self.serial += 1
        for task in self.tasks:
            task.cancel.set()
        self.output.clear()
        self.output_info.setText("Output preview is not current")
        self.status.setText("Preview cancelled; no output exported")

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
        task = PreviewTask(serial, original, self.source, recipe, self.signals)
        self.tasks[:] = [old for old in self.tasks if not old.finished]
        self.tasks.append(task)
        self.progress.setValue(0)
        self.status.setText("Preparing original" if original else "Processing output preview…")
        self.pool.start(task)

    @Slot(int, int, str)
    def _progress(self, serial, value, message):
        if serial == self.serial:
            self.progress.setValue(value)
            self.status.setText(message)

    @Slot(int, bool, object, object, object)
    def _finished(self, serial, original, result, error, signature):
        if serial != self.serial:
            return
        if source_signature(self.source) != signature:
            self.status.setText("Source changed; refresh preview")
            return
        if error is not None:
            self.status.setText(str(error))
            self.output.clear()
            return
        self.canvas.set_image(QImage.fromData(result.original_png), result.original_size)
        self.canvas.setEnabled(True)
        self.reset.setEnabled(True)
        self.use_crop.setEnabled(True)
        if self.recipe().crop is None:
            self.canvas.crop = largest_crop(*result.original_size, self.canvas.ratio)
        if original:
            self.request_preview()
            return
        image = QImage.fromData(result.output_png)
        self.output.setPixmap(
            QPixmap.fromImage(image).scaled(
                450,
                360,
                Qt.AspectRatioMode.KeepAspectRatio,
                Qt.TransformationMode.SmoothTransformation,
            )
        )
        from isc.core.planning import ExtensionResolution, build_plan

        plan = build_plan(self.project, {self.slot: ExtensionResolution(result.result.format)})
        destination = next(
            (e.destination_preview for e in plan.entries if e.slot == self.slot), None
        )
        self.output_info.setText(
            f"Output: {result.result.format} · {result.result.width}×{result.result.height}\n"
            f"{result.result.representative}\nDestination: {destination or 'Naming unresolved'}\n"
            "Preview uses the inspected representative. Original is available on the left."
            + ("\n" + "\n".join(result.result.warnings) if result.result.warnings else "")
        )
        self.status.setText("Output preview ready; export uses this recipe.")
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
                    else self.request_preview()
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
        self.closed = True
        self.timer.stop()
        self._cancel()
        self.pool.clear()
        self.pool.waitForDone()
        self.canvas.image = None
        self.output.clear()
        super().done(result)
