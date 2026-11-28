#!/usr/bin/env python3
"""Tablo — a minimal, dark-themed table viewer/editor with Notion-style tag pills.

Supports: .csv .tsv .xlsx .xlsm .xls .ods
"""
from __future__ import annotations

import hashlib
import os
import sys
from pathlib import Path

import pandas as pd
from PySide6.QtCore import (
    QAbstractTableModel,
    QModelIndex,
    QRect,
    QSize,
    QSortFilterProxyModel,
    Qt,
)
from PySide6.QtGui import (
    QAction,
    QColor,
    QFont,
    QIcon,
    QKeySequence,
    QPainter,
    QPen,
)
from PySide6.QtWidgets import (
    QAbstractItemView,
    QApplication,
    QComboBox,
    QFileDialog,
    QHeaderView,
    QInputDialog,
    QLabel,
    QLineEdit,
    QMainWindow,
    QMessageBox,
    QStyledItemDelegate,
    QTableView,
    QToolBar,
    QWidget,
    QHBoxLayout,
    QVBoxLayout,
)

APP_NAME = "Tablo"
SUPPORTED = (".csv", ".tsv", ".xlsx", ".xlsm", ".xls", ".ods")

# ---------------------------------------------------------------------------
# Notion-inspired tag palette (tuned for a dark background)
# Each entry: (background, text)
# ---------------------------------------------------------------------------
TAG_PALETTE = [
    ("#4a5568", "#e2e8f0"),  # slate
    ("#6b4f3a", "#f0d9c0"),  # brown
    ("#9a5b2d", "#ffe0c2"),  # orange
    ("#8a7320", "#fdf0c2"),  # yellow
    ("#3f6f52", "#d4f0de"),  # green
    ("#345e8a", "#cfe4ff"),  # blue
    ("#5a4a8a", "#e0d6ff"),  # purple
    ("#8a4a6b", "#ffd6e8"),  # pink
    ("#8a3f3f", "#ffd4d4"),  # red
    ("#2f7d6e", "#c8f3ea"),  # teal
]


# Difficulty tags get a fixed traffic-light color instead of a hashed one.
SEMANTIC_TAGS = {
    "easy": ("#3f6f52", "#d4f0de"),    # green
    "medium": ("#8a7320", "#fdf0c2"),  # amber
    "hard": ("#8a3f3f", "#ffd4d4"),    # red
}


def color_for_tag(tag: str) -> tuple[str, str]:
    """Deterministic, stable color for a tag string (same text -> same color)."""
    key = tag.strip().lstrip("#").lower()
    if key in SEMANTIC_TAGS:
        return SEMANTIC_TAGS[key]
    h = hashlib.md5(key.encode("utf-8")).hexdigest()
    idx = int(h[:8], 16) % len(TAG_PALETTE)
    return TAG_PALETTE[idx]


def looks_like_tag_column(header: str) -> bool:
    h = str(header).strip().lower()
    return h in ("tag", "tags", "label", "labels")


# ---------------------------------------------------------------------------
# Table model backed by a pandas DataFrame
# ---------------------------------------------------------------------------
class NumericSortProxy(QSortFilterProxyModel):
    """Sort numerically when both cells look like numbers, else case-insensitive text."""

    @staticmethod
    def _as_number(text):
        try:
            return float(str(text).replace(",", "").strip())
        except (ValueError, AttributeError):
            return None

    def lessThan(self, left, right):
        l = left.data(Qt.DisplayRole)
        r = right.data(Qt.DisplayRole)
        ln, rn = self._as_number(l), self._as_number(r)
        if ln is not None and rn is not None:
            return ln < rn
        # blanks sort last
        if (l or "") == "" and (r or "") != "":
            return False
        if (r or "") == "" and (l or "") != "":
            return True
        return str(l).lower() < str(r).lower()


