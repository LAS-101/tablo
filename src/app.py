"""Application entry point: builds the QApplication and shows the window."""
from __future__ import annotations

import sys
from pathlib import Path

from PySide6.QtGui import QIcon
from PySide6.QtWidgets import QApplication

from .constants import APP_NAME, SUPPORTED
from .mainwindow import MainWindow


def _icon_path() -> Path | None:
    repo_root = Path(__file__).resolve().parent.parent
    candidates = (
        repo_root / "assets" / "tablo.svg",
        Path.home() / ".local/share/icons/hicolor/scalable/apps/tablo.svg",
    )
    for cand in candidates:
        if cand.exists():
            return cand
    return None


def main():
    app = QApplication(sys.argv)
    app.setApplicationName(APP_NAME)
    app.setApplicationDisplayName(APP_NAME)
    app.setDesktopFileName("tablo")
    icon = _icon_path()
    if icon:
        app.setWindowIcon(QIcon(str(icon)))

    win = MainWindow()
    if icon:
        win.setWindowIcon(QIcon(str(icon)))
    win.show()

    # open a file passed on the command line ("Open with" / file manager)
    for arg in sys.argv[1:]:
        p = Path(arg)
        if p.exists() and p.suffix.lower() in SUPPORTED:
            win.load_file(p)
            break

    sys.exit(app.exec())
