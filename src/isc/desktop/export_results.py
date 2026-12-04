"""Complete copyable image and retention reports; dialog buttons stay visible."""

from collections import Counter

from PySide6.QtWidgets import (
    QDialog,
    QDialogButtonBox,
    QLabel,
    QPlainTextEdit,
    QPushButton,
    QVBoxLayout,
)

from isc.desktop.controls import fit_screen
from isc.desktop.folders import open_existing_folder


def image_summary(review, result):
    primary = [o for o in result.outcomes if not o.key.endswith("/_original")]
    counts = Counter(o.status for o in primary)
    return (
        ("Complete" if result.complete else "Partial / incomplete")
        + ": "
        + str(len(primary))
        + " images — "
        + ", ".join(f"{k} {v}" for k, v in counts.items())
    )


def result_report(review, result):
    by_key = {o.key: o for o in result.outcomes}
    primary = [by_key[item.key] for item in review.items if item.key in by_key]
    counts = Counter(o.status for o in primary)
    lines = [
        image_summary(review, result),
        "Image outcomes: " + ", ".join(f"{k} {v}" for k, v in counts.items()),
    ]
    for index, item in enumerate(review.items, 1):
        outcome = by_key.get(item.key)
        if outcome is None:
            continue
        lines += [
            "",
            f"Image {index}/{len(review.items)} — {item.slot.image_type_id} / "
            f"{item.destination.name if item.destination else item.key}",
            f"Status: {outcome.status}",
            f"Destination: {outcome.destination or 'Unresolved'}",
            f"Processing: {item.output_description}",
            f"Reason: {outcome.message or 'No additional error'}",
        ]
        if item.warnings:
            lines += ["Advisory: " + "\n".join(item.warnings)]
    archives = [o for o in result.outcomes if o.key.endswith("/_original")]
    lines += ["", "Original archives / retention (separate from image outcomes)"]
    lines += [f"{o.key}: {o.status}\nDestination: {o.destination}\n{o.message}" for o in archives]
    lines += result.retention_errors or ["No retention errors"]
    return "\n".join(lines)


class ExportResultsDialog(QDialog):
    def __init__(self, review, result, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Export results")
        fit_screen(self, 1160, 800)
        layout = QVBoxLayout(self)
        summary = QLabel(image_summary(review, result))
        summary.setWordWrap(True)
        layout.addWidget(summary)
        self.report = QPlainTextEdit()
        self.report.setReadOnly(True)
        self.report.setAccessibleName("Complete export report")
        self.report.setPlainText(result_report(review, result))
        layout.addWidget(self.report, 1)
        folder = QPushButton("Open target folder")
        folder.clicked.connect(lambda: open_existing_folder(review.root))
        layout.addWidget(folder)
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Close)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)
