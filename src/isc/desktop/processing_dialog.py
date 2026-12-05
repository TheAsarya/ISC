"""Compact recipe editor with original/crop and asynchronous output comparison."""

from copy import deepcopy
from dataclasses import asdict, replace
from threading import Event

from PySide6.QtCore import QObject, QRunnable, Qt, QThreadPool, Signal, Slot
from PySide6.QtGui import QImage, QPixmap
from PySide6.QtWidgets import (
    QApplication,
    QCheckBox,
    QDialog,
    QDialogButtonBox,
    QFileDialog,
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
    QToolButton,
    QVBoxLayout,
    QWidget,
)

from isc.core.models import FormatPreference, ProcessingPreferences
from isc.core.processing import (
    BACKGROUND_MODELS,
    FORMATS,
    RESIZES,
    UPSCALE_MODELS,
    effective_recipe,
    largest_crop,
    set_slot_processing,
    slot_processing,
)
from isc.desktop.controls import ProcessingComboBox
from isc.desktop.crop import CropCanvas
from isc.desktop.execution import ExecutionChoice, preference
from isc.services.background import (
    BackgroundUnavailable,
    descriptor,
    download_model,
    model_path,
    verified_model,
)
from isc.services.contracts import describe_validation_error
from isc.services.imaging import source_signature
from isc.services.processing import OUTPUT_PREVIEWS, original_preview, preview_output
from isc.services.projects import project_data
from isc.services.super_resolution import backend_key


class PreviewSignals(QObject):
    completed = Signal(int, bool, object, object, object)
    progress = Signal(int, int, str)
    done = Signal(object)


