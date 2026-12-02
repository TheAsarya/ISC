"""Qt Widgets startup. The core and image services never import this module."""

import argparse
import sys
from pathlib import Path

from PySide6.QtWidgets import QApplication

from isc.desktop.window import MainWindow


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Image Set Creator desktop")
    parser.add_argument("project", nargs="?", type=Path, help="Optional saved project to open")
    args = parser.parse_args(argv)
    application = QApplication.instance() or QApplication([sys.argv[0]])
    application.setApplicationName("Image Set Creator")
    application.setOrganizationName("ISC")
    application.setStyle("Fusion")
    window = MainWindow()
    window.show()
    if args.project is not None:
        window.open_path(args.project)
    return application.exec()