class DataFrameModel(QAbstractTableModel):
    def __init__(self, df: pd.DataFrame | None = None):
        super().__init__()
        self._df = df if df is not None else pd.DataFrame()

    def set_dataframe(self, df: pd.DataFrame):
        self.beginResetModel()
        self._df = df
        self.endResetModel()

    def dataframe(self) -> pd.DataFrame:
        return self._df

    def rowCount(self, parent=QModelIndex()):
        return 0 if parent.isValid() else len(self._df)

    def columnCount(self, parent=QModelIndex()):
        return 0 if parent.isValid() else self._df.shape[1]

    def data(self, index, role=Qt.DisplayRole):
        if not index.isValid():
            return None
        if role in (Qt.DisplayRole, Qt.EditRole):
            val = self._df.iat[index.row(), index.column()]
            return "" if val is None else str(val)
        return None

    def setData(self, index, value, role=Qt.EditRole):
        if role != Qt.EditRole or not index.isValid():
            return False
        self._df.iat[index.row(), index.column()] = value
        self.dataChanged.emit(index, index, [Qt.DisplayRole, Qt.EditRole])
        return True

    def headerData(self, section, orientation, role=Qt.DisplayRole):
        if role != Qt.DisplayRole:
            return None
        if orientation == Qt.Horizontal:
            return str(self._df.columns[section])
        return str(section + 1)

    def flags(self, index):
        if not index.isValid():
            return Qt.NoItemFlags
        return Qt.ItemIsSelectable | Qt.ItemIsEnabled | Qt.ItemIsEditable

    # ---- structural editing ----------------------------------------------
    def add_row(self, at: int | None = None):
        pos = self.rowCount() if at is None else max(0, min(at, self.rowCount()))
        self.beginInsertRows(QModelIndex(), pos, pos)
        empty = pd.DataFrame([{c: "" for c in self._df.columns}])
        self._df = pd.concat(
            [self._df.iloc[:pos], empty, self._df.iloc[pos:]], ignore_index=True
        )
        self.endInsertRows()
        return pos

    def remove_rows(self, rows: list[int]):
        for r in sorted(set(rows), reverse=True):
            if 0 <= r < self.rowCount():
                self.beginRemoveRows(QModelIndex(), r, r)
                self._df = self._df.drop(self._df.index[r]).reset_index(drop=True)
                self.endRemoveRows()

    def add_column(self, name: str):
        base = name.strip() or "Column"
        name = base
        i = 1
        while name in self._df.columns:
            i += 1
            name = f"{base} {i}"
        col = self.columnCount()
        self.beginInsertColumns(QModelIndex(), col, col)
        self._df[name] = ""
        self.endInsertColumns()
        return name

    def remove_columns(self, cols: list[int]):
        for c in sorted(set(cols), reverse=True):
            if 0 <= c < self.columnCount():
                self.beginRemoveColumns(QModelIndex(), c, c)
                self._df = self._df.drop(columns=[self._df.columns[c]])
                self.endRemoveColumns()


# ---------------------------------------------------------------------------
# Delegate that paints each token in a "Tag" column as a colored pill
# ---------------------------------------------------------------------------
class TagPillDelegate(QStyledItemDelegate):
    H_PAD = 8      # horizontal padding inside a pill
    GAP = 6        # gap between pills
    V_MARGIN = 5   # vertical margin top/bottom
    RADIUS = 7

    def paint(self, painter: QPainter, option, index):
        text = index.data(Qt.DisplayRole) or ""
        tokens = [t for t in str(text).split() if t]
        if not tokens:
            super().paint(painter, option, index)
            return

        painter.save()
        # selection background
        if option.state & self._selected_state():
            painter.fillRect(option.rect, QColor("#2f3b4c"))

        painter.setRenderHint(QPainter.Antialiasing, True)
        font = QFont(option.font)
        font.setPointSizeF(max(8.0, option.font.pointSizeF() - 0.5))
        painter.setFont(font)
        fm = painter.fontMetrics()

        x = option.rect.left() + self.GAP
        y = option.rect.top() + self.V_MARGIN
        h = option.rect.height() - 2 * self.V_MARGIN
        right = option.rect.right() - self.GAP

        for tok in tokens:
            bg, fg = color_for_tag(tok)
            label = tok.lstrip("#") or tok  # drop a leading '#' for display
            tw = fm.horizontalAdvance(label)
            pill_w = tw + 2 * self.H_PAD
            if x + pill_w > right and x > option.rect.left() + self.GAP:
                # no more horizontal room; stop (single-line, clipped)
                break
            rect = QRect(x, y, pill_w, h)
            painter.setPen(Qt.NoPen)
            painter.setBrush(QColor(bg))
            painter.drawRoundedRect(rect, self.RADIUS, self.RADIUS)
            painter.setPen(QPen(QColor(fg)))
            painter.drawText(rect, Qt.AlignCenter, label)
            x += pill_w + self.GAP

        painter.restore()

    def sizeHint(self, option, index):
        return QSize(120, 34)

    @staticmethod
    def _selected_state():
        from PySide6.QtWidgets import QStyle
        return QStyle.State_Selected


