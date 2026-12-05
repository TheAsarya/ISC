"""First usable desktop workflow; domain rules stay in core and I/O in services."""

import uuid
from copy import deepcopy
from dataclasses import dataclass, replace
from pathlib import Path

from jsonschema import ValidationError
from PySide6.QtCore import QEvent, QSize, Qt, QThreadPool, QTimer, Slot
from PySide6.QtGui import QAction, QColor, QImage, QKeySequence, QPalette, QPixmap
from PySide6.QtWidgets import (
    QApplication,
    QComboBox,
    QDialog,
    QFileDialog,
    QFormLayout,
    QGridLayout,
    QGroupBox,
    QHBoxLayout,
    QInputDialog,
    QLabel,
    QLayout,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMainWindow,
    QMessageBox,
    QPlainTextEdit,
    QProgressDialog,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QSpinBox,
    QSplitter,
    QStackedWidget,
    QStyle,
    QToolButton,
    QVBoxLayout,
    QWidget,
)

from isc.core.image_status import image_status
from isc.core.issues import Issue, Location
from isc.core.models import FolderPolicy, PathReference, SlotId, TemplateProvenance
from isc.core.operations import (
    add_set,
    assign_asset,
    change_count,
    change_folder,
    create_project,
    register_template,
    rename_set,
    update_field,
    update_manual_value,
)
from isc.core.paths import relative_problem
from isc.core.planning import build_plan
from isc.core.processing import effective_recipe
from isc.core.slots import effective_count, generate_slots
from isc.desktop.controls import ProcessingComboBox, icon_button
from isc.desktop.export_dialog import ExportReviewDialog
from isc.desktop.export_results import ExportResultsDialog
from isc.desktop.preferences import DialogDirectories
from isc.desktop.slots import SlotCard
from isc.desktop.workers import BackgroundTask, InspectionTask
from isc.services.assets import assign_local_image
from isc.services.contracts import describe_validation_error, load_document
from isc.services.exporting import execute_export, prepare_export
from isc.services.imaging import Inspection, image_issues, source_signature
from isc.services.persistence import ProjectDocument, load_project, reference_path, save_project
from isc.services.projects import parse_template
from isc.services.thumbnails import PreviewCache
from isc.services.web_import import prepare_web_import

STYLE = """
QWidget { color: #17243b; }
QLabel { background: transparent; }
QMainWindow, QWidget#workspace { background: #f3f5f9; color: #17243b; }
QToolBar { padding: 3px; spacing: 3px; background: #ffffff; border-bottom: 1px solid #dce2ed; }
QToolButton, QPushButton { padding: 3px 6px; }
QLabel#page-title { font-size: 24px; font-weight: 650; color: #17243b; }
QLabel#notice { color: #445674; padding: 8px; background: #e4ecfa; border-radius: 6px; }
QGroupBox { font-weight: 600; border: 1px solid #dce2ed; border-radius: 8px;
margin-top: 12px; padding: 14px 10px 8px; background: white; }
QGroupBox::title { subcontrol-origin: margin; left: 12px; padding: 0 4px; }
QListWidget { background: #ffffff; border: 1px solid #dce2ed; border-radius: 6px; padding: 5px; }
QListWidget::item { padding: 6px; border-radius: 4px; }
QListWidget::item:selected { background: #dce9ff; color: #123b74; }
QFrame#slot-card { background: white; border: 1px solid #d2dce9; border-radius: 8px; }
QLabel#slot-title { font-size: 15px; font-weight: 650; }
QLabel#image-preview { background: #edf1f7; border: 1px dashed #9baac0;
border-radius: 5px; color: #465773; }
QLabel#destination-name { color: #204d86; }
QLabel#slot-feedback { color: #91461c; }
QLineEdit, QComboBox, QSpinBox { padding: 5px; }
QScrollArea { border: none; background: transparent; }
"""


@dataclass(frozen=True)
class FolderDraft:
    """Raw desktop input, including values that cannot enter the saved model."""

    mode: str
    path: str


