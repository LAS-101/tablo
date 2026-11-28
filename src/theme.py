"""Dark theme stylesheet."""

DARK_QSS = """
* { font-family: "Inter", "Segoe UI", "Cantarell", sans-serif; }
QMainWindow, QWidget { background: #191919; color: #e6e6e6; }
QToolBar {
    background: #1f1f1f; border: none; padding: 6px 8px; spacing: 6px;
    border-bottom: 1px solid #2c2c2c;
}
QToolBar QToolButton {
    background: #2a2a2a; color: #e6e6e6; border: 1px solid #353535;
    border-radius: 6px; padding: 5px 12px;
}
QToolBar QToolButton:hover { background: #333; border-color: #454545; }
QToolBar QToolButton:pressed { background: #3a3a3a; }
QLineEdit {
    background: #262626; color: #e6e6e6; border: 1px solid #353535;
    border-radius: 6px; padding: 5px 9px; selection-background-color: #3b5b8a;
}
QLineEdit:focus { border-color: #4a6fa5; }
QComboBox {
    background: #262626; color: #e6e6e6; border: 1px solid #353535;
    border-radius: 6px; padding: 4px 9px;
}
QComboBox QAbstractItemView {
    background: #262626; color: #e6e6e6; selection-background-color: #34506f;
    border: 1px solid #353535;
}
QTableView {
    background: #191919; alternate-background-color: #1e1e1e;
    gridline-color: #2a2a2a; border: none;
    selection-background-color: #2f4660; selection-color: #ffffff;
    outline: none;
}
QTableView::item { padding: 4px 8px; }
QTableView::item:selected { background: #2f4660; }
QHeaderView::section {
    background: #212121; color: #9aa0a6; padding: 7px 8px;
    border: none; border-right: 1px solid #2a2a2a; border-bottom: 1px solid #2f2f2f;
    font-weight: 600;
}
QHeaderView::section:hover { color: #d0d0d0; }
#statuswrap { background: #1b1b1b; border-top: 1px solid #2a2a2a; }
#statusbar { color: #8a8a8a; padding: 5px 4px; }
QScrollBar:vertical { background: #191919; width: 12px; margin: 0; }
QScrollBar::handle:vertical { background: #3a3a3a; border-radius: 6px; min-height: 30px; }
QScrollBar::handle:vertical:hover { background: #4a4a4a; }
QScrollBar:horizontal { background: #191919; height: 12px; margin: 0; }
QScrollBar::handle:horizontal { background: #3a3a3a; border-radius: 6px; min-width: 30px; }
QScrollBar::handle:horizontal:hover { background: #4a4a4a; }
QScrollBar::add-line, QScrollBar::sub-line { height: 0; width: 0; }
QMessageBox { background: #1f1f1f; }
"""