class PreviewTask(QRunnable):
    def __init__(
        self, serial, original, source, recipe, operation=None, *, execution=None, inspection=None
    ):
        super().__init__()
        self.serial, self.original, self.source, self.recipe = serial, original, source, recipe
        self.signals = PreviewSignals()
        self.execution, self.inspection = execution, inspection
        self.operation = operation
        self.cancel = Event()
        self.finished = False

    def run(self):
        signature = source_signature(self.source) if self.source is not None else None
        try:

            def progress(value, message):
                self.signals.progress.emit(self.serial, value, message)

            cache_key = (
                OUTPUT_PREVIEWS.key(self.source, self.recipe, self.execution)
                if not self.operation and not self.original
                else None
            )
            cached = (
                OUTPUT_PREVIEWS.get(self.source, self.recipe, self.execution)
                if not self.operation and not self.original
                else None
            )
            result = cached or (
                self.operation(self.cancel, progress)
                if self.operation
                else original_preview(self.source, self.cancel, self.inspection)
                if self.original
                else preview_output(
                    self.source, self.recipe, self.cancel, progress, execution=self.execution
                )
            )
            if not self.operation:
                current = source_signature(self.source)
                if current != signature:
                    raise ValueError("Source changed during preview; refresh again")
                if not self.original:
                    after = OUTPUT_PREVIEWS.key(self.source, self.recipe, self.execution)
                    if cache_key and after and cache_key[:4] != after[:4]:
                        raise ValueError("Source or background model changed during preview")
                    actual = result.result.upscale_key
                    if (
                        actual
                        and backend_key(self.recipe.upscale_model, backend=actual[0]) != actual
                    ):
                        raise ValueError("Upscale backend artifacts changed during preview")
                    if not self.cancel.is_set():
                        OUTPUT_PREVIEWS.put(self.source, self.recipe, result, self.execution)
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
        self.setMinimumSize(160, 160)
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
    def __init__(
        self,
        document,
        slot=None,
        source=None,
        parent=None,
        *,
        scope=None,
        set_id=None,
        image_type_id=None,
        settings=None,
    ):
        super().__init__(parent)
        self.setWindowTitle("Output processing — original retained according to project policy")
        self.resize(1280, 900)
        self.resize(self.size().boundedTo(self.screen().availableGeometry().size() * 0.94))
        self.execution_settings = (
            settings
            if settings is not None
            else parent.dialog_directories.settings
            if parent is not None and hasattr(parent, "dialog_directories")
            else None
        )
        self.execution_choice = ExecutionChoice(self)
        self.project = deepcopy(document.project)
        self.slot, self.source = slot, source
        self.defaults_scope = scope
        set_id = slot.set_id if slot else set_id
        image_type_id = slot.image_type_id if slot else image_type_id
        self.instance = next((s for s in self.project.sets if s.id == set_id), None)
        template = next(
            (
                t.template
                for t in self.project.templates
                if self.instance and t.template.template_id == self.instance.template_id
            ),
            None,
        )
        self.image_type = (
            next((t for t in template.image_types if t.id == image_type_id), None)
            if template
            else None
        )
        titles = {
            "project": "Project processing defaults",
            "set": "Set processing defaults",
            "image type in set": "Image-type processing defaults",
        }
        title = titles.get(scope, "Individual image processing")
        if self.instance:
            title += f" — {self.instance.display_name}"
        if self.image_type:
            title += f" / {self.image_type.label}"
        if slot:
            title += f" / {slot.index}"
        self.setWindowTitle(title)
        self.serial = 0
        self.closed = False
        self.tasks = []
        self.jobs = processing_jobs() if scope is None else None
        self.output_state = "Original"
        self.building = True
        layout = QVBoxLayout(self)
        settings = self.settings_content = QGroupBox("Processing settings")
        form = QFormLayout(settings)
        form.setRowWrapPolicy(QFormLayout.RowWrapPolicy.DontWrapRows)
        form.setFieldGrowthPolicy(QFormLayout.FieldGrowthPolicy.AllNonFixedFieldsGrow)
        settings.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
        self.settings_toggle = QToolButton()
        self.settings_toggle.setText("Processing settings")
        self.settings_toggle.setCheckable(True)
        self.settings_toggle.setArrowType(Qt.ArrowType.RightArrow)
        self.settings_toggle.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextBesideIcon)
        self.settings_toggle.setAccessibleName("Show processing settings")
        self.settings_toggle.setToolTip("Show/hide output, model and scope settings")
        self.settings_scroll = QScrollArea()
        self.settings_scroll.setWidgetResizable(True)
        self.settings_scroll.setWidget(settings)
        settings.show()
        self.settings_scroll.setSizePolicy(
            QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Preferred
        )
        self.settings_scroll.setMinimumSize(0, 0)
        self.settings_scroll.setVisible(False)
        self.settings_toggle.toggled.connect(self._toggle_settings)
        self.effective = QLabel()
        self.effective.setWordWrap(True)
        self.effective.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
        self.effective.setTextFormat(Qt.TextFormat.PlainText)
        self.effective.setTextInteractionFlags(
            Qt.TextInteractionFlag.TextSelectableByMouse
            | Qt.TextInteractionFlag.TextSelectableByKeyboard
        )
        settings_bar = QHBoxLayout()
        if scope is None:
            settings_bar.addWidget(self.settings_toggle)
        else:
            heading = QLabel(title)
            heading.setWordWrap(True)
            settings_bar.addWidget(heading)
            self.settings_toggle.hide()
        settings_bar.addWidget(self.effective, 1)
        layout.addLayout(settings_bar)
        if scope is not None:
            self._defaults_controls(form)
        else:
            self._image_controls(form)
        # Labels have a real width, independent of bounded field hints.
        for combo in settings.findChildren(ProcessingComboBox):
            label = form.labelForField(combo)
            label.setBuddy(combo)
            combo.setAccessibleName(label.text())
        for label in settings.findChildren(QLabel):
            label.setWordWrap(True)
            label.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Preferred)
            label.setMinimumWidth(self.fontMetrics().horizontalAdvance("Output format") + 8)
            label.setMaximumWidth(self.fontMetrics().horizontalAdvance("M") * 17)
        layout.addWidget(self.settings_scroll)
        if scope is not None:
            self.settings_scroll.show()
            self.settings_scroll.setSizePolicy(
                QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding
            )
            layout.setStretchFactor(self.settings_scroll, 1)
            self.status = QLabel()
            self.status.setWordWrap(True)
            layout.addWidget(self.status)
            buttons = QDialogButtonBox(
                QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel
            )
            buttons.accepted.connect(self._accept)
            buttons.rejected.connect(self.reject)
            layout.addWidget(buttons)
            self._load_controls()
            self.building = False
            self.resize(620, 680)
            self.resize(self.size().boundedTo(self.screen().availableGeometry().size() * 0.94))
            return
        self.preview_split = QSplitter()
        self.preview_split.setChildrenCollapsible(False)
        self._preview_orientation = None
        self.original_panel = QWidget()
        original_layout = QVBoxLayout(self.original_panel)
        original_layout.setContentsMargins(0, 0, 0, 0)
        original_header = QHBoxLayout()
        original_title = QLabel("Original / crop")
        original_title.setWordWrap(True)
        original_header.addWidget(original_title, 1)
        self.use_crop = QCheckBox("Use crop")
        self.reset = QPushButton("↺")
        self.reset.setAccessibleName("Reset to largest crop")
        self.reset.setToolTip("Reset to largest crop")
        self.reset.setMaximumWidth(32)
        self.reset.setEnabled(False)
        self.use_crop.setEnabled(False)
        self.reset.clicked.connect(lambda: self.canvas.reset_crop())
        original_header.addWidget(self.use_crop)
        original_header.addWidget(self.reset)
        original_layout.addLayout(original_header)
        self.canvas = CropCanvas()
        self.canvas.setMinimumSize(160, 160)
        self.canvas.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Expanding)
        self.canvas.setEnabled(False)
        original_layout.addWidget(self.canvas, 1)
        self.output_panel = QWidget()
        output_layout = QVBoxLayout(self.output_panel)
        output_layout.setContentsMargins(0, 0, 0, 0)
        output_header = QHBoxLayout()
        output_title = QLabel("Processed output")
        output_title.setWordWrap(True)
        output_header.addWidget(output_title, 1)
        refresh_preview = QPushButton("⟳")
        refresh_preview.setAccessibleName("Refresh output preview")
        refresh_preview.setToolTip("Refresh output preview explicitly")
        refresh_preview.setMaximumWidth(32)
        refresh_preview.clicked.connect(lambda: self.request_preview())
        output_header.addWidget(refresh_preview)
        output_layout.addLayout(output_header)
        self.output = FitPreview()
        output_layout.addWidget(self.output, 1)
        for panel in (self.original_panel, self.output_panel):
            panel.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Expanding)
            self.preview_split.addWidget(panel)
        self.preview_split.setStretchFactor(0, 1)
        self.preview_split.setStretchFactor(1, 1)
        layout.addWidget(self.preview_split, 1)
        self.progress = QProgressBar()
        layout.addWidget(self.progress)
        self.output_info = QLabel()
        self.status = QLabel()
        info = QWidget()
        info_layout = QVBoxLayout(info)
        info_layout.setContentsMargins(0, 0, 0, 0)
        for label in (self.output_info, self.status):
            label.setWordWrap(True)
            label.setTextFormat(Qt.TextFormat.PlainText)
            label.setTextInteractionFlags(
                Qt.TextInteractionFlag.TextSelectableByMouse
                | Qt.TextInteractionFlag.TextSelectableByKeyboard
            )
            label.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
            info_layout.addWidget(label)
        self.info_scroll = QScrollArea()
        self.info_scroll.setWidgetResizable(True)
        self.info_scroll.setWidget(info)
        self.info_scroll.setMinimumHeight(0)
        self.info_scroll.setMaximumHeight(self.fontMetrics().height() * 4 + 16)
        layout.addWidget(self.info_scroll)
        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel
        )
        cancel_preview = buttons.addButton("Cancel preview", QDialogButtonBox.ButtonRole.ActionRole)
        cancel_preview.clicked.connect(self._cancel)
        buttons.accepted.connect(self._accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)
        self._load_controls()
        self.building = False
        self.canvas.changed.connect(self._crop_changed)
        self.use_crop.toggled.connect(self._slot_changed)
        self.remove_background.checkStateChanged.connect(self._slot_changed)
        self.slot_model.currentIndexChanged.connect(self._slot_changed)
        self.slot_upscale.currentIndexChanged.connect(self._slot_changed)
        self.slot_upscale_model.currentIndexChanged.connect(self._slot_changed)
        if source is not None:
            cached = OUTPUT_PREVIEWS.get(source, self.recipe(), self._execution())
            if cached:
                self._finished(self.serial, False, cached, None, source_signature(source))
            else:
                self.request_preview(original=True)
        else:
            self.status.setText("No source assigned. Settings can still be saved.")

    def _toggle_settings(self, expanded):
        self.settings_scroll.setVisible(expanded)
        self.settings_toggle.setArrowType(
            Qt.ArrowType.DownArrow if expanded else Qt.ArrowType.RightArrow
        )
        self.settings_toggle.setAccessibleName(
            "Hide processing settings" if expanded else "Show processing settings"
        )
        self.layout().invalidate()
        self.layout().activate()
        self._arrange_previews()

    def resizeEvent(self, event):
        super().resizeEvent(event)
        if hasattr(self, "preview_split"):
            self.settings_scroll.setMaximumHeight(max(0, self.contentsRect().height() // 3))
            self._arrange_previews()

    def _arrange_previews(self):
        minimum = max(
            self.original_panel.minimumSizeHint().width(),
            self.output_panel.minimumSizeHint().width(),
        )
        orientation = (
            Qt.Orientation.Horizontal
            if self.preview_split.width() >= minimum * 2 + self.preview_split.handleWidth()
            else Qt.Orientation.Vertical
        )
        if orientation != self._preview_orientation:
            self._preview_orientation = orientation
            self.preview_split.setOrientation(orientation)
            extent = (
                self.preview_split.width()
                if orientation == Qt.Orientation.Horizontal
                else self.preview_split.height()
            )
            self.preview_split.setSizes([max(1, extent // 2)] * 2)

    def _combo(self, form, attribute, label, options, tooltip):
        combo = ProcessingComboBox()
        combo.addItems(options)
        combo.set_option_help(tooltip)
        setattr(self, attribute, combo)
        form.addRow(label, combo)
        return combo

    def _defaults_controls(self, form):
        self._combo(
            form,
            "format",
            "Output format",
            ["inherit", *FORMATS],
            "Inherit uses template/parent choices; preserve keeps the input format. "
            "Other choices encode; JPEG/BMP flatten transparency.",
        )
        resize = self._combo(
            form, "resize_mode", "Resize mode", ["inherit", *RESIZES], "Resize at this scope."
        )
        resize.set_option_help(
            "Resize at this scope.",
            {
                "inherit": "Use the parent mode; defaults to no resizing.",
                "none": "No resizing. Selected crop, removal and encoding may still apply.",
                "fit": "Keep aspect within targets. Without upscaling the result may be smaller.",
                "crop": "Fit/crop to target aspect; may remain smaller without upscaling.",
                "pad": "Fit on target canvas; fill unused space. No-upscale keeps image size.",
            },
        )
        self._combo(
            form,
            "scope_removal",
            "Remove background",
            ["inherit", "enabled", "disabled"],
            "Inherit follows the parent (default off). Enabled/disabled override it. "
            "Requires optional local model support.",
        )
        self._combo(
            form,
            "background_model",
            "Background model",
            ["inherit", *BACKGROUND_MODELS],
            "Inherit follows the parent. InSPyReNet Base is the default; U²-NetP is smaller. "
            "Choosing a model does not enable removal or download weights.",
        )
        self._upscale_controls(form, defaults=True)
        self.width = QSpinBox()
        self.height = QSpinBox()
        for control, label in ((self.width, "Target width"), (self.height, "Target height")):
            control.setRange(0, 32768)
            control.setSpecialValueText("Inherit / template")
            form.addRow(label, control)
        self.background = QLineEdit()
        self.background.setToolTip(
            "Blank inherits. Use #RRGGBB or #RRGGBBAA for padding/opaque output."
        )
        form.addRow("Background colour", self.background)
        self.jpeg_quality, self.webp_quality = QSpinBox(), QSpinBox()
        for control, label in (
            (self.jpeg_quality, "JPEG quality"),
            (self.webp_quality, "WebP quality"),
        ):
            control.setRange(0, 100)
            control.setSpecialValueText("Inherit")
            form.addRow(label, control)
        for attribute, text in (
            ("upscale", "Allow upscaling"),
            ("lossless", "WebP lossless"),
            ("representative", "Representative only"),
        ):
            control = QCheckBox(text)
            control.setTristate(True)
            control.setToolTip("Mixed: inherit. Checked: enable. Unchecked: disable.")
            setattr(self, attribute, control)
            form.addRow(control)
        self.representative.setToolTip(
            "Mixed inherits. Enable to process only the displayed first frame/page or largest ICO."
        )
        inherit = QPushButton("Restore inheritance for this scope")
        inherit.clicked.connect(self._inherit)
        form.addRow(inherit)
        for control in (self.format, self.resize_mode, self.background_model, self.scope_removal):
            control.currentIndexChanged.connect(self._settings_changed)
        for control in (self.width, self.height, self.jpeg_quality, self.webp_quality):
            control.valueChanged.connect(self._settings_changed)
        for control in (self.upscale, self.lossless, self.representative):
            control.checkStateChanged.connect(self._settings_changed)
        self.background.textChanged.connect(self._settings_changed)

    def _image_controls(self, form):
        self.remove_background = QCheckBox("Remove background for this image")
        self.remove_background.setTristate(True)
        self.remove_background.setToolTip("Mixed inherits. Checked enables; unchecked disables.")
        form.addRow(self.remove_background)
        self._combo(
            form,
            "slot_model",
            "Background model",
            ["inherit", *BACKGROUND_MODELS],
            "Inherit uses project/set/type defaults. Select a model to override for this "
            "image only; selection does not enable removal.",
        )
        self._upscale_controls(form, defaults=False)
        prepare = QPushButton("⇩")
        prepare.setAccessibleName("Prepare background-removal model")
        prepare.setToolTip("Check/install selected background-removal model")
        prepare.setMaximumWidth(32)
        prepare.clicked.connect(self._prepare_model)
        form.addRow("Model installation", prepare)

    def _crop_order_controls(self, form, *, defaults):
        control = self._combo(
            form,
            "crop_order",
            "Crop order",
            ["inherit", "Crop after processing", "Crop before processing"],
            "Manual crop order; coordinates remain relative to the oriented original.",
        )
        for index, value in enumerate((None, "after", "before")):
            control.setItemData(index, value)
        control.set_option_help(
            "Manual crop order; no effect without a manual crop.",
            {
                "inherit": "Use parent choice; default is crop after processing.",
                "Crop after processing": "Preserves full-image context for background removal.",
                "Crop before processing": (
                    "Processes only the manual crop, potentially reducing time and memory use."
                ),
            },
        )
        control.currentIndexChanged.connect(
            self._settings_changed if defaults else self._slot_changed
        )

    def _upscale_controls(self, form, *, defaults):
        self._crop_order_controls(form, defaults=defaults)
        self._combo(
            form,
            "ai_upscale" if defaults else "slot_upscale",
            "AI preprocessing",
            ["inherit", "enabled", "disabled"],
            "Optional Real-ESRGAN 4× enlargement before removal; "
            "manual crop order is configurable. Default off. "
            "Downstream output resizing can reduce its dimensions. This is separate from "
            "Allow upscaling during output resizing.",
        )
        self._combo(
            form,
            "upscale_model" if defaults else "slot_upscale_model",
            "AI upscale model",
            ["inherit", *UPSCALE_MODELS],
            "Inherit follows the parent. Real-ESRGAN x4plus uses the selected execution backend. "
            "Selecting a model does not enable AI or install weights.",
        )
        prepare = QPushButton("Prepare AI model…")
        prepare.setAccessibleName("Prepare AI upscale model")
        prepare.setToolTip("Verify an installed model or explicitly install a local verified ONNX")
        prepare.clicked.connect(self._prepare_upscale_model)
        prepare.setText("Prepare CPU model…")
        prepare.setToolTip("Explicit verified local ONNX CPU model installation")
        form.addRow("AI model installation", prepare)
        self._combo(
            form,
            "backend",
            "Execution (this computer)",
            ["Auto", "Vulkan", "CPU"],
            "Application preference, saved immediately; never stored in projects. Auto tries "
            "prepared usable Vulkan, otherwise ONNX CPU. Vulkan asks before CPU fallback. "
            "CPU uses ONNX. Nothing is downloaded or processed by selecting this control.",
        )
        self.backend.setCurrentText(
            preference(self.execution_settings).capitalize()
            if preference(self.execution_settings) != "cpu"
            else "CPU"
        )
        self.backend.currentIndexChanged.connect(self._execution_changed)
        vulkan_prepare = QPushButton("Prepare Vulkan…")
        vulkan_prepare.setAccessibleName("Prepare official Vulkan components")
        vulkan_prepare.clicked.connect(self._prepare_vulkan)
        form.addRow("Vulkan installation", vulkan_prepare)
        if defaults:
            self.ai_upscale.currentIndexChanged.connect(self._settings_changed)
            self.upscale_model.currentIndexChanged.connect(self._settings_changed)

    def _execution(self):
        return self.execution_choice.options(mode=self.backend.currentText().lower())

    def _execution_changed(self):
        if self.building:
            return
        if self.execution_settings is not None:
            self.execution_settings.setValue(
                "processing/upscale_backend", self.backend.currentText().lower()
            )
            self.execution_settings.sync()
        if not self.defaults_scope:
            self._cancel()
        self._update_summary()
        self._show_cached_output()

    def _show_cached_output(self):
        if self.defaults_scope or self.source is None or self.closed:
            return
        cached = OUTPUT_PREVIEWS.get(self.source, self.recipe(), self._execution())
        if cached is not None:
            self._finished(self.serial, False, cached, None, source_signature(self.source))

    def _prepare_vulkan(self):
        from isc.services import vulkan

        def check(cancel, progress):
            try:
                vulkan.identity(verify=True, cancel=cancel)
                return True
            except vulkan.VulkanUnavailable:
                return False

        self.jobs = self.jobs or processing_jobs()
        task = PreviewTask(self.serial, False, None, None, operation=check)
        self.tasks.append(task)
        self.jobs.start(task, self._vulkan_checked, self._upscale_progress)

    @Slot(int, bool, object, object, object)
    def _vulkan_checked(self, serial, original, ready, error, signature):
        from isc.services import vulkan

        if self.closed or serial != self.serial:
            return
        if error:
            self.status.setText(str(error))
            return
        if ready:
            self.status.setText("Official Vulkan components already installed and verified")
            return
        if __import__("os").name != "nt":
            self.status.setText(
                "The pinned Vulkan executable is Windows x64 only; CPU remains available"
            )
            return
        text = (
            "Official Real-ESRGAN-ncnn-vulkan v0.2.0 (MIT) and x4plus NCNN weights.\n"
            f"Download {sum(a.size for a in vulkan.ARCHIVES) / 1_000_000:.2f} MB from:\n"
            + "\n".join(a.url for a in vulkan.ARCHIVES)
            + f"\nVerify locally pinned SHA-256; store outside projects: {vulkan.installation()}\n"
            "Only the executable, licence and x4plus parameters/weights are installed. "
            "Requires installed Vulkan driver and Microsoft Visual C++ OpenMP runtime. "
            "No DLLs, demo artwork or additional models are installed. "
            "See docs/vulkan.md for terms and hashes. Download now?"
        )
        if (
            QMessageBox.question(
                self,
                "Prepare official Vulkan components",
                text,
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                QMessageBox.StandardButton.No,
            )
            != QMessageBox.StandardButton.Yes
        ):
            return
        task = PreviewTask(
            self.serial,
            False,
            None,
            None,
            operation=lambda cancel, progress: vulkan.prepare(cancel, progress),
        )
        self.tasks.append(task)
        self.jobs.start(task, self._upscale_prepared, self._upscale_progress)

    def recipe(self):
        return effective_recipe(
            self.project, self.instance, self.image_type, self.slot.index if self.slot else None
        )

    def _layer(self, create=False):
        if self.defaults_scope == "set":
            return self.instance.overrides
        if self.defaults_scope == "image type in set":
            if create:
                return self.instance.overrides.setdefault("image_types", {}).setdefault(
                    self.image_type.id, {}
                )
            return self.instance.overrides.get("image_types", {}).get(self.image_type.id, {})
        return None

    def _update_summary(self):
        recipe = self.recipe()
        prefix = "Effective defaults" if self.defaults_scope else "Effective image settings"
        self.effective.setText(
            f"{prefix}: {recipe.format} ({recipe.format_origin}); {recipe.resize}; "
            f"target {recipe.width or 'inherit/template'} × {recipe.height or 'inherit/template'}; "
            f"removal {'on' if recipe.remove_background else 'off'}; "
            f"model {recipe.background_model}; AI 4× {'on' if recipe.ai_upscale else 'off'} "
            f"({recipe.upscale_model}); crop {recipe.crop_order} processing; "
            f"execution {self.backend.currentText()} (this computer)"
        )
        if not self.defaults_scope and self.canvas.image is not None:
            from isc.core.processing import processing_geometry, processing_limit_problem

            try:
                geometry = processing_geometry(*self.canvas.original_size, recipe)
                problem = processing_limit_problem(*self.canvas.original_size, recipe)
                extra = f"Predicted output {geometry.output_size[0]}×{geometry.output_size[1]}."
                if recipe.ai_upscale:
                    w, h = geometry.intermediate_size
                    extra += f" AI intermediate {w}×{h} = {w * h:,} pixels. " + (
                        problem or "Within dimensional limit; memory rechecked on execution."
                    )
            except ValueError as error:
                extra = str(error)
            self.effective.setText(self.effective.text() + "\n" + extra)
        if self.defaults_scope:
            self.effective.setText(
                self.effective.text()
                + "\n‘inherit’ / mixed / blank fields use parent or built-in values; other values "
                "are explicit at this scope. Template-specific targets/formats "
                "apply per image type."
            )

    @staticmethod
    def _check_state(value):
        return (
            Qt.CheckState.PartiallyChecked
            if value is None
            else Qt.CheckState.Checked
            if value
            else Qt.CheckState.Unchecked
        )

    def _load_controls(self):
        previous, self.building = self.building, True
        recipe = self.recipe()
        if self.defaults_scope:
            layer = self._layer()
            fmt = (
                asdict(self.project.output.output_format)
                if layer is None
                else layer.get("output_format", {})
            )
            prefs = (
                asdict(self.project.output.processing)
                if layer is None
                else layer.get("processing", {})
            )
            prefs = prefs if prefs.get("active") else {}
            self.format.setCurrentText(
                fmt.get("format", "preserve") if fmt.get("active") else "inherit"
            )
            self.resize_mode.setCurrentText(prefs.get("resize") or "inherit")
            self.crop_order.setCurrentIndex(self.crop_order.findData(prefs.get("crop_order")))
            self.background_model.setCurrentText(prefs.get("background_model") or "inherit")
            self.upscale_model.setCurrentText(prefs.get("upscale_model") or "inherit")
            ai = prefs.get("ai_upscale")
            self.ai_upscale.setCurrentText(
                "inherit" if ai is None else "enabled" if ai else "disabled"
            )
            removal = prefs.get("remove_background")
            self.scope_removal.setCurrentText(
                "inherit" if removal is None else "enabled" if removal else "disabled"
            )
            for control, key in (
                (self.width, "width"),
                (self.height, "height"),
                (self.jpeg_quality, "jpeg_quality"),
                (self.webp_quality, "webp_quality"),
            ):
                control.setValue(prefs.get(key) or 0)
            for control, key in (
                (self.upscale, "allow_upscale"),
                (self.lossless, "webp_lossless"),
                (self.representative, "representative"),
            ):
                control.setCheckState(self._check_state(prefs.get(key)))
            self.background.setText(prefs.get("background") or "")
            self.background.setPlaceholderText(f"Inherit ({recipe.background})")
        else:
            slot = slot_processing(self.instance, self.slot.image_type_id, self.slot.index)
            self.crop_order.setCurrentIndex(self.crop_order.findData(slot.crop_order))
            self.slot_model.setCurrentText(slot.background_model or "inherit")
            self.slot_upscale_model.setCurrentText(slot.upscale_model or "inherit")
            self.slot_upscale.setCurrentText(
                "inherit"
                if slot.ai_upscale is None
                else "enabled"
                if slot.ai_upscale
                else "disabled"
            )
            self.remove_background.setCheckState(self._check_state(slot.remove_background))
            self.use_crop.setChecked(recipe.crop is not None)
            self.canvas.ratio = (
                recipe.width / recipe.height if recipe.width and recipe.height else None
            )
            self.canvas.crop = recipe.crop or largest_crop(
                *self.canvas.original_size, self.canvas.ratio
            )
            self.canvas.update()
        self._update_summary()
        self.building = previous

    def _settings_changed(self, *args):
        if self.building:
            return
        values = {"active": True}
        if self.crop_order.currentData() is not None:
            values["crop_order"] = self.crop_order.currentData()
        for key, control in (
            ("resize", self.resize_mode),
            ("background_model", self.background_model),
            ("upscale_model", self.upscale_model),
        ):
            if control.currentText() != "inherit":
                values[key] = control.currentText()
        if self.ai_upscale.currentText() != "inherit":
            values["ai_upscale"] = self.ai_upscale.currentText() == "enabled"
        if self.scope_removal.currentText() != "inherit":
            values["remove_background"] = self.scope_removal.currentText() == "enabled"
        for key, control in (
            ("allow_upscale", self.upscale),
            ("webp_lossless", self.lossless),
            ("representative", self.representative),
        ):
            if control.checkState() != Qt.CheckState.PartiallyChecked:
                values[key] = control.isChecked()
        for key, control in (
            ("width", self.width),
            ("height", self.height),
            ("jpeg_quality", self.jpeg_quality),
            ("webp_quality", self.webp_quality),
        ):
            if control.value():
                values[key] = control.value()
        if self.background.text().strip():
            values["background"] = self.background.text().strip()
        fmt = FormatPreference(
            self.format.currentText() != "inherit",
            self.format.currentText() if self.format.currentText() != "inherit" else "preserve",
        )
        if self.defaults_scope == "project":
            self.project.output = replace(
                self.project.output, output_format=fmt, processing=ProcessingPreferences(**values)
            )
        else:
            layer = self._layer(True)
            layer["output_format"] = asdict(fmt)
            layer["processing"] = values
        self._update_summary()

    def _inherit(self):
        if self.defaults_scope == "project":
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
                crop_order=self.crop_order.currentData(),
                remove_background=(
                    None
                    if self.remove_background.checkState() == Qt.CheckState.PartiallyChecked
                    else self.remove_background.isChecked()
                ),
                ai_upscale=(
                    None
                    if self.slot_upscale.currentText() == "inherit"
                    else self.slot_upscale.currentText() == "enabled"
                ),
                upscale_model=(
                    None
                    if self.slot_upscale_model.currentText() == "inherit"
                    else self.slot_upscale_model.currentText()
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
        self._update_summary()
        self._show_cached_output()
        # Explicit refresh only: edits never schedule pixel work.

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
        if self.defaults_scope or self.source is None or self.closed:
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
                ai_upscale=False,
                jpeg_quality=90,
                webp_quality=90,
                webp_lossless=False,
            )
        if not original:
            cached = OUTPUT_PREVIEWS.get(self.source, recipe, self._execution())
            if cached:
                self._finished(serial, False, cached, None, source_signature(self.source))
                return
        known = None
        parent = self.parent()
        if original and parent is not None and hasattr(parent, "inspections"):
            assignment = parent._assignment(self.slot)
            known = parent.inspections.get(assignment.asset_id) if assignment else None
        task = PreviewTask(
            serial, original, self.source, recipe, execution=self._execution(), inspection=known
        )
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
        if self.closed:
            return
        if serial != self.serial and (
            not original
            or self.canvas.image is not None
            or source_signature(self.source) != signature
        ):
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
        self._update_summary()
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
            f"{result.result.representative}\n{result.result.upscale_notice}\n"
            f"Destination: {destination or 'Naming unresolved'}\n"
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

    def _prepare_upscale_model(self):
        from isc.services import super_resolution as sr

        selected = self.recipe().upscale_model

        def check_installed(cancel, progress):
            try:
                sr.verified_model(sr.model_path(selected), selected, cancel)
                return (selected, True)
            except sr.UpscaleUnavailable:
                return (selected, False)

        self.jobs = self.jobs or processing_jobs()
        task = PreviewTask(self.serial, False, None, None, operation=check_installed)
        self.tasks.append(task)
        self.status.setText("Checking AI model installation…")
        self.jobs.start(task, self._upscale_model_checked, self._upscale_progress)

    @Slot(int, int, str)
    def _upscale_progress(self, serial, value, message):
        if not self.closed and serial == self.serial:
            self.status.setText(message)

    @Slot(int, bool, object, object, object)
    def _upscale_model_checked(self, serial, original, result, error, signature):
        from isc.services import super_resolution as sr

        if self.closed or serial != self.serial:
            return
        if error:
            self.status.setText(str(error))
            return
        selected, ready = result
        model = sr.descriptor(selected)
        if selected != self.recipe().upscale_model:
            self.status.setText("Selected AI model changed; prepare again")
            return
        if ready:
            self.status.setText(f"{model.label}: Already installed and ready")
            return
        text = (
            f"{model.label}; native 4×; {model.terms}\n"
            f"Official checkpoint: {model.checkpoint_url}\n"
            "Hosted ONNX distribution is not configured. Select the verified local ONNX "
            "export described in docs/super-resolution.md (no runtime conversion).\n"
            f"Size: {model.size / 1_000_000:.2f} MB; locally calculated SHA-256:\n"
            f"{model.checksum}\nInstall outside projects: {sr.model_path(selected)}\n"
            "Continue to select the local file? No download will occur."
        )
        if (
            QMessageBox.question(
                self,
                "Prepare AI upscale model",
                text,
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                QMessageBox.StandardButton.No,
            )
            != QMessageBox.StandardButton.Yes
        ):
            return
        path, _ = QFileDialog.getOpenFileName(
            self, "Verified Real-ESRGAN x4plus ONNX", "", "ONNX model (*.onnx)"
        )
        if not path or self.closed:
            return
        task = PreviewTask(
            self.serial,
            False,
            None,
            None,
            operation=lambda cancel, progress: sr.prepare_model(
                path, cancel=cancel, progress=progress, model_id=selected
            ),
        )
        self.tasks.append(task)
        self.status.setText("Preparing AI model…")
        self.jobs.start(task, self._upscale_prepared, self._upscale_progress)

    @Slot(int, bool, object, object, object)
    def _upscale_prepared(self, serial, original, result, error, signature):
        if not self.closed and serial == self.serial:
            self.status.setText(
                str(error)
                if error
                else "AI model prepared; refresh output preview explicitly when ready"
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
        if self.defaults_scope:
            for task in self.tasks:
                task.cancel.set()
            super().done(result)
            return
        self._cancel(cancel_original=True)
        # Jobs/signals belong to the application. Closed/deleted receivers ignore late delivery.
        self.canvas.image = None
        self.output.clear()
        super().done(result)


class ProcessingDefaultsDialog(ProcessingDialog):
    """Fixed-scope settings draft with no source, slot, preview or worker dependency."""

    def __init__(
        self, document, scope, parent=None, *, set_id=None, image_type_id=None, settings=None
    ):
        super().__init__(
            document,
            parent=parent,
            scope=scope,
            set_id=set_id,
            image_type_id=image_type_id,
            settings=settings,
        )