class MainWindow(QMainWindow):
    def __init__(self, *, settings=None):
        super().__init__()
        self.dialog_directories = DialogDirectories(settings)
        self.document: ProjectDocument | None = None
        self.dirty = False
        self.selected_set_id: str | None = None
        self._folder_drafts: dict[str, FolderDraft] = {}
        self.slot_cards: dict[SlotId, SlotCard] = {}
        self._type_rows = {}
        self._layout_state = None
        self._reflow_timer = QTimer(self)
        self._reflow_timer.setSingleShot(True)
        self._reflow_timer.timeout.connect(self._reflow_slots)
        self._scroll_restore = QTimer(self)
        self._scroll_restore.setSingleShot(True)
        self._scroll_restore.timeout.connect(self._restore_workspace_scroll)
        self._saved_scroll = 0
        self.type_descriptions = {}
        self.type_description_buttons = {}
        self.field_controls = {}
        self.field_feedback = {}
        self.count_controls = {}
        self._building = False
        self._generation = 0
        self._request_serial = 0
        self._requests = {}
        self._inspection_paths = {}
        self._pending_sources = {}
        self._request_sources = {}
        self._export_token = None
        self._jobs = {}
        self._background_jobs = {}
        self._exclusive_operation = False
        self._web_requests = {}
        self.inspections: dict[str, Inspection] = {}
        self.cache = PreviewCache()
        self.thread_pool = QThreadPool(self)
        self.thread_pool.setMaxThreadCount(2)
        self.source_timer = QTimer(self)
        self.source_timer.setInterval(2000)
        self.source_timer.timeout.connect(self._check_changed_sources)
        self.source_timer.start()
        self.resize(1240, 900)
        self.setMinimumSize(940, 650)
        palette = QPalette()
        for role, color in [
            (QPalette.ColorRole.Window, "#f3f5f9"),
            (QPalette.ColorRole.WindowText, "#17243b"),
            (QPalette.ColorRole.Base, "#ffffff"),
            (QPalette.ColorRole.AlternateBase, "#eef2f8"),
            (QPalette.ColorRole.Text, "#17243b"),
            (QPalette.ColorRole.Button, "#e8eef7"),
            (QPalette.ColorRole.ButtonText, "#17243b"),
            (QPalette.ColorRole.Highlight, "#dce9ff"),
            (QPalette.ColorRole.HighlightedText, "#123b74"),
        ]:
            palette.setColor(role, QColor(color))
        palette.setColor(QPalette.ColorGroup.Disabled, QPalette.ColorRole.Text, QColor("#778399"))
        palette.setColor(
            QPalette.ColorGroup.Disabled, QPalette.ColorRole.ButtonText, QColor("#778399")
        )
        self.setPalette(palette)
        QApplication.instance().setPalette(palette)
        self.setStyleSheet(STYLE)
        self._make_actions()
        workspace = QWidget()
        workspace.setObjectName("workspace")
        root = QVBoxLayout(workspace)
        self.pages = QStackedWidget()
        root.addWidget(self.pages)
        empty = QWidget()
        empty_layout = QVBoxLayout(empty)
        empty_layout.addStretch()
        welcome = QLabel("Start an image project")
        welcome.setObjectName("page-title")
        welcome.setAlignment(Qt.AlignmentFlag.AlignCenter)
        empty_layout.addWidget(welcome)
        explanation = QLabel(
            "Create an ongoing collection, load a template, then add your first set."
        )
        explanation.setAlignment(Qt.AlignmentFlag.AlignCenter)
        empty_layout.addWidget(explanation)
        buttons = QHBoxLayout()
        buttons.addStretch()
        for label, callback in [
            ("Create project…", self.new_dialog),
            ("Open project…", self.open_dialog),
        ]:
            button = QPushButton(label)
            button.clicked.connect(callback)
            buttons.addWidget(button)
        buttons.addStretch()
        empty_layout.addLayout(buttons)
        empty_layout.addStretch()
        self.pages.addWidget(empty)
        splitter = QSplitter()
        left = QWidget()
        navigation = QVBoxLayout(left)
        navigation.setContentsMargins(0, 0, 10, 0)
        navigation.addWidget(QLabel("PROJECT SETS"))
        self.navigator = QListWidget()
        self.navigator.currentItemChanged.connect(self._selection_changed)
        self.navigator.itemDoubleClicked.connect(lambda _: self.rename_set_dialog())
        navigation.addWidget(self.navigator)
        navigation_actions = QHBoxLayout()
        add = QPushButton("Add…")
        add.setAccessibleName("Add set")
        add.clicked.connect(self.add_set_dialog)
        navigation_actions.addWidget(add)
        self.rename_button = QPushButton("Rename…")
        self.rename_button.setAccessibleName("Rename set display name")
        self.rename_button.setEnabled(False)
        self.rename_button.clicked.connect(self.rename_set_dialog)
        navigation_actions.addWidget(self.rename_button)
        navigation.addLayout(navigation_actions)
        splitter.addWidget(left)
        editor_pane = QWidget()
        pane_layout = QVBoxLayout(editor_pane)
        pane_layout.setContentsMargins(0, 0, 0, 0)
        self.workspace_toolbar = QWidget()
        workspace_actions = QHBoxLayout(self.workspace_toolbar)
        workspace_actions.setContentsMargins(0, 0, 0, 0)
        workspace_actions.addWidget(QLabel("Image layout"))
        self.workspace_mode = ProcessingComboBox()
        self.workspace_mode.setAccessibleName("Image layout: Grouped or Compact")
        self.workspace_mode.addItem("Grouped", "grouped")
        self.workspace_mode.addItem("Compact", "compact")
        preferred = self.dialog_directories.settings.value("workspace/image_layout", "grouped")
        self.workspace_mode.setCurrentIndex(max(0, self.workspace_mode.findData(preferred)))
        workspace_actions.addWidget(self.workspace_mode)
        workspace_actions.addStretch()
        workspace_actions.addWidget(QLabel("Type"))
        self.workspace_type = QComboBox()
        self.workspace_type.setAccessibleName("Image type actions")
        self.workspace_type.setSizeAdjustPolicy(
            QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon
        )
        self.workspace_type.setMinimumContentsLength(10)
        self.workspace_type.setMaximumWidth(220)
        workspace_actions.addWidget(self.workspace_type)
        self.workspace_info = icon_button(
            self,
            "Show selected image-type description",
            QStyle.StandardPixmap.SP_MessageBoxInformation,
        )
        self.workspace_info.clicked.connect(self._show_workspace_type_description)
        workspace_actions.addWidget(self.workspace_info)
        self.workspace_add = QToolButton()
        self.workspace_add.setText("+")
        self.workspace_add.setAccessibleName("Add slot to selected image type")
        self.workspace_add.setToolTip("Add slot to selected image type")
        self.workspace_add.clicked.connect(
            lambda: self._add_slot(self.workspace_type.currentData())
        )
        workspace_actions.addWidget(self.workspace_add)
        workspace_actions.addWidget(QLabel("Image-type defaults"))
        self.type_defaults_button = icon_button(
            self, "Edit selected image-type processing defaults"
        )
        self.type_defaults_button.clicked.connect(self._workspace_type_processing)
        workspace_actions.addWidget(self.type_defaults_button)
        pane_layout.addWidget(self.workspace_toolbar)
        editor_scroll = self.editor_scroll = QScrollArea()
        editor_scroll.setWidgetResizable(True)
        editor_scroll.viewport().installEventFilter(self)
        self.workspace_mode.currentIndexChanged.connect(self._workspace_mode_changed)
        self.workspace_type.currentIndexChanged.connect(self._workspace_type_changed)
        editor = QWidget()
        self.editor_layout = QVBoxLayout(editor)
        self.project_box = QGroupBox("Project")
        self.project_form = QFormLayout(self.project_box)
        self.project_name = QLineEdit()
        self.project_name.setObjectName("project-name")
        self.project_name.textChanged.connect(self._project_name_changed)
        self.project_form.addRow("Name", self.project_name)
        output_row = QWidget()
        output_layout = QHBoxLayout(output_row)
        output_layout.setContentsMargins(0, 0, 0, 0)
        self.output_root = QLineEdit()
        self.output_root.setObjectName("output-root")
        self.output_root.textChanged.connect(self._output_changed)
        output_layout.addWidget(self.output_root)
        output_browse = QPushButton("Choose…")
        output_browse.clicked.connect(self._choose_output)
        output_layout.addWidget(output_browse)
        self.project_form.addRow("Output root", output_row)
        self.default_folder = ProcessingComboBox()
        self.default_folder.addItem("Subfolder pattern", "pattern")
        self.default_folder.addItem("Shared root", "root")
        self.default_folder.currentIndexChanged.connect(self._default_folder_changed)
        self.project_form.addRow("Default set folder", self.default_folder)
        self.folder_pattern = QLineEdit()
        self.folder_pattern.textChanged.connect(self._default_folder_changed)
        self.project_form.addRow("Folder pattern", self.folder_pattern)
        self.retention = ProcessingComboBox()
        for label, value in [
            ("Keep web originals in project", "keep"),
            ("Archive web originals with exports", "archive"),
            ("Discard working web originals after successful export", "discard"),
        ]:
            self.retention.addItem(label, value)
        self.retention.currentIndexChanged.connect(self._retention_changed)
        self.project_form.addRow("Web-original retention", self.retention)
        processing_defaults = self.project_processing_button = icon_button(
            self, "Edit project processing defaults"
        )
        processing_defaults.clicked.connect(lambda: self._edit_selected_processing("project"))
        self.project_form.addRow("Project processing defaults", processing_defaults)
        settings_row = QHBoxLayout()
        self.project_toggle = QToolButton()
        self.project_toggle.setText("Project settings")
        self.project_toggle.setCheckable(True)
        self.project_toggle.setArrowType(Qt.ArrowType.RightArrow)
        self.project_toggle.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextBesideIcon)
        self.project_toggle.toggled.connect(self.project_box.setVisible)
        self.project_toggle.toggled.connect(
            lambda checked: self.project_toggle.setArrowType(
                Qt.ArrowType.DownArrow if checked else Qt.ArrowType.RightArrow
            )
        )
        settings_row.addWidget(self.project_toggle)
        self.set_toggle = QToolButton()
        self.set_toggle.setText("Set settings")
        self.set_toggle.setCheckable(True)
        self.set_toggle.setArrowType(Qt.ArrowType.RightArrow)
        self.set_toggle.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextBesideIcon)
        settings_row.addWidget(self.set_toggle)
        settings_row.addStretch()
        self.editor_layout.addLayout(settings_row)
        self.editor_layout.addWidget(self.project_box)
        self.project_box.setVisible(False)
        self.set_box = QGroupBox("Selected set")
        self.set_form = QFormLayout(self.set_box)
        self.set_toggle.toggled.connect(self.set_box.setVisible)
        self.set_toggle.toggled.connect(
            lambda checked: self.set_toggle.setArrowType(
                Qt.ArrowType.DownArrow if checked else Qt.ArrowType.RightArrow
            )
        )
        self.editor_layout.addWidget(self.set_box)
        self.set_box.setVisible(False)
        self.grid_widget = QWidget()
        self.grid = QGridLayout(self.grid_widget)
        self.grid.setSizeConstraint(QLayout.SizeConstraint.SetMinimumSize)
        self.grid.setAlignment(Qt.AlignmentFlag.AlignTop | Qt.AlignmentFlag.AlignLeft)
        self.editor_layout.addWidget(self.grid_widget)
        self.feedback = QLabel("")
        self.feedback.setWordWrap(True)
        self.feedback.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        self.editor_layout.addWidget(self.feedback)
        self.editor_layout.addStretch()
        editor_scroll.setWidget(editor)
        pane_layout.addWidget(editor_scroll, 1)
        splitter.addWidget(editor_pane)
        splitter.setSizes([180, 1030])
        splitter.setStretchFactor(1, 1)
        self.pages.addWidget(splitter)
        self.setCentralWidget(workspace)
        self._workspace_type_changed()
        self._update_title()

    def _make_actions(self):
        toolbar = self.addToolBar("Project actions")
        toolbar.setMovable(False)
        toolbar.setIconSize(QSize(16, 16))
        toolbar.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextBesideIcon)
        file_menu = self.menuBar().addMenu("&File")
        definitions = [
            ("New project…", self.new_dialog, QKeySequence.StandardKey.New),
            ("Open project…", self.open_dialog, QKeySequence.StandardKey.Open),
            ("Save", self.save, QKeySequence.StandardKey.Save),
            ("Save As…", self.save_as, QKeySequence.StandardKey.SaveAs),
            ("Load template…", self.template_dialog, None),
            ("Add set…", self.add_set_dialog, None),
            ("Refresh sources", lambda: self.refresh_sources(force=True), None),
            ("Export selected set…", lambda: self.export_dialog(selected=True), None),
            ("Export project…", lambda: self.export_dialog(selected=False), None),
        ]
        self.actions_by_name = {}
        for text, callback, shortcut in definitions:
            action = QAction(text, self)
            action.triggered.connect(callback)
            if shortcut is not None:
                action.setShortcut(shortcut)
            compact = {
                "New project…": ("New", QStyle.StandardPixmap.SP_FileIcon),
                "Open project…": ("Open", QStyle.StandardPixmap.SP_DirOpenIcon),
                "Save": ("Save", QStyle.StandardPixmap.SP_DialogSaveButton),
                "Load template…": ("Template", QStyle.StandardPixmap.SP_FileDialogDetailedView),
                "Add set…": ("Add set", QStyle.StandardPixmap.SP_FileDialogNewFolder),
            }
            if text in compact:
                label, icon = compact[text]
                action.setIcon(self.style().standardIcon(icon))
                action.setIconText(label)
                toolbar.addAction(action)
            file_menu.addAction(action)
            self.actions_by_name[text] = action
        view_menu = self.menuBar().addMenu("&View")
        self.details_action = view_menu.addAction("Set details…", self.show_set_details)
        self.details_action.setEnabled(False)
        self.type_processing_action = view_menu.addAction(
            "Image-type processing defaults…", self._workspace_type_processing
        )
        self.type_processing_action.setEnabled(False)

    def _message(self, text: str):
        # Do not keep an accessibility setter or a valueChanged callback blocked in
        # a nested dialog loop. The parent stays modal, but the callback can return.
        self._message_box = QMessageBox(
            QMessageBox.Icon.Warning, "ISC", text, QMessageBox.StandardButton.Ok, self
        )
        self._message_box.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        self._message_box.open()

    def _update_title(self):
        name = self.document.project.project_name if self.document else "Welcome"
        self.setWindowTitle(f"{'* ' if self.dirty else ''}{name} — Image Set Creator")
        self.statusBar().showMessage(
            f"{'Unsaved changes' if self.dirty else 'Saved'} · {self.document.path}"
            if self.document
            else "Create or open a project to begin"
        )
        for name, action in self.actions_by_name.items():
            action.setEnabled(
                not self._exclusive_operation
                and (self.document is not None or name in {"New project…", "Open project…"})
            )

    def _changed(self):
        self.dirty = True
        self._update_title()
        self.update_feedback()

    def _maybe_save(self) -> bool:
        if self._exclusive_operation:
            self._message(
                "An export operation is running. Cancel it or wait for its result "
                "before switching/closing."
            )
            return False
        if not self.dirty:
            return True
        answer = QMessageBox.question(
            self,
            "Unsaved changes",
            "Save changes before continuing?",
            QMessageBox.StandardButton.Save
            | QMessageBox.StandardButton.Discard
            | QMessageBox.StandardButton.Cancel,
        )
        if answer == QMessageBox.StandardButton.Cancel:
            return False
        return self.save() if answer == QMessageBox.StandardButton.Save else True

    def closeEvent(self, event):
        if self._maybe_save():
            self.source_timer.stop()
            for task, _ in list(self._background_jobs.values()):
                task.cancel.set()
            self._generation += 1
            self.thread_pool.clear()
            self.thread_pool.waitForDone()
            event.accept()
        else:
            event.ignore()

    def _existing_choice(self, path):
        box = QMessageBox(
            QMessageBox.Icon.Question,
            "File already exists",
            f"{path} already exists. What would you like to do?",
            parent=self,
        )
        overwrite = box.addButton("Overwrite", QMessageBox.ButtonRole.AcceptRole)
        rename = box.addButton("Rename…", QMessageBox.ButtonRole.RejectRole)
        cancel = box.addButton(QMessageBox.StandardButton.Cancel)
        box.setDefaultButton(cancel)
        box.exec()
        return (
            "overwrite"
            if box.clickedButton() == overwrite
            else "rename"
            if box.clickedButton() == rename
            else "cancel"
        )

    def _select_project_destination(self, title, initial):
        attempted = str(initial)
        while True:
            path, _ = QFileDialog.getSaveFileName(
                self,
                title,
                attempted,
                "ISC projects (*.json)",
                options=QFileDialog.Option.DontConfirmOverwrite,
            )
            if not path:
                return None
            self.dialog_directories.remember("project", path)
            selected = Path(path)
            if not selected.exists():
                return selected
            choice = self._existing_choice(selected)
            if choice == "overwrite":
                return selected
            if choice == "cancel":
                return None
            attempted = path

    def new_dialog(self):
        path = self._select_project_destination(
            "Create project in a chosen folder",
            self.dialog_directories.directory("project") / "project.json",
        )
        if path:
            return self.new_project(path, path.stem, overwrite=True)
        return False

    def new_project(self, path: Path, project_name: str, *, overwrite=False) -> bool:
        if not self._maybe_save():
            return False
        try:
            if path.exists() and not overwrite:
                raise ValueError(
                    "A file already exists there. "
                    "Choose another filename or open the existing project."
                )
            project = create_project(
                "project-" + uuid.uuid4().hex, project_name, PathReference("project", "output")
            )
            self.set_document(save_project(project, path))
            return True
        except (OSError, ValueError) as error:
            self._message(str(error))
            return False

    def open_dialog(self):
        path, _ = QFileDialog.getOpenFileName(
            self,
            "Open ISC project",
            str(self.dialog_directories.directory("project")),
            "ISC projects (*.json)",
        )
        if path:
            self.dialog_directories.remember("project", path)
            self.open_path(Path(path))

    def open_path(self, path: Path) -> bool:
        if not self._maybe_save():
            return False
        try:
            self.set_document(load_project(path))
            return True
        except ValidationError as error:
            self._message(f"Could not open project: {describe_validation_error(error)}")
            return False
        except Exception as error:
            self._message(f"Could not open project: {error}")
            return False

    def set_document(self, document: ProjectDocument, *, preserve_sources=False):
        preserve_sources = bool(
            preserve_sources
            and self.document
            and self.document.project.project_id == document.project.project_id
            and self.document.path.absolute() == document.path.absolute()
        )
        if not preserve_sources:
            for task, _ in list(self._background_jobs.values()):
                task.cancel.set()
            self._web_requests.clear()
            self._generation += 1
            self._requests.clear()
            self._inspection_paths.clear()
            self._pending_sources.clear()
            self._request_sources.clear()
            self.inspections.clear()
            self.cache.clear()
            self._export_token = None
        self._folder_drafts.clear()
        self.document = document
        self.dirty = False
        if preserve_sources:
            current_assets = {a.id: a for a in document.project.assets}
            for asset_id, result in list(self.inspections.items()):
                asset = current_assets.get(asset_id)
                try:
                    path = (
                        reference_path(asset.original_reference or asset.reference, document.path)
                        if asset
                        else None
                    )
                    unchanged = path is not None and (
                        str(path.absolute()) == self._inspection_paths.get(asset_id)
                        and source_signature(path) == result.signature
                    )
                except ValueError:
                    unchanged = False
                if not unchanged:
                    self.inspections.pop(asset_id, None)
                    self._inspection_paths.pop(asset_id, None)
        self.project_toggle.setChecked(False)
        self.set_toggle.setChecked(False)
        self._building = True
        self.project_name.setText(document.project.project_name)
        self.retention.setCurrentIndex(
            self.retention.findData(document.project.web_original_retention)
        )
        self.output_root.setText(document.project.output.root.path)
        policy = document.project.output.default_set_folder
        self.default_folder.setCurrentIndex(self.default_folder.findData(policy.mode))
        self.folder_pattern.setText(policy.pattern or "")
        self.folder_pattern.setEnabled(policy.mode == "pattern")
        self._building = False
        self.pages.setCurrentIndex(1)
        self._refresh_navigator()
        self._update_title()
        self.refresh_sources()

    def save(self) -> bool:
        return self.save_to(self.document.path) if self.document else False

    def save_as(self) -> bool:
        if not self.document:
            return False
        path = self._select_project_destination("Save project as", self.document.path)
        return self.save_to(Path(path)) if path else False

    def save_to(self, path: Path) -> bool:
        if self._exclusive_operation:
            return False
        if not self.document:
            return False
        try:
            if not self.project_name.text() or not self.output_root.text():
                raise ValueError("Project name and output root must not be empty")
            if self.default_folder.currentData() == "pattern" and not self.folder_pattern.text():
                raise ValueError("Enter a folder pattern or choose the shared root")
            folder_errors = [
                problem
                for set_id, draft in self._folder_drafts.items()
                if (problem := self._apply_folder_draft(set_id, draft))
            ]
            if folder_errors:
                raise ValueError("\n".join(folder_errors))
            self._project_name_changed()
            self._output_changed()
            self._default_folder_changed()
            saved = save_project(self.document.project, path, previous_path=self.document.path)
            self.document = saved
            self.dirty = False
            self.output_root.setText(saved.project.output.root.path)
            self._update_title()
            self._check_changed_sources()
            return True
        except Exception as error:
            self._message(f"Save failed; previous file is unchanged.\n{error}")
            return False

    def template_dialog(self):
        if not self.document:
            return
        path, _ = QFileDialog.getOpenFileName(
            self,
            "Load set-type template",
            str(self.dialog_directories.directory("template")),
            "ISC templates (*.toml)",
        )
        if path:
            self.dialog_directories.remember("template", path)
            self.load_template(Path(path))

    def load_template(self, path: Path) -> bool:
        if not self.document:
            return False
        try:
            template = parse_template(load_document(path))
            result = register_template(
                self.document.project,
                template,
                TemplateProvenance(source=str(path.absolute()), version=template.template_version),
            )
            if not result.accepted:
                raise ValueError("; ".join(issue.message for issue in result.issues))
            self._changed()
            return True
        except ValidationError as error:
            self._message(f"Could not register template: {describe_validation_error(error)}")
            return False
        except Exception as error:
            self._message(f"Could not register template: {error}")
            return False

    def add_set_dialog(self):
        if not self.document:
            return
        templates = self.document.project.templates
        if not templates:
            self._message("Load a template first, then add a set from it.")
            return
        labels = [
            f"{entry.template.label} v{entry.template.template_version}" for entry in templates
        ]
        label, accepted = QInputDialog.getItem(self, "Add a set", "Template", labels, 0, False)
        if accepted:
            self.add_set(templates[labels.index(label)].template.template_id)

    def add_set(self, template_id: str) -> str | None:
        if not self.document:
            return None
        set_id = "set-" + uuid.uuid4().hex[:12]
        result = add_set(self.document.project, set_id, template_id)
        if not result.accepted:
            self._message("; ".join(issue.message for issue in result.issues))
            return None
        self._changed()
        self._refresh_navigator(set_id)
        return set_id

    def _refresh_navigator(self, selected: str | None = None):
        selected = selected or self.selected_set_id
        self.navigator.blockSignals(True)
        self.navigator.clear()
        for instance in self.document.project.sets:
            item = QListWidgetItem(instance.display_name)
            item.setData(Qt.ItemDataRole.UserRole, instance.id)
            self.navigator.addItem(item)
        self.navigator.blockSignals(False)
        row = next(
            (
                i
                for i in range(self.navigator.count())
                if self.navigator.item(i).data(Qt.ItemDataRole.UserRole) == selected
            ),
            0,
        )
        if self.navigator.count():
            self.navigator.setCurrentRow(row)
        else:
            self.selected_set_id = None
            self.rename_button.setEnabled(False)
            self.details_action.setEnabled(False)
            self._render_set()

    def _selection_changed(self, current, previous):
        self.selected_set_id = current.data(Qt.ItemDataRole.UserRole) if current else None
        self.rename_button.setEnabled(current is not None)
        self.details_action.setEnabled(current is not None)
        self._render_set()

    def rename_set_dialog(self):
        instance, _ = self._selected()
        if instance is None:
            return
        name, accepted = QInputDialog.getText(
            self,
            "Rename set",
            "Display name (also used by {set_name} folder patterns)",
            text=instance.display_name,
        )
        if accepted:
            result = rename_set(self.document.project, instance.id, name)
            if not result.accepted:
                self._message("; ".join(i.message for i in result.issues))
                return
            self.navigator.currentItem().setText(instance.display_name)
            self._changed()

    def show_set_details(self):
        instance, template = self._selected()
        if instance is None:
            return
        entry = next(
            (
                t
                for t in self.document.project.templates
                if t.template.template_id == instance.template_id
            ),
            None,
        )
        provenance = entry.provenance if entry else None
        source = (
            provenance.source if provenance and provenance.source is not None else "Not recorded"
        )
        version = (
            provenance.version if provenance and provenance.version is not None else "Not recorded"
        )
        lines = [
            f"Display name: {instance.display_name}",
            f"Project ID: {self.document.project.project_id}",
            f"Set ID: {instance.id}",
            f"Template ID: {instance.template_id}",
            f"Template version: {template.template_version if template else 'Unresolved'}",
            f"Provenance source: {source}",
            f"Provenance version (informational): {version}",
        ]
        self._details_box = QMessageBox(
            QMessageBox.Icon.Information,
            "Set details",
            "\n".join(lines),
            QMessageBox.StandardButton.Ok,
            self,
        )
        self._details_box.setTextFormat(Qt.TextFormat.PlainText)
        self._details_box.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        self._details_box.open()

    def _selected(self):
        if not self.document:
            return None, None
        instance = next(
            (s for s in self.document.project.sets if s.id == self.selected_set_id), None
        )
        template = next(
            (
                t.template
                for t in self.document.project.templates
                if instance and t.template.template_id == instance.template_id
            ),
            None,
        )
        return instance, template

    def _render_set(self):
        self._building = True

        def retire(item):
            if item is None:
                return
            widget = item.widget()
            if widget is not None:
                # Defer native destruction when rebuilding from queued service completion.
                for child in [widget, *widget.findChildren(QWidget)]:
                    child.blockSignals(True)
                widget.hide()
                widget.deleteLater()
            elif item.layout() is not None:
                nested = item.layout()
                while nested.count():
                    retire(nested.takeAt(0))
                nested.deleteLater()

        while self.set_form.rowCount():
            row = self.set_form.takeRow(0)
            retire(row.labelItem)
            retire(row.fieldItem)
        self.field_controls.clear()
        self.field_feedback.clear()
        self.count_controls.clear()
        instance, template = self._selected()
        if not instance or not template:
            self.set_form.addRow(QLabel("Load a template and add a set to begin."))
        else:
            self.set_box.setTitle(f"Selected set · {template.label}")
            for definition in template.fields:
                value = instance.fields.get(definition.id)
                if definition.kind == "choice":
                    control = ProcessingComboBox()
                    control.addItem("— Unfilled —", None)
                    for choice in definition.choices:
                        control.addItem(choice.label, choice.id)
                    if value is not None and control.findData(value) < 0:
                        control.addItem(f"Invalid saved value: {value}", value)
                    control.setCurrentIndex(max(0, control.findData(value)))
                    control.currentIndexChanged.connect(
                        lambda _, f=definition.id, c=control: self._field_changed(
                            f, c.currentData()
                        )
                    )
                elif (
                    definition.kind == "integer"
                    and definition.maximum <= 2147483647
                    and (
                        value is None or (type(value) is int and -1 <= value <= definition.maximum)
                    )
                ):
                    control = QSpinBox()
                    control.setRange(-1, max(definition.maximum, 0))
                    control.setSpecialValueText("Unfilled")
                    control.setValue(value if type(value) is int else -1)
                    control.valueChanged.connect(
                        lambda v, f=definition.id: self._field_changed(f, None if v == -1 else v)
                    )
                else:
                    control = QLineEdit("" if value is None else str(value))
                    control.setPlaceholderText("Required" if definition.is_required else "Optional")
                    control.textChanged.connect(
                        lambda v, f=definition.id, kind=definition.kind: self._field_changed(
                            f, int(v) if kind == "integer" and v.isdecimal() else v
                        )
                    )
                control.setObjectName(f"field-{definition.id}")
                self.field_controls[definition.id] = control
                container = QWidget()
                layout = QVBoxLayout(container)
                layout.setContentsMargins(0, 0, 0, 0)
                layout.addWidget(control)
                feedback = self._information_box("")
                feedback.setObjectName(f"feedback-{definition.id}")
                layout.addWidget(feedback)
                self.field_feedback[definition.id] = feedback
                self.set_form.addRow(
                    definition.label + (" *" if definition.is_required else ""), container
                )
            count_row = QWidget()
            count_layout = QHBoxLayout(count_row)
            count_layout.setContentsMargins(0, 0, 0, 0)
            for image_type in template.image_types:
                card = image_type.cardinality
                control = QSpinBox()
                control.setRange(card.minimum, min(card.maximum, 2147483647))
                control.setValue(effective_count(instance, image_type))
                control.setObjectName(f"count-{image_type.id}")
                control.valueChanged.connect(
                    lambda value, t=image_type.id: self._count_changed(t, value)
                )
                self.count_controls[image_type.id] = control
                count_layout.addWidget(QLabel(image_type.label))
                count_layout.addWidget(control)
                control.setToolTip(f"Allowed active count: {card.minimum}–{card.maximum}")
            self.set_form.addRow("Active slot counts", count_row)
            folder = ProcessingComboBox()
            for label, mode in [
                ("Inherit project policy", "inherit"),
                ("Shared output root", "root"),
                ("Custom relative subfolder", "custom"),
            ]:
                folder.addItem(label, mode)
            draft = self._folder_drafts.get(
                instance.id,
                FolderDraft(instance.output_folder.mode, instance.output_folder.path or ""),
            )
            folder.setCurrentIndex(folder.findData(draft.mode))
            self.set_folder_mode = folder
            self.set_folder_path = QLineEdit(draft.path)
            self.set_folder_path.setEnabled(draft.mode == "custom")
            folder.currentIndexChanged.connect(self._set_folder_changed)
            self.set_folder_path.textChanged.connect(self._remember_folder_draft)
            self.set_folder_path.editingFinished.connect(self._set_folder_changed)
            retention = ProcessingComboBox()
            for label, value in [
                ("Inherit project policy", "inherit"),
                ("Keep in project", "keep"),
                ("Archive with exports", "archive"),
                ("Discard after successful export", "discard"),
            ]:
                retention.addItem(label, value)
            retention.setCurrentIndex(
                retention.findData(instance.overrides.get("web_original_retention", "inherit"))
            )
            retention.currentIndexChanged.connect(
                lambda _: self._set_retention_changed(retention.currentData())
            )
            self.set_form.addRow("Web-original retention", retention)
            set_processing = icon_button(self, "Edit set processing defaults")
            set_processing.clicked.connect(lambda: self._edit_selected_processing("set"))
            self.set_form.addRow("Set processing defaults", set_processing)
            self.set_form.addRow("Set output folder", folder)
            self.set_form.addRow("Custom subfolder", self.set_folder_path)
            self.set_folder_feedback = QLabel(self._folder_draft_problem(instance.id, draft) or "")
            self.set_folder_feedback.setWordWrap(True)
            self.set_form.addRow(self.set_folder_feedback)
        self._building = False
        if (
            instance
            and instance.id in self._folder_drafts
            and self._folder_draft_problem(instance.id, self._folder_drafts[instance.id])
        ):
            self.set_toggle.setChecked(True)
        self._render_slots()

    def _render_slots(self):
        retired = set(self.slot_cards.values()) | {
            widget for rows in self._type_rows.values() for widget in rows
        }
        while self.grid.count():
            item = self.grid.takeAt(0)
            if item.widget():
                retired.add(item.widget())
        for widget in retired:
            widget.deleteLater()
        self._grid_error = None
        self.slot_cards.clear()
        self.type_descriptions.clear()
        self.type_description_buttons.clear()
        self._type_rows.clear()
        self._layout_state = None
        instance, template = self._selected()
        previous_type = self.workspace_type.currentData()
        self.workspace_type.blockSignals(True)
        self.workspace_type.clear()
        if template:
            for image_type in template.image_types:
                self.workspace_type.addItem(image_type.label, image_type.id)
            self.workspace_type.setCurrentIndex(max(0, self.workspace_type.findData(previous_type)))
        self.workspace_type.blockSignals(False)
        self._workspace_type_changed()
        if instance and template:
            try:
                slots = generate_slots(instance, template)
                for image_type in template.image_types:
                    heading = QWidget()
                    heading_layout = QHBoxLayout(heading)
                    heading_layout.setContentsMargins(0, 0, 0, 0)
                    label = QLabel(image_type.label)
                    label.setWordWrap(True)
                    label.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
                    heading_layout.addWidget(label)
                    add = icon_button(
                        self,
                        f"Add slot: {image_type.label}",
                        QStyle.StandardPixmap.SP_FileDialogNewFolder,
                    )
                    add.setText("+")
                    add.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextOnly)
                    add.setObjectName(f"add-slot-{image_type.id}")
                    add.setEnabled(
                        effective_count(instance, image_type) < image_type.cardinality.maximum
                    )
                    add.clicked.connect(lambda _, t=image_type.id: self._add_slot(t))
                    heading_layout.addWidget(add)
                    heading_layout.addStretch()
                    rows = [heading]
                    if image_type.description:
                        rows.append(self._type_information(image_type))
                    self._type_rows[image_type.id] = rows
                    for slot in (s for s in slots if s.image_type_id == image_type.id):
                        minimum = image_type.cardinality.minimum
                        context = (
                            f"Required type · at least {minimum} assigned"
                            if minimum
                            else "Optional image type"
                        )
                        descriptions = [
                            f"{definition.label}\n{definition.description}"
                            for definition in template.fields
                            if definition.description
                        ]
                        if (
                            image_type.type_variable is not None
                            and image_type.type_variable.description
                        ):
                            variable = image_type.type_variable
                            descriptions.append(f"{variable.label}\n{variable.description}")
                        card = SlotCard(
                            slot,
                            image_type.label,
                            context,
                            description="\n\n".join(descriptions),
                        )
                        if image_type.type_variable is not None:
                            definition = image_type.type_variable
                            value = next(
                                (
                                    v.value
                                    for v in instance.manual_values or ()
                                    if (v.image_type_id, v.index)
                                    == (slot.image_type_id, slot.index)
                                ),
                                "",
                            )
                            card.manual_control = QLineEdit(str(value))
                            card.manual_control.setObjectName(
                                f"manual-{slot.image_type_id}-{slot.index}"
                            )
                            card.manual_control.setAccessibleName(
                                f"{image_type.label} slot {slot.index}: {definition.label}"
                            )
                            card.layout().insertWidget(2, QLabel(definition.label))
                            card.layout().insertWidget(3, card.manual_control)
                            card.manual_control.textChanged.connect(
                                lambda text, identity=slot, kind=definition.kind: (
                                    self._manual_changed(identity, kind, text)
                                )
                            )
                        card.browse_requested.connect(self._browse_slot)
                        card.clear_requested.connect(self._clear_slot)
                        card.file_dropped.connect(self._assign_path)
                        card.web_dropped.connect(self._import_web)
                        card.processing_requested.connect(self._edit_processing)
                        card.add_requested.connect(lambda slot: self._add_slot(slot.image_type_id))
                        card.drop_rejected.connect(self._message)
                        self.slot_cards[slot] = card
            except ValueError as error:
                self._grid_error = QLabel(str(error))
        self._reflow_slots()
        self.update_feedback()

    def eventFilter(self, watched, event):
        if (
            hasattr(self, "editor_scroll")
            and watched is self.editor_scroll.viewport()
            and event.type() == QEvent.Type.Resize
        ):
            self._reflow_timer.start(0)
        return super().eventFilter(watched, event)

    def _workspace_mode_changed(self):
        self.dialog_directories.settings.setValue(
            "workspace/image_layout", self.workspace_mode.currentData()
        )
        self.dialog_directories.settings.sync()
        self._layout_state = None
        self._reflow_slots()

    def _workspace_type_changed(self):
        instance, template = self._selected()
        image_type = (
            next(
                (t for t in template.image_types if t.id == self.workspace_type.currentData()), None
            )
            if template
            else None
        )
        self.workspace_info.setEnabled(bool(image_type and image_type.description))
        self.workspace_add.setEnabled(
            bool(
                image_type
                and instance
                and effective_count(instance, image_type) < image_type.cardinality.maximum
            )
        )
        self.type_processing_action.setEnabled(image_type is not None)
        self.type_defaults_button.setEnabled(image_type is not None)
        self.workspace_type.setToolTip(image_type.label if image_type else "No image type")

    def _workspace_type_processing(self):
        if self.workspace_type.currentData() is not None:
            self._edit_type_processing(self.workspace_type.currentData())

    def _show_workspace_type_description(self):
        _, template = self._selected()
        image_type = (
            next(
                (t for t in template.image_types if t.id == self.workspace_type.currentData()), None
            )
            if template
            else None
        )
        if image_type is None or not image_type.description:
            return
        dialog = QDialog(self)
        dialog.setWindowTitle(image_type.label)
        layout = QVBoxLayout(dialog)
        description = QPlainTextEdit()
        description.setReadOnly(True)
        description.setPlainText(image_type.description)
        description.setAccessibleName("Image-type description")
        layout.addWidget(description)
        close = QPushButton("Close")
        close.clicked.connect(dialog.accept)
        layout.addWidget(close)
        dialog.resize(self.size() * 0.5)
        dialog.exec()

    def _restore_workspace_scroll(self):
        self.editor_scroll.verticalScrollBar().setValue(self._saved_scroll)

    def _reflow_slots(self):
        if not hasattr(self, "grid"):
            return
        available = (
            self.editor_scroll.viewport().width()
            - self.editor_layout.contentsMargins().left()
            - self.editor_layout.contentsMargins().right()
        )
        spacing = max(0, self.grid.horizontalSpacing())
        minimum = max(
            (
                max(
                    card.minimumWidth(),
                    self.cache.preview_edge
                    + card.layout().contentsMargins().left()
                    + card.layout().contentsMargins().right()
                    + card.frameWidth() * 2,
                )
                for card in self.slot_cards.values()
            ),
            default=240,
        )
        margins = self.grid.contentsMargins()
        columns = max(
            1, (available - margins.left() - margins.right() + spacing) // (minimum + spacing)
        )
        state = (self.workspace_mode.currentData(), columns)
        if self._layout_state == state:
            return
        self._layout_state = state
        self._saved_scroll = self.editor_scroll.verticalScrollBar().value()
        while self.grid.count():
            self.grid.takeAt(0)  # Keep widgets, focus, previews and their signal connections.
        for column in range(self.grid.columnCount()):
            self.grid.setColumnStretch(column, 0)
        for column in range(columns):
            self.grid.setColumnStretch(column, 1)
        grouped = state[0] == "grouped"
        instance, template = self._selected()
        types = {t.id: t for t in template.image_types} if template else {}
        row, column = 0, 0
        for type_id, headers in self._type_rows.items():
            if grouped:
                if column:
                    row, column = row + 1, 0
                for header in headers:
                    header.show()
                    self.grid.addWidget(header, row, 0, 1, columns)
                    row += 1
            else:
                for header in headers:
                    header.hide()
            for slot, card in self.slot_cards.items():
                if slot.image_type_id != type_id:
                    continue
                image_type = types[type_id]
                card.add_button.setVisible(not grouped)
                card.add_button.setEnabled(
                    effective_count(instance, image_type) < image_type.cardinality.maximum
                )
                self.grid.addWidget(card, row, column)
                column += 1
                if column == columns:
                    row, column = row + 1, 0
        if getattr(self, "_grid_error", None) is not None:
            self.grid.addWidget(self._grid_error, row + 1, 0, 1, columns)
        self.grid.invalidate()
        self.grid.activate()
        self._scroll_restore.start(0)

    def _add_slot(self, image_type_id):
        instance, template = self._selected()
        image_type = next(t for t in template.image_types if t.id == image_type_id)
        self._count_changed(image_type_id, effective_count(instance, image_type) + 1)

    def _edit_type_processing(self, image_type_id):
        self._edit_defaults("image type in set", image_type_id)

    def _type_information(self, image_type):
        """One shared description per declared image type, not one long copy per slot."""
        container = QWidget()
        layout = QVBoxLayout(container)
        layout.setContentsMargins(0, 0, 0, 0)
        header = QHBoxLayout()
        title = QLabel(image_type.label)
        title.setWordWrap(True)
        title.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
        header.addWidget(title)
        button = QToolButton()
        button.setIcon(self.style().standardIcon(QStyle.StandardPixmap.SP_MessageBoxInformation))
        button.setObjectName(f"type-description-toggle-{image_type.id}")
        button.setCheckable(True)
        button.setToolTip("Show or hide image-type description")
        button.setAccessibleName(f"Show image-type description: {image_type.label}")
        header.addWidget(button)
        header.addStretch()
        layout.addLayout(header)
        information = self._information_box(image_type.description)
        information.setObjectName(f"type-description-{image_type.id}")
        information.hide()
        layout.addWidget(information)
        button.toggled.connect(information.setVisible)
        button.toggled.connect(
            lambda expanded: button.setAccessibleName(
                f"{'Hide' if expanded else 'Show'} image-type description: {image_type.label}"
            )
        )
        self.type_descriptions[image_type.id] = information
        self.type_description_buttons[image_type.id] = button
        return container

    @staticmethod
    def _information_box(text):
        label = QLabel(text)
        label.setTextFormat(Qt.TextFormat.PlainText)
        label.setWordWrap(True)
        label.setTextInteractionFlags(
            Qt.TextInteractionFlag.TextSelectableByMouse
            | Qt.TextInteractionFlag.TextSelectableByKeyboard
        )
        label.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        label.setStyleSheet("padding: 6px; background: #e4ecfa; border-radius: 4px;")
        label.setVisible(bool(text))
        return label

    def _manual_changed(self, slot, kind, text):
        value = text
        if kind == "integer":
            try:
                value = int(text)
            except ValueError:
                pass
        update_manual_value(self.document.project, slot, value)
        self._changed()

    def _field_changed(self, field_id, value):
        if self._building:
            return
        update_field(self.document.project, self.selected_set_id, field_id, value)
        self._changed()

    def _count_changed(self, image_type_id, value):
        if self._building:
            return
        result = change_count(self.document.project, self.selected_set_id, image_type_id, value)
        if not result.accepted and any(i.code == "occupied_count_reduction" for i in result.issues):
            instance, _ = self._selected()
            snapshot = deepcopy(instance)
            details = "\n".join(
                f"{slot.image_type_id}/{slot.index}: "
                + "; ".join(
                    [
                        f"image={a.asset_id}"
                        for a in instance.assignments
                        if (a.image_type_id, a.index) == (slot.image_type_id, slot.index)
                    ]
                    + [
                        f"identifier={v.value!r}"
                        for v in instance.manual_values or ()
                        if (v.image_type_id, v.index) == (slot.image_type_id, slot.index)
                    ]
                    + [
                        f"processing={v}"
                        for v in instance.slot_processing or ()
                        if (v.image_type_id, v.index) == (slot.image_type_id, slot.index)
                    ]
                )
                for slot in result.affected_slots
            )
            if (
                QMessageBox.question(
                    self,
                    "Remove edited slots?",
                    "Discard these trailing-slot edits and assignments? "
                    "Source files remain untouched.\n" + details,
                    QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                    QMessageBox.StandardButton.No,
                )
                == QMessageBox.StandardButton.Yes
            ):
                current, _ = self._selected()
                if current == snapshot:
                    result = change_count(
                        self.document.project,
                        self.selected_set_id,
                        image_type_id,
                        value,
                        confirm=True,
                    )
                else:
                    self._message(
                        "Slot data changed during confirmation; review count reduction again"
                    )
        if not result.accepted:
            affected = ", ".join(f"{s.image_type_id}/{s.index}" for s in result.affected_slots)
            self._message(
                "; ".join(issue.message for issue in result.issues)
                + (f"\nOccupied slots: {affected}" if affected else "")
            )
            control = self.count_controls[image_type_id]
            instance, template = self._selected()
            image_type = next(t for t in template.image_types if t.id == image_type_id)
            control.blockSignals(True)
            control.setValue(effective_count(instance, image_type))
            control.blockSignals(False)
            return
        control = self.count_controls.get(image_type_id)
        if control:
            control.blockSignals(True)
            control.setValue(value)
            control.blockSignals(False)
        self._changed()
        self._render_slots()

    def _set_folder_changed(self):
        if self._building:
            return
        self._remember_folder_draft()
        self.set_folder_feedback.setText(
            self._apply_folder_draft(
                self.selected_set_id, self._folder_drafts[self.selected_set_id]
            )
            or ""
        )
        self.update_feedback()

    def _remember_folder_draft(self):
        if self._building:
            return
        draft = FolderDraft(self.set_folder_mode.currentData(), self.set_folder_path.text())
        self._folder_drafts[self.selected_set_id] = draft
        self.set_folder_path.setEnabled(draft.mode == "custom")
        self.set_folder_feedback.setText(
            self._folder_draft_problem(self.selected_set_id, draft) or ""
        )
        self._changed()

    def _folder_draft_problem(self, set_id: str, draft: FolderDraft) -> str | None:
        instance = next(s for s in self.document.project.sets if s.id == set_id)
        label = f"Set {instance.display_name} ({set_id})"
        if draft.mode == "custom":
            if not draft.path:
                return f"{label}: Enter the pending custom subfolder before saving."
            if problem := relative_problem(draft.path):
                return f"{label}: Custom subfolder {draft.path!r}: {problem}."
        return None

    def _apply_folder_draft(self, set_id: str, draft: FolderDraft) -> str | None:
        """Commit accepted input through core; return a set-specific error otherwise."""
        if problem := self._folder_draft_problem(set_id, draft):
            return problem
        policy = FolderPolicy(draft.mode, path=draft.path if draft.mode == "custom" else None)
        result = change_folder(self.document.project, set_id, policy)
        if not result.accepted:
            return f"Set {set_id}: " + "; ".join(issue.message for issue in result.issues)
        return None

    def _project_name_changed(self):
        if (
            self.document
            and not self._building
            and self.project_name.text() != self.document.project.project_name
        ):
            if self.project_name.text():
                self.document.project.project_name = self.project_name.text()
            self._changed()

    def _output_changed(self):
        if self.document and not self._building:
            value = self.output_root.text()
            if not value:
                self._changed()
                return
            root = PathReference("absolute" if Path(value).is_absolute() else "project", value)
            if root != self.document.project.output.root:
                self.document.project.output = replace(self.document.project.output, root=root)
                self._changed()

    def _choose_output(self):
        path = QFileDialog.getExistingDirectory(self, "Choose output root")
        if path:
            self.output_root.setText(path)
            self._output_changed()

    def _default_folder_changed(self):
        if not self.document or self._building:
            return
        mode = self.default_folder.currentData()
        self.folder_pattern.setEnabled(mode == "pattern")
        pattern = self.folder_pattern.text()
        if mode == "pattern" and not pattern:
            self._changed()
            return
        policy = FolderPolicy(mode, pattern=pattern if mode == "pattern" else None)
        if policy != self.document.project.output.default_set_folder:
            self.document.project.output = replace(
                self.document.project.output, default_set_folder=policy
            )
            self._changed()

    def _retention_changed(self):
        if self.document and not self._building:
            self.document.project.web_original_retention = self.retention.currentData()
            self._changed()

    def _set_retention_changed(self, value):
        instance, _ = self._selected()
        if instance and not self._building:
            instance.overrides["web_original_retention"] = value
            self._changed()

    def _run_service(self, title, operation, done):
        task = BackgroundTask(operation)
        token = uuid.uuid4().hex
        dialog = QProgressDialog(title, "Cancel", 0, 100, self)
        dialog.setWindowTitle(title)
        dialog.setMinimumDuration(0)
        dialog.setAutoClose(False)
        dialog.setAutoReset(False)
        dialog.canceled.connect(task.cancel.set)

        def show_progress(value, message):
            dialog.setRange(0, 0 if value < 0 else 100)
            if value >= 0:
                dialog.setValue(value)
            dialog.setLabelText(message)

        task.signals.progress.connect(show_progress)
        self._background_jobs[token] = (task, dialog)

        def completed(value, error):
            self._background_jobs.pop(token, None)
            dialog.close()
            done(value, error)

        task.signals.completed.connect(completed)
        self.thread_pool.start(task)
        return task

    def _import_web(self, slot, source):
        if (
            not self.document
            or self._exclusive_operation
            or not self._confirm_slot(slot, "Replace")
        ):
            return
        generation = self._generation
        original = self._assignment(slot)
        request = uuid.uuid4().hex
        self._web_requests[slot] = request
        project, path = deepcopy(self.document.project), self.document.path

        def complete(result, error):
            if (
                self._generation != generation
                or self._web_requests.get(slot) != request
                or self._assignment(slot) != original
            ):
                return
            self._web_requests.pop(slot, None)
            if error is not None:
                self._message(str(error))
                return
            candidate = deepcopy(self.document.project)
            asset = next(
                (a for a in candidate.assets if a.reference == result.asset.reference), result.asset
            )
            if not any(a.id == asset.id for a in candidate.assets):
                candidate.assets.append(asset)
            else:
                origins = list(asset.web_origins or ())
                for origin in result.asset.web_origins or ():
                    if origin not in origins:
                        origins.append(origin)
                updated = replace(
                    asset,
                    web_original=True,
                    web_origins=tuple(origins),
                    known_metadata=result.asset.known_metadata,
                )
                candidate.assets[candidate.assets.index(asset)] = updated
                asset = updated
            accepted = assign_asset(candidate, slot, asset.id)
            if not accepted.accepted:
                self._message("Import finished but slot changed; previous assignment retained")
                return
            self.document.project = candidate
            self._changed()
            self.refresh_sources()
            if result.note:
                self._message(result.note)

        self._run_service(
            "Import browser image",
            lambda cancel, progress: prepare_web_import(project, path, source, cancel, progress),
            complete,
        )

    def export_dialog(self, *, selected=False):
        if not self.document or self._exclusive_operation:
            return
        if self._background_jobs:
            self._message("Wait for or cancel outstanding imports before export review")
            return
        # All folder drafts must be accepted and the current project durable before export.
        if not self.save():
            return
        scope = {self.selected_set_id} if selected and self.selected_set_id else None
        if selected and scope is None:
            self._message("Select a set first")
            return
        self._exclusive_operation = True
        self.source_timer.stop()
        generation = self._generation
        token = self._export_token = object()
        self.centralWidget().setEnabled(False)
        for action in self.actions_by_name.values():
            action.setEnabled(False)
        snapshot = ProjectDocument(deepcopy(self.document.project), self.document.path)

        def live():
            return generation == self._generation and self._export_token is token

        def finish():
            if not live():
                return
            self._exclusive_operation = False
            self.centralWidget().setEnabled(True)
            self._update_title()
            self.source_timer.start()

        def reviewed(review, error):
            if not live():
                return
            if error is not None:
                finish()
                self._message(str(error))
                return
            settings = self.dialog_directories.settings
            policy = settings.value("export/collision_policy", "review")
            dialog = ExportReviewDialog(review, policy, self)
            if dialog.exec() != QDialog.DialogCode.Accepted:
                finish()
                return
            settings.setValue("export/collision_policy", dialog.policy.currentData())

            def exported(result, error):
                if not live():
                    return
                finish()
                if error is not None:
                    self._message(str(error))
                    return
                self.set_document(result.document, preserve_sources=True)
                self._export_result = result
                from isc.desktop.folders import open_existing_folder

                self._last_export_root = review.root
                if not hasattr(self, "open_export_folder"):
                    self.open_export_folder = QPushButton("Open export target folder")
                    self.statusBar().addPermanentWidget(self.open_export_folder)
                    self.open_export_folder.clicked.connect(
                        lambda: open_existing_folder(self._last_export_root)
                    )
                ExportResultsDialog(review, result, self).exec()

            decisions, partial = dialog.decisions(), dialog.partial.isChecked()
            from isc.desktop.execution import ExecutionChoice

            choice = ExecutionChoice(self)
            execution = choice.options(self.dialog_directories.settings)
            self._run_service(
                "Export reviewed outputs",
                lambda cancel, progress: execute_export(
                    review,
                    decisions,
                    partial=partial,
                    cancel=cancel,
                    progress=progress,
                    execution=execution,
                ),
                exported,
            )

        inspection_snapshot = dict(self.inspections)
        self._run_service(
            "Prepare export review",
            lambda cancel, progress: prepare_export(
                snapshot,
                scope,
                cancel,
                progress,
                inspections=inspection_snapshot,
                preview_cache=self.cache,
            ),
            reviewed,
        )

    def _assignment(self, slot):
        instance = next((s for s in self.document.project.sets if s.id == slot.set_id), None)
        return (
            next(
                (
                    a
                    for a in instance.assignments
                    if a.image_type_id == slot.image_type_id and a.index == slot.index
                ),
                None,
            )
            if instance
            else None
        )

    def _confirm_slot(self, slot, verb) -> bool:
        if self._assignment(slot) is None:
            return True
        return (
            QMessageBox.question(
                self,
                f"{verb} assigned image?",
                f"{verb} the assignment for {slot.image_type_id}/{slot.index}?\n"
                "The original file will not be deleted. Undo is planned for Stage 4.",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                QMessageBox.StandardButton.No,
            )
            == QMessageBox.StandardButton.Yes
        )

    def _browse_slot(self, slot):
        path, _ = QFileDialog.getOpenFileName(
            self,
            "Assign local image",
            "",
            "Images (*.png *.jpg *.jpeg *.jfif *.webp *.gif *.bmp "
            "*.tif *.tiff *.tga *.ico *.avif);;All files (*)",
        )
        if path:
            self._assign_path(slot, Path(path))

    def _edit_processing(self, slot):
        if not self.document or self._exclusive_operation:
            return
        from isc.desktop.processing_dialog import ProcessingDialog

        generation = self._generation
        assignment = self._assignment(slot)
        asset = next(
            (a for a in self.document.project.assets if assignment and a.id == assignment.asset_id),
            None,
        )
        source = (
            reference_path(asset.original_reference or asset.reference, self.document.path)
            if asset
            else None
        )
        if asset and asset.is_derivative and asset.original_reference is None:
            source = None
        dialog = ProcessingDialog(self.document, slot, source, self)
        if asset and asset.is_derivative and asset.original_reference is None:
            dialog.status.setText(
                "Untouched original discarded. Disable processing to copy the "
                "current output, or assign an original to process again."
            )
        accepted = dialog.exec() == QDialog.DialogCode.Accepted
        dialog.deleteLater()
        if accepted:
            if generation != self._generation or assignment != self._assignment(slot):
                self._message("Project or assignment changed; processing draft was not applied.")
                return
            current_assets = {a.id: a for a in self.document.project.assets}
            dialog.project.assets[:] = [current_assets.get(a.id, a) for a in dialog.project.assets]
            self.document.project = dialog.project
            self._changed()

    def _edit_selected_processing(self, scope):
        self._edit_defaults(scope)

    def _edit_defaults(self, scope, image_type_id=None):
        if not self.document or self._exclusive_operation:
            return
        from isc.desktop.processing_dialog import ProcessingDefaultsDialog

        instance, _ = self._selected()
        if scope != "project" and instance is None:
            return
        generation = self._generation
        set_id = instance.id if scope != "project" else None
        dialog = ProcessingDefaultsDialog(
            self.document, scope, self, set_id=set_id, image_type_id=image_type_id
        )
        accepted = dialog.exec() == QDialog.DialogCode.Accepted
        if accepted:
            if generation != self._generation:
                self._message("Project changed; defaults draft was not applied.")
            elif scope == "project":
                current = self.document.project
                current.output = replace(
                    current.output,
                    output_format=dialog.project.output.output_format,
                    processing=dialog.project.output.processing,
                )
                self._changed()
            else:
                current = next(s for s in self.document.project.sets if s.id == set_id)
                target = current.overrides
                if scope == "image type in set":
                    target = target.setdefault("image_types", {}).setdefault(image_type_id, {})
                draft = dialog._layer()
                for key in ("output_format", "processing"):
                    if key in draft:
                        target[key] = deepcopy(draft[key])
                    else:
                        target.pop(key, None)
                self._changed()
        dialog.deleteLater()

    def _assign_path(self, slot, path):
        if not self.document or not self._confirm_slot(slot, "Replace"):
            return
        try:
            assign_local_image(self.document.project, self.document.path, slot, Path(path))
            self._web_requests.pop(slot, None)
            self._changed()
            self.refresh_sources()
        except (OSError, ValueError) as error:
            self._message(str(error))

    def _clear_slot(self, slot):
        if not self.document or self._exclusive_operation:
            return
        if self._assignment(slot) is not None:
            if self._confirm_slot(slot, "Clear"):
                result = assign_asset(self.document.project, slot, None)
                if result.accepted:
                    self._web_requests.pop(slot, None)
                    self._changed()
            return
        instance, template = self._selected()
        if instance is None or instance.id != slot.set_id:
            return
        image_type = next(t for t in template.image_types if t.id == slot.image_type_id)
        count = effective_count(instance, image_type)
        if (
            count > image_type.cardinality.minimum
            and slot.index == image_type.cardinality.index_origin + count - 1
        ):
            self._count_changed(slot.image_type_id, count - 1)

    def refresh_sources(self, *, force=False):
        if not self.document:
            return
        assigned = {
            a.asset_id for instance in self.document.project.sets for a in instance.assignments
        }
        for asset in self.document.project.assets:
            if asset.id in assigned:
                self._request_inspection(asset, force=force)
        self.update_feedback()

    def _request_inspection(self, asset, *, force=False):
        try:
            path = reference_path(asset.original_reference or asset.reference, self.document.path)
            signature = source_signature(path)
        except ValueError as error:
            self.inspections[asset.id] = Inspection("missing", message=str(error))
            self._requests.pop(asset.id, None)
            return
        source = str(path.absolute())
        key = (self._generation, source, signature)
        if self._request_sources.get(asset.id) == key and asset.id in self._requests:
            return
        current = self.inspections.get(asset.id)
        unchanged = (
            current is not None
            and current.signature == signature
            and self._inspection_paths.get(asset.id) == source
        )
        if unchanged and not force:
            needs_thumbnail = current.status == "ready" and self._thumbnail_needed(
                asset.id, signature
            )
            if not needs_thumbnail:
                return
        if not unchanged:
            self.inspections.pop(asset.id, None)
        if key in self._pending_sources:
            request, subscribers = self._pending_sources[key]
            subscribers.add(asset.id)
            self._requests[asset.id] = request
            self._request_sources[asset.id] = key
            return
        if force:
            self.cache.invalidate(path)
        self._request_serial += 1
        request = self._request_serial
        self._requests[asset.id] = request
        self._request_sources[asset.id] = key
        self._pending_sources[key] = (request, {asset.id})
        task = InspectionTask(asset.id, self._generation, request, path, self.cache)
        task.source_key = key
        task.signals.completed.connect(self._inspection_finished)
        self._jobs[self._generation, asset.id, request] = task
        self.thread_pool.start(task)

    def _thumbnail_needed(self, asset_id, signature):
        return self.cache.peek(signature) is None and any(
            self._assignment(slot) is not None
            and self._assignment(slot).asset_id == asset_id
            and (card.preview.pixmap() is None or card.preview.pixmap().isNull())
            for slot, card in self.slot_cards.items()
        )

    def _check_changed_sources(self):
        if not self.document or self._exclusive_operation:
            return
        assigned = {
            a.asset_id for instance in self.document.project.sets for a in instance.assignments
        }
        serial = self._request_serial
        for asset in self.document.project.assets:
            if asset.id not in assigned:
                continue
            try:
                path = reference_path(
                    asset.original_reference or asset.reference, self.document.path
                )
                signature = source_signature(path)
            except ValueError:
                continue
            result = self.inspections.get(asset.id)
            if (
                result is None
                or result.signature != signature
                or self._inspection_paths.get(asset.id) != str(path.absolute())
                or (result.status == "ready" and self._thumbnail_needed(asset.id, signature))
            ):
                self._request_inspection(asset)
        if serial != self._request_serial:
            self.update_feedback()

    @Slot(str, int, int, object)
    def _inspection_finished(self, asset_id, generation, request, preview):
        task = self._jobs.pop((generation, asset_id, request), None)
        if generation != self._generation or not self.document:
            return
        source_key = getattr(task, "source_key", self._request_sources.get(asset_id))
        pending = self._pending_sources.get(source_key)
        if not pending or pending[0] != request:
            return
        self._pending_sources.pop(source_key, None)
        project = self.document.project
        assigned = {a.asset_id for instance in project.sets for a in instance.assignments}
        for subscriber in pending[1]:
            if self._requests.get(subscriber) != request:
                continue
            self._requests.pop(subscriber, None)
            self._request_sources.pop(subscriber, None)
            asset = next((a for a in project.assets if a.id == subscriber), None)
            if asset is None or subscriber not in assigned:
                continue
            try:
                path = reference_path(
                    asset.original_reference or asset.reference, self.document.path
                )
                signature = source_signature(path)
            except ValueError:
                continue
            if source_key[1] != str(path.absolute()) or preview.inspection.signature != signature:
                self._request_inspection(asset)
                continue
            inspection = preview.inspection
            self.inspections[subscriber] = inspection
            self._inspection_paths[subscriber] = str(path.absolute())
            if inspection.status == "ready" and asset.known_metadata != inspection.known_metadata():
                project.assets[project.assets.index(asset)] = replace(
                    asset, known_metadata=inspection.known_metadata()
                )
                self.dirty = True
                self._update_title()
            self.update_feedback(delivered=(subscriber, preview))

    def update_feedback(self, delivered=None):
        if not self.document:
            return
        project = self.document.project
        resolutions = {
            asset_id: result.extension
            for asset_id, result in self.inspections.items()
            if result.status == "ready" and result.extension is not None
        }
        plan = build_plan(project, resolutions)
        assets = {asset.id: asset for asset in self.document.project.assets}
        templates = {t.template.template_id: t.template for t in project.templates}
        all_image_issues = []
        for entry in plan.entries:
            card = self.slot_cards.get(entry.slot)
            if card is None:
                continue
            asset = assets.get(entry.asset_id)
            instance = next(s for s in project.sets if s.id == entry.slot.set_id)
            image_type = next(
                t
                for t in templates[instance.template_id].image_types
                if t.id == entry.slot.image_type_id
            )
            recipe = effective_recipe(project, instance, image_type, entry.slot.index)
            card.set_crop(recipe.crop)
            assigned = self._assignment(entry.slot) is not None
            count = effective_count(instance, image_type)
            removable = (
                not assigned
                and count > image_type.cardinality.minimum
                and entry.slot.index == image_type.cardinality.index_origin + count - 1
            )
            card.clear_button.setEnabled(assigned or removable)
            action = (
                "Clear assignment"
                if assigned
                else "Remove slot"
                if removable
                else "Empty slot cannot be removed"
            )
            card.clear_button.setAccessibleName(f"{action}: {image_type.label} {entry.slot.index}")
            card.clear_button.setToolTip(action + (" (keeps source file)" if assigned else ""))
            card.processing_info.clear()
            has_details = asset is not None or recipe.crop is not None
            card.status_details_button.setVisible(has_details)
            card.status_details.setVisible(has_details and card.status_details_button.isChecked())
            card.status_details.setText(
                "Source/output prediction unavailable until source inspection."
            )
            card.source.setText(asset.original_name if asset else "No image assigned")
            card.source.setToolTip(asset.reference.path if asset else "")
            card.destination.setText(entry.destination_preview or "Naming values unresolved")
            messages = [
                i.message
                for i in entry.issues
                if i.code not in {"unassigned_slot", "unresolved_extension"}
            ]
            if asset is None:
                card.preview.clear()
                card.preview.setText("Drop one local image\nor use Browse")
            else:
                result = self.inspections.get(asset.id)
                if result is None:
                    card.preview.clear()
                    card.preview.setText("Inspecting image…")
                else:
                    if result.status == "ready":
                        cached = (
                            delivered[1]
                            if delivered and delivered[0] == asset.id
                            else self.cache.peek(result.signature)
                        )
                        if cached is not None:
                            image = QImage.fromData(cached.png, "PNG")
                            card.preview.setPixmap(QPixmap.fromImage(image))
                        elif card.preview.pixmap() is None or card.preview.pixmap().isNull():
                            card.preview.setText("Preview evicted · Refresh sources to reload")
                        card.source.setText(
                            f"{asset.original_name}\n{result.format} · "
                            f"{result.width}×{result.height} · {result.byte_size:,} bytes\n"
                            f"{result.representative}"
                            + (
                                "\nTransparency: nonopaque pixels present"
                                if result.has_transparency
                                else "\nTransparency: opaque pixels"
                            )
                            + (" (alpha capable)" if result.alpha_capable else "")
                        )
                        if result.suffix_warning:
                            messages.append(result.suffix_warning)
                    else:
                        card.preview.clear()
                        card.preview.setText(
                            "Missing source" if result.status == "missing" else "Image unavailable"
                        )
                    location = Location(
                        project.project_id,
                        instance.id,
                        instance.template_id,
                        image_type.id,
                        entry.slot.index,
                    )
                    slot_issues = image_issues(result, None, location)
                    predicted = image_status(
                        result.width,
                        result.height,
                        result.format,
                        result.has_transparency,
                        recipe,
                        image_type.requirements,
                    )
                    card.processing_info.setText("\n".join(predicted.information))
                    source_issues = image_issues(result, image_type.requirements, location)
                    card.status_details.setText(
                        predicted.details
                        + "\nSource recommendations: "
                        + (
                            "; ".join(i.message for i in source_issues)
                            or "No source mismatch detected."
                        )
                    )
                    if result.status == "ready":
                        slot_issues.extend(
                            Issue("predicted_output", "readiness", text, location)
                            for text in predicted.warnings
                        )
                    all_image_issues.extend(slot_issues)
                    messages.extend(i.message for i in slot_issues)
            card.feedback.setText("\n".join(dict.fromkeys(messages)))
        relevant = [
            i
            for i in list(plan.issues) + all_image_issues
            if i.location.set_id in (None, self.selected_set_id)
        ]
        for field_id, label in self.field_feedback.items():
            messages = list(
                dict.fromkeys(
                    i.message
                    for i in relevant
                    if i.location.field_id == field_id and i.location.image_type_id is None
                )
            )
            label.setText("\n".join(messages))
            label.setVisible(bool(messages))
        integrity = [i for i in relevant if i.category == "integrity"]
        readiness = [
            i
            for i in relevant
            if i.category == "readiness"
            and i.code not in {"unassigned_slot", "unresolved_extension"}
        ]
        completion = [
            f"{c.image_type_id}: {c.assigned}/{c.active} assigned (minimum {c.minimum})"
            for c in plan.completion
            if c.set_id == self.selected_set_id
        ]
        self.feedback.setText(
            " · ".join(completion)
            + f"\nIntegrity: {len(integrity)} issue(s) · Readiness: {len(readiness)} issue(s)"
            + "\n"
            + "\n".join(dict.fromkeys(i.message for i in integrity + readiness))
            + (f"\nInspecting {len(self._requests)} source(s)…" if self._requests else "")
        )
