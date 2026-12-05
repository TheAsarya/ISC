"""Structured image totals and restrained, literal-text outcome styling."""

from collections import Counter
from dataclasses import dataclass

from PySide6.QtGui import QColor, QFont, QTextCharFormat, QTextCursor
from PySide6.QtWidgets import QDialog, QDialogButtonBox, QLabel, QPushButton, QTextEdit, QVBoxLayout

from isc.desktop.controls import fit_screen
from isc.desktop.folders import open_existing_folder

COLORS = {"success": "#24703b", "warning": "#915c00", "error": "#b42318", "neutral": "#334155"}
SUCCESS = {"written", "identical"}


@dataclass(frozen=True)
class ImageTotals:
    reviewed: int
    without_errors: int
    clean: int
    warning_images: int
    warning_count: int
    counts: Counter
    auxiliary_errors: int


def _image_outcomes(review, result):
    by_key = {o.key: o for o in result.outcomes}
    return [(item, by_key.get(item.key)) for item in review.items]


def image_totals(review, result):
    entries = _image_outcomes(review, result)
    counts = Counter(outcome.status if outcome else "not reported" for _, outcome in entries)
    warnings = [
        item.all_warnings for item, outcome in entries if outcome and outcome.status in SUCCESS
    ]
    image_keys = {item.key for item in review.items}
    aux_errors = sum(o.status == "failed" for o in result.outcomes if o.key not in image_keys)
    return ImageTotals(
        len(review.items),
        len(warnings),
        sum(not w for w in warnings),
        sum(bool(w) for w in warnings),
        sum(len(w) for w in warnings),
        counts,
        aux_errors + len(result.retention_errors),
    )


def image_summary(review, result):
    totals = image_totals(review, result)
    complete = result.complete and totals.without_errors == totals.reviewed and totals.reviewed > 0
    return (
        f"{totals.without_errors} of {totals.reviewed} images processed without errors.\n"
        f"Newly exported: {totals.counts['written']}; "
        f"verified identical: {totals.counts['identical']}; "
        f"clean successes: {totals.clean}; successes with warnings: {totals.warning_images} "
        f"({totals.warning_count} {'warning' if totals.warning_count == 1 else 'warnings'}).\n"
        + "; ".join(
            f"{name}: {totals.counts[name]}"
            for name in ("skipped", "omitted", "failed", "cancelled", "not reported")
            if totals.counts[name]
        )
        + (
            ".\n"
            if any(
                totals.counts[n]
                for n in ("skipped", "omitted", "failed", "cancelled", "not reported")
            )
            else ""
        )
        + ("Complete." if complete else "Partial / incomplete.")
        + (
            " Archive/retention errors are reported separately below."
            if totals.auxiliary_errors
            else ""
        )
    )


def _status(status, warnings=()):
    if status in SUCCESS:
        return (
            (f"{status} — success with warnings", "warning")
            if warnings
            else (f"{status} — clean success", "success")
        )
    return status, "error" if status == "failed" else "neutral"


def report_rows(review, result):
    rows = [(image_summary(review, result), "neutral")]
    image_keys = {item.key for item in review.items}
    for index, (item, outcome) in enumerate(_image_outcomes(review, result), 1):
        warnings = item.all_warnings
        status, tone = _status(outcome.status if outcome else "not reported", warnings)
        destination = (outcome.destination if outcome else item.destination) or "Unresolved"
        reason = (outcome.message or "No additional error") if outcome else "No outcome reported"
        rows += [
            ("", "neutral"),
            (
                f"Image {index}/{len(review.items)} — {item.slot.image_type_id} / "
                f"{item.destination.name if item.destination else item.key}",
                "heading",
            ),
            (f"Status: {status}", tone),
            (f"Source: {item.source or 'Unassigned'}", "neutral"),
            (
                f"Destination: {destination}",
                "neutral",
            ),
            (f"Processing: {item.output_description}", "neutral"),
            (
                f"Reason: {reason}",
                "error" if outcome and outcome.status == "failed" else "neutral",
            ),
        ]
        rows += [("Information: " + text, "neutral") for text in item.information]
        rows += [("Output: " + text, "neutral") for text in item.output_information]
        rows += [("Advisory: " + text, "warning") for text in warnings]
    rows += [
        ("", "neutral"),
        ("Original archives / retention (separate from image outcomes)", "heading"),
    ]
    for outcome in result.outcomes:
        if outcome.key in image_keys:
            continue
        status, tone = _status(outcome.status)
        rows += [
            (f"{outcome.key}: {status}", tone),
            (f"Destination: {outcome.destination}", "neutral"),
            (outcome.message, "error" if outcome.status == "failed" else "neutral"),
        ]
    rows += [(text, "error") for text in result.retention_errors] or [
        ("No retention errors", "neutral")
    ]
    # One row per Qt text block keeps plain copying and formatting positions exact.
    return [(line, tone) for text, tone in rows for line in text.split("\n")]


def result_report(review, result):
    return "\n".join(text for text, _ in report_rows(review, result))


class ExportResultsDialog(QDialog):
    def __init__(self, review, result, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Export results")
        fit_screen(self, 1160, 800)
        layout = QVBoxLayout(self)
        self.summary = QLabel(image_summary(review, result))
        self.summary.setWordWrap(True)
        layout.addWidget(self.summary)
        self.report = QTextEdit()
        self.report.setReadOnly(True)
        self.report.setAccessibleName("Complete export report")
        self.report.setPlainText(result_report(review, result))
        cursor = self.report.textCursor()
        cursor.movePosition(QTextCursor.MoveOperation.Start)
        for _, tone in report_rows(review, result):
            cursor.movePosition(
                QTextCursor.MoveOperation.EndOfBlock, QTextCursor.MoveMode.KeepAnchor
            )
            style = QTextCharFormat()
            style.setForeground(QColor(COLORS.get(tone, COLORS["neutral"])))
            if tone == "heading":
                style.setFontWeight(QFont.Weight.DemiBold)
            cursor.setCharFormat(style)
            cursor.movePosition(QTextCursor.MoveOperation.NextBlock)
        cursor.movePosition(QTextCursor.MoveOperation.Start)
        self.report.setTextCursor(cursor)
        layout.addWidget(self.report, 1)
        folder = QPushButton("Open target folder")
        folder.clicked.connect(lambda: open_existing_folder(review.root))
        layout.addWidget(folder)
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Close)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)
