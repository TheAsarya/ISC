"""Review complete scope and explicitly choose partial/conflict actions before writes."""

from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QHeaderView,
    QLabel,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
)


class ExportReviewDialog(QDialog):
    def __init__(self, review, collision_policy="review", parent=None):
        super().__init__(parent)
        self.setWindowTitle("Review named export — original bytes")
        self.resize(1120, 620)
        self.review = review
        layout = QVBoxLayout(self)
        layout.addWidget(
            QLabel(
                "Review all destinations, warnings and omissions. No conversion. "
                "Select one writer for duplicate claims."
            )
        )
        self.policy = QComboBox()
        for value in ("review", "skip", "replace"):
            self.policy.addItem("Application collision preference: " + value, value)
        self.policy.setCurrentIndex(self.policy.findData(collision_policy))
        layout.addWidget(self.policy)
        table = QTableWidget(len(review.items), 6)
        table.setHorizontalHeaderLabels(
            [
                "Slot",
                "Source",
                "Destination / original archive",
                "Warnings",
                "Blocking / existing",
                "Action",
            ]
        )
        table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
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
                "\n".join(item.warnings),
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
        table.resizeColumnsToContents()
        table.setColumnWidth(1, 180)
        table.setColumnWidth(2, 260)
        table.setColumnWidth(3, 240)
        layout.addWidget(table)
        self.partial = QCheckBox(
            "Explicitly export available entries and report every omission/skip (partial export)"
        )
        layout.addWidget(self.partial)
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

    def decisions(self):
        return {key: control.currentData() for key, control in self.actions.items()}

    def _accept_review(self):
        decisions = self.decisions()
        unresolved = [item for item in self.review.items if decisions[item.key] == "review"]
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
