"""Compact scope review with complete copyable paths and explicit conflict choices."""

from PySide6.QtCore import Qt
from PySide6.QtGui import QTextOption
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QFormLayout,
    QGroupBox,
    QHeaderView,
    QLabel,
    QPlainTextEdit,
    QPushButton,
    QSizePolicy,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
)


class ExportReviewDialog(QDialog):
    def __init__(self, review, collision_policy="review", parent=None):
        super().__init__(parent)
        self.setWindowTitle("Review named export — outputs and originals")
        self.resize(1120, 780)
        self.review = review
        layout = QVBoxLayout(self)
        layout.addWidget(
            QLabel(
                "Review output encoding/processing, destinations, originals and omissions. "
                "Select one writer for duplicate claims."
            )
        )
        self.policy = QComboBox()
        for value in ("review", "skip", "replace"):
            self.policy.addItem("Application collision preference: " + value, value)
        self.policy.setCurrentIndex(self.policy.findData(collision_policy))
        layout.addWidget(self.policy)
        self.table = table = QTableWidget(len(review.items), 6)
        table.setHorizontalHeaderLabels(
            [
                "Slot",
                "Source",
                "Destination / original archive",
                "Warnings",
                "Planned status / existing",
                "Action",
            ]
        )
        table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        table.setSelectionMode(QTableWidget.SelectionMode.SingleSelection)
        table.setWordWrap(False)
        table.setTextElideMode(Qt.TextElideMode.ElideMiddle)
        table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Interactive)
        self.actions = {}
        for row, item in enumerate(review.items):
            texts = [
                item.key,
                str(item.source or "Unassigned"),
                str(item.destination or "Unresolved")
                + ("\nOriginal archive: " + str(item.archive) if item.archive else "")
                + "\nRetention: "
                + item.retention,
                item.output_description + "\n" + "\n".join(item.warnings),
                "\n".join(item.blockers) or item.existing,
            ]
            for column, text in enumerate(texts):
                table.setItem(row, column, QTableWidgetItem(text))
            action = QComboBox()
            if item.blockers:
                action.addItem("Omit (unavailable)", "omit")
                action.setEnabled(False)
            else:
                for label, value in [
                    ("Resolve / review", "review"),
                    ("Copy / claim destination", "copy"),
                    ("Replace differing file explicitly", "replace"),
                    ("Skip this entry", "skip"),
                ]:
                    action.addItem(label, value)
                chosen = (
                    "review"
                    if item.duplicate_claim
                    else ("copy" if item.existing != "different" else collision_policy)
                )
                action.setCurrentIndex(action.findData(chosen))
            table.setCellWidget(row, 5, action)
            self.actions[item.key] = action
        for column, width in enumerate((155, 180, 260, 240, 200, 220)):
            table.setColumnWidth(column, width)
        layout.addWidget(table, 1)
        details = QGroupBox("Selected entry — complete paths (select text and copy)")
        details.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Maximum)
        self.details_form = QFormLayout(details)
        self.source_path = self._path_control("Complete source path")
        self.destination_path = self._path_control("Complete destination path")
        self.archive_path = self._path_control("Complete original archive path")
        self.details_form.addRow("Source", self.source_path)
        self.details_form.addRow("Destination", self.destination_path)
        self.details_form.addRow("Original archive", self.archive_path)
        self.entry_status = QLabel()
        self.entry_status.setWordWrap(True)
        self.entry_status.setTextFormat(Qt.TextFormat.PlainText)
        self.details_form.addRow("Status", self.entry_status)
        layout.addWidget(details)
        self.partial = QCheckBox(
            "Export available entries and report every omission/skip (partial export)"
        )
        self.partial.setChecked(True)
        layout.addWidget(self.partial)
        open_folder = QPushButton("Open target folder")
        open_folder.clicked.connect(self._open_target)
        layout.addWidget(open_folder)
        self.feedback = QLabel("")
        self.feedback.setWordWrap(True)
        layout.addWidget(self.feedback)
        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel
        )
        buttons.button(QDialogButtonBox.StandardButton.Ok).setText("Export reviewed scope")
        buttons.accepted.connect(self._accept_review)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)
        table.currentCellChanged.connect(lambda *_: self._update_details())
        for row, item in enumerate(review.items):
            self.actions[item.key].currentIndexChanged.connect(
                lambda _, row=row: self._action_changed(row)
            )
            self._update_status(row)
        if review.items:
            table.setCurrentCell(0, 0)
        else:
            self._update_details()

    @staticmethod
    def _path_control(label):
        control = QPlainTextEdit()
        control.setReadOnly(True)
        control.setAccessibleName(label)
        control.setWordWrapMode(QTextOption.WrapMode.WrapAnywhere)
        control.setFixedHeight(64)
        return control

    def _status(self, row):
        item = self.review.items[row]
        action = self.actions[item.key].currentData()
        if item.blockers:
            return "Blocked / omitted: " + "; ".join(item.blockers)
        if action in {"skip", "omit"}:
            return "Skipped by choice"
        if action == "review":
            return "Needs conflict resolution — choose one writer, replace or skip"
        if item.existing == "identical":
            return "Identical — verified and skipped without rewriting"
        if item.existing == "different" and action != "replace":
            return "Blocked — differing file requires explicit replacement or skip"
        return "Will export — " + (
            "replace differing file explicitly"
            if item.existing == "different"
            else "generate processed output"
            if item.processed
            else "copy original bytes"
        )

    def _update_status(self, row):
        item = self.review.items[row]
        self.table.item(row, 4).setText(self._status(row) + "\nExisting: " + item.existing)

    def _action_changed(self, row):
        self._update_status(row)
        self.table.setCurrentCell(row, 0)
        self._update_details()

    def _update_details(self):
        row = self.table.currentRow()
        if row < 0:
            self.source_path.setPlainText("No entry selected")
            self.destination_path.setPlainText("No entry selected")
            self.details_form.setRowVisible(self.archive_path, False)
            self.entry_status.clear()
            return
        item = self.review.items[row]
        self.source_path.setPlainText(str(item.source) if item.source else "No source assigned")
        self.destination_path.setPlainText(
            str(item.destination)
            if item.destination
            else "Destination unresolved in the reviewed plan: "
            + ("; ".join(item.blockers) or "Required filename or folder information is missing")
        )
        self.archive_path.setPlainText(str(item.archive) if item.archive else "")
        self.details_form.setRowVisible(self.archive_path, item.archive is not None)
        self.entry_status.setText(self._status(row))

    def decisions(self):
        return {key: control.currentData() for key, control in self.actions.items()}

    def _open_target(self):
        from isc.desktop.folders import open_existing_folder

        row = self.table.currentRow()
        path = self.review.items[row].destination if row >= 0 else self.review.root
        open_existing_folder(path or self.review.root)

    def _accept_review(self):
        decisions = self.decisions()
        unresolved = [
            item
            for item in self.review.items
            if decisions[item.key] == "review"
            or (item.existing == "different" and decisions[item.key] == "copy")
        ]
        if unresolved:
            self.feedback.setText(
                "Choose copy/replace/skip for every review conflict before continuing."
            )
            return
        if not self.partial.isChecked() and any(
            item.blockers or decisions[item.key] == "skip" for item in self.review.items
        ):
            self.feedback.setText("Resolve omissions/skips or explicitly enable partial export.")
            return
        from collections import Counter

        claims = Counter(
            str(item.destination).casefold()
            for item in self.review.items
            if decisions[item.key] in {"copy", "replace"}
        )
        if any(value > 1 for value in claims.values()):
            self.feedback.setText(
                "Multiple slots still claim a destination. Choose one writer and skip other claims."
            )
            return
        self.accept()