# ---------------------------------------------------------------------------
# Main window
# ---------------------------------------------------------------------------
class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle(APP_NAME)
        self.resize(1200, 720)

        self.current_path: Path | None = None
        self.sheets: dict[str, pd.DataFrame] = {}
        self.current_sheet: str | None = None
        self.dirty = False

        self.model = DataFrameModel()
        self.model.dataChanged.connect(self._mark_dirty)
        self.proxy = NumericSortProxy(self)
        self.proxy.setSourceModel(self.model)
        self.proxy.setFilterCaseSensitivity(Qt.CaseInsensitive)
        self.proxy.setFilterKeyColumn(-1)  # all columns

        self.table = QTableView()
        self.table.setModel(self.proxy)
        self.table.setSortingEnabled(True)
        self.table.setAlternatingRowColors(True)
        self.table.setSelectionBehavior(QTableView.SelectItems)
        # smooth pixel scrolling (default per-column/row steps feel jumpy)
        self.table.setVerticalScrollMode(QAbstractItemView.ScrollPerPixel)
        self.table.setHorizontalScrollMode(QAbstractItemView.ScrollPerPixel)
        self.table.horizontalScrollBar().setSingleStep(24)
        self.table.verticalScrollBar().setSingleStep(24)
        # a single click only selects (shows pills); double-click edits
        self.table.setEditTriggers(
            QAbstractItemView.DoubleClicked | QAbstractItemView.EditKeyPressed
        )
        self.table.verticalHeader().setDefaultSectionSize(34)
        self.table.verticalHeader().setVisible(False)
        self.table.horizontalHeader().setHighlightSections(False)
        self.table.horizontalHeader().setStretchLastSection(True)
        self.table.setWordWrap(False)
        self.tag_delegate = TagPillDelegate(self.table)

        self._build_toolbar()
        self._build_central()
        self._apply_theme()
        self._update_title()

    # ---- UI construction --------------------------------------------------
    def _build_toolbar(self):
        tb = QToolBar("Main")
        tb.setMovable(False)
        self.addToolBar(tb)

        act_open = QAction("Open", self)
        act_open.setShortcut(QKeySequence.Open)
        act_open.triggered.connect(self.open_dialog)
        tb.addAction(act_open)

        act_save = QAction("Save", self)
        act_save.setShortcut(QKeySequence.Save)
        act_save.triggered.connect(self.save)
        tb.addAction(act_save)

        act_save_as = QAction("Save As", self)
        act_save_as.setShortcut(QKeySequence.SaveAs)
        act_save_as.triggered.connect(self.save_as)
        tb.addAction(act_save_as)

        tb.addSeparator()

        act_add_row = QAction("+ Row", self)
        act_add_row.setToolTip("Add a row below the selection (Ctrl++)")
        act_add_row.setShortcut("Ctrl++")
        act_add_row.triggered.connect(self.add_row)
        tb.addAction(act_add_row)

        act_del_row = QAction("− Row", self)
        act_del_row.setToolTip("Delete the selected row(s)")
        act_del_row.triggered.connect(self.delete_rows)
        tb.addAction(act_del_row)

        act_add_col = QAction("+ Col", self)
        act_add_col.setToolTip("Add a new column")
        act_add_col.triggered.connect(self.add_column)
        tb.addAction(act_add_col)

        act_del_col = QAction("− Col", self)
        act_del_col.setToolTip("Delete the selected column(s)")
        act_del_col.triggered.connect(self.delete_columns)
        tb.addAction(act_del_col)

        tb.addSeparator()

        self.sheet_combo = QComboBox()
        self.sheet_combo.setMinimumWidth(140)
        self.sheet_combo.currentTextChanged.connect(self._on_sheet_changed)
        self.sheet_combo.hide()
        tb.addWidget(self.sheet_combo)

        spacer = QWidget()
        spacer.setSizePolicy(spacer.sizePolicy().horizontalPolicy().Expanding,
                             spacer.sizePolicy().verticalPolicy().Preferred)
        tb.addWidget(spacer)

        self.search = QLineEdit()
        self.search.setPlaceholderText("Search…")
        self.search.setClearButtonEnabled(True)
        self.search.setFixedWidth(260)
        self.search.textChanged.connect(self.proxy.setFilterFixedString)
        tb.addWidget(self.search)

    def _build_central(self):
        central = QWidget()
        lay = QVBoxLayout(central)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(0)
        lay.addWidget(self.table)

        self.status = QLabel("  Open a file to begin  (Ctrl+O)")
        self.status.setObjectName("statusbar")
        bar = QHBoxLayout()
        bar.setContentsMargins(0, 0, 0, 0)
        bar.addWidget(self.status)
        barw = QWidget()
        barw.setLayout(bar)
        barw.setObjectName("statuswrap")
        lay.addWidget(barw)

        self.setCentralWidget(central)

    def _apply_theme(self):
        self.setStyleSheet(DARK_QSS)

    # ---- file loading -----------------------------------------------------
    def open_dialog(self):
        path, _ = QFileDialog.getOpenFileName(
            self, "Open table",
            str(self.current_path.parent) if self.current_path else os.path.expanduser("~"),
            "Tables (*.csv *.tsv *.xlsx *.xlsm *.xls *.ods);;All files (*)",
        )
        if path:
            self.load_file(Path(path))

    def load_file(self, path: Path):
        try:
            ext = path.suffix.lower()
            if ext in (".csv", ".tsv"):
                sep = "\t" if ext == ".tsv" else ","
                df = pd.read_csv(path, dtype=str, keep_default_na=False, sep=sep)
                self.sheets = {"Sheet1": df}
            else:
                engine = "odf" if ext == ".ods" else None
                self.sheets = pd.read_excel(
                    path, sheet_name=None, dtype=str,
                    keep_default_na=False, engine=engine,
                )
                if not self.sheets:
                    self.sheets = {"Sheet1": pd.DataFrame()}
        except Exception as e:  # noqa: BLE001
            QMessageBox.critical(self, "Could not open file", f"{path.name}\n\n{e}")
            return

        self.current_path = path
        self.dirty = False

        # sheet selector
        names = list(self.sheets.keys())
        self.sheet_combo.blockSignals(True)
        self.sheet_combo.clear()
        self.sheet_combo.addItems(names)
        self.sheet_combo.blockSignals(False)
        self.sheet_combo.setVisible(len(names) > 1)

        self._show_sheet(names[0])
        if self.model.columnCount() > 0:
            self.table.sortByColumn(0, Qt.AscendingOrder)
        self._update_title()

    def _on_sheet_changed(self, name: str):
        if name and name in self.sheets:
            self._show_sheet(name)

    def _assign_delegates(self):
        """Give any tag-like column the pill delegate, plain otherwise."""
        for col in range(self.model.columnCount()):
            header = self.model.headerData(col, Qt.Horizontal)
            if looks_like_tag_column(header):
                self.table.setItemDelegateForColumn(col, self.tag_delegate)
            else:
                self.table.setItemDelegateForColumn(col, None)

    # ---- structural editing (rows / columns) ------------------------------
    def _selected_source_rows(self) -> list[int]:
        rows = {
            self.proxy.mapToSource(i).row()
            for i in self.table.selectionModel().selectedIndexes()
        }
        return sorted(rows)

    def _selected_source_cols(self) -> list[int]:
        cols = {
            self.proxy.mapToSource(i).column()
            for i in self.table.selectionModel().selectedIndexes()
        }
        return sorted(cols)

    def add_row(self):
        if self.model.columnCount() == 0:
            return
        sel = self._selected_source_rows()
        at = (max(sel) + 1) if sel else self.model.rowCount()
        pos = self.model.add_row(at)
        self._mark_dirty()
        self._update_status()
        new_idx = self.proxy.mapFromSource(self.model.index(pos, 0))
        self.table.scrollTo(new_idx)
        self.table.selectRow(new_idx.row())

    def delete_rows(self):
        rows = self._selected_source_rows()
        if not rows:
            self._flash("Select a row first")
            return
        self.model.remove_rows(rows)
        self._mark_dirty()
        self._update_status()

    def add_column(self):
        name, ok = QInputDialog.getText(self, "Add column", "Column name:")
        if not ok:
            return
        actual = self.model.add_column(name or "Column")
        self._assign_delegates()
        self.table.resizeColumnToContents(self.model.columnCount() - 1)
        self._mark_dirty()
        self._flash(f'Added column "{actual}"')

    def delete_columns(self):
        cols = self._selected_source_cols()
        if not cols:
            self._flash("Select a column first")
            return
        names = [str(self.model.dataframe().columns[c]) for c in cols]
        res = QMessageBox.question(
            self, "Delete column(s)",
            "Delete these columns?\n\n" + ", ".join(names),
            QMessageBox.Yes | QMessageBox.No,
        )
        if res != QMessageBox.Yes:
            return
        self.model.remove_columns(cols)
        self._assign_delegates()
        self._mark_dirty()
        self._update_status()

    def _show_sheet(self, name: str):
        self.current_sheet = name
        df = self.sheets[name]
        self.model.set_dataframe(df)
        self._assign_delegates()

        self.table.resizeColumnsToContents()
        hdr = self.table.horizontalHeader()
        for col in range(self.model.columnCount()):
            if self.table.columnWidth(col) > 420:
                self.table.setColumnWidth(col, 420)
        hdr.setSectionResizeMode(QHeaderView.Interactive)
        self._update_status()

    # ---- saving -----------------------------------------------------------
    def _mark_dirty(self, *args):
        self.dirty = True
        self._update_title()

    def save(self):
        if not self.current_path:
            return self.save_as()
        self._write_to(self.current_path)

    def save_as(self):
        start = str(self.current_path) if self.current_path else os.path.expanduser("~/untitled.csv")
        path, _ = QFileDialog.getSaveFileName(
            self, "Save as", start,
            "CSV (*.csv);;Excel (*.xlsx);;OpenDocument (*.ods);;TSV (*.tsv)",
        )
        if path:
            self._write_to(Path(path))

    def _write_to(self, path: Path):
        try:
            # push the currently edited frame back into the sheet dict
            if self.current_sheet is not None:
                self.sheets[self.current_sheet] = self.model.dataframe()
            ext = path.suffix.lower()
            if ext in (".csv", ".tsv"):
                sep = "\t" if ext == ".tsv" else ","
                self.model.dataframe().to_csv(path, index=False, sep=sep)
            else:
                engine = "odf" if ext == ".ods" else "openpyxl"
                with pd.ExcelWriter(path, engine=engine) as writer:
                    for name, df in self.sheets.items():
                        df.to_excel(writer, sheet_name=name[:31], index=False)
        except Exception as e:  # noqa: BLE001
            QMessageBox.critical(self, "Could not save", f"{path.name}\n\n{e}")
            return
        self.current_path = path
        self.dirty = False
        self._update_title()
        self._flash(f"Saved {path.name}")

    # ---- misc -------------------------------------------------------------
    def _update_title(self):
        name = self.current_path.name if self.current_path else "No file"
        star = " •" if self.dirty else ""
        self.setWindowTitle(f"{name}{star} — {APP_NAME}")

    def _update_status(self):
        df = self.model.dataframe()
        self._flash(f"{len(df)} rows × {df.shape[1]} columns")

    def _flash(self, msg: str):
        self.status.setText(f"  {msg}")

    def closeEvent(self, event):
        if self.dirty:
            res = QMessageBox.question(
                self, "Unsaved changes",
                "You have unsaved changes. Save before closing?",
                QMessageBox.Save | QMessageBox.Discard | QMessageBox.Cancel,
            )
            if res == QMessageBox.Save:
                self.save()
                event.accept()
            elif res == QMessageBox.Discard:
                event.accept()
            else:
                event.ignore()
        else:
            event.accept()


# ---------------------------------------------------------------------------
# Dark theme stylesheet
# ---------------------------------------------------------------------------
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


def _icon_path() -> Path | None:
    here = Path(__file__).resolve().parent
    for cand in (here / "assets" / "tablo.svg",
                 Path.home() / ".local/share/icons/hicolor/scalable/apps/tablo.svg"):
        if cand.exists():
            return cand
    return None


def main():
    app = QApplication(sys.argv)
    app.setApplicationName(APP_NAME)
    app.setApplicationDisplayName(APP_NAME)
    app.setDesktopFileName("tablo")
    ip = _icon_path()
    if ip:
        app.setWindowIcon(QIcon(str(ip)))

    win = MainWindow()
    if ip:
        win.setWindowIcon(QIcon(str(ip)))
    win.show()

    # open a file passed on the command line (for "Open with" / file manager)
    for arg in sys.argv[1:]:
        p = Path(arg)
        if p.exists() and p.suffix.lower() in SUPPORTED:
            win.load_file(p)
            break

    sys.exit(app.exec())


if __name__ == "__main__":
    main()
