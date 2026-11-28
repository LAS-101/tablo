"""The Tablo main window: toolbar, table view, and all user actions."""
from __future__ import annotations

import os
from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtGui import QAction, QKeySequence
from PySide6.QtWidgets import (
    QAbstractItemView,
    QComboBox,
    QFileDialog,
    QHBoxLayout,
    QHeaderView,
    QInputDialog,
    QLabel,
    QLineEdit,
    QMainWindow,
    QMenu,
    QMessageBox,
    QTableView,
    QToolBar,
    QVBoxLayout,
    QWidget,
)

from .constants import APP_NAME
from .delegates import TagPillDelegate
from .io import load_table, save_table
from .model import DataFrameModel
from .proxy import NumericSortProxy
from .settings import set_last_file
from .tags import looks_like_tag_column
from .theme import DARK_QSS


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle(APP_NAME)
        self.resize(1200, 720)

        self.current_path: Path | None = None
        self.sheets: dict = {}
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

        # right-click menus: on a cell (delete row/column) and on a header (delete column)
        self.table.setContextMenuPolicy(Qt.CustomContextMenu)
        self.table.customContextMenuRequested.connect(self._cell_menu)
        hdr = self.table.horizontalHeader()
        hdr.setContextMenuPolicy(Qt.CustomContextMenu)
        hdr.customContextMenuRequested.connect(self._header_menu)

        self._build_toolbar()
        self._build_central()
        self.setStyleSheet(DARK_QSS)
        self._update_title()

    # ---- UI construction --------------------------------------------------
    def _build_toolbar(self):
        tb = QToolBar("Main")
        tb.setMovable(False)
        self.addToolBar(tb)

        self._add_action(tb, "Open", self.open_dialog, QKeySequence.Open)
        self._add_action(tb, "Save", self.save, QKeySequence.Save)
        self._add_action(tb, "Save As", self.save_as, QKeySequence.SaveAs)
        tb.addSeparator()
        self._add_action(tb, "Undo", self.undo, QKeySequence.Undo, "Undo the last change")
        self._add_action(tb, "+ Row", self.add_row, "Ctrl++",
                         "Add a row below the selection")
        self._add_action(tb, "+ Col", self.add_column, tip="Add a new column")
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

    def _add_action(self, toolbar, text, slot, shortcut=None, tip=None):
        act = QAction(text, self)
        if shortcut:
            act.setShortcut(shortcut)
        if tip:
            act.setToolTip(tip)
        act.triggered.connect(slot)
        toolbar.addAction(act)
        return act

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

    # ---- file loading -----------------------------------------------------
    def open_dialog(self):
        start = str(self.current_path.parent) if self.current_path else os.path.expanduser("~")
        path, _ = QFileDialog.getOpenFileName(
            self, "Open table", start,
            "Tables (*.csv *.tsv *.xlsx *.xlsm *.xls *.ods);;All files (*)",
        )
        if path:
            self.load_file(Path(path))

    def load_file(self, path: Path):
        try:
            self.sheets = load_table(path)
        except Exception as e:  # noqa: BLE001
            QMessageBox.critical(self, "Could not open file", f"{path.name}\n\n{e}")
            return

        self.current_path = path
        self.dirty = False
        set_last_file(path)  # remember it for next launch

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

    def _show_sheet(self, name: str):
        self.current_sheet = name
        self.model.set_dataframe(self.sheets[name])
        self._assign_delegates()

        self.table.resizeColumnsToContents()
        for col in range(self.model.columnCount()):
            if self.table.columnWidth(col) > 420:
                self.table.setColumnWidth(col, 420)
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.Interactive)
        self._update_status()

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

    def add_column(self):
        name, ok = QInputDialog.getText(self, "Add column", "Column name:")
        if not ok:
            return
        actual = self.model.add_column(name or "Column")
        self._assign_delegates()
        self.table.resizeColumnToContents(self.model.columnCount() - 1)
        self._mark_dirty()
        self._flash(f'Added column "{actual}"')

    def _delete_rows(self, rows: list[int]):
        if not rows:
            return
        self.model.remove_rows(rows)
        self._mark_dirty()
        self._update_status()

    def _delete_columns(self, cols: list[int]):
        if not cols:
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

    # ---- right-click menus ------------------------------------------------
    def _cell_menu(self, pos):
        index = self.table.indexAt(pos)
        if not index.isValid():
            return
        src = self.proxy.mapToSource(index)
        # act on the selection if there is one, else the cell under the cursor
        rows = self._selected_source_rows() or [src.row()]
        cols = self._selected_source_cols() or [src.column()]

        menu = QMenu(self)
        act_row = menu.addAction(f"Delete row{'s' if len(rows) > 1 else ''}")
        act_col = menu.addAction(f"Delete column{'s' if len(cols) > 1 else ''}")
        chosen = menu.exec(self.table.viewport().mapToGlobal(pos))
        if chosen == act_row:
            self._delete_rows(rows)
        elif chosen == act_col:
            self._delete_columns(cols)

    def _header_menu(self, pos):
        hdr = self.table.horizontalHeader()
        col = hdr.logicalIndexAt(pos)  # proxy sorts rows, not columns, so this is the source column
        if col < 0:
            return
        name = str(self.model.dataframe().columns[col])
        menu = QMenu(self)
        act = menu.addAction(f'Delete column "{name}"')
        chosen = menu.exec(hdr.mapToGlobal(pos))
        if chosen == act:
            self._delete_columns([col])

    # ---- undo -------------------------------------------------------------
    def undo(self):
        if self.model.undo():
            self._assign_delegates()
            self._mark_dirty()
            self._update_status()
            self._flash("Undid last change")
        else:
            self._flash("Nothing to undo")

    # ---- saving -----------------------------------------------------------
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
            if self.current_sheet is not None:
                self.sheets[self.current_sheet] = self.model.dataframe()
            save_table(path, self.sheets)
        except Exception as e:  # noqa: BLE001
            QMessageBox.critical(self, "Could not save", f"{path.name}\n\n{e}")
            return
        self.current_path = path
        self.dirty = False
        self._update_title()
        self._flash(f"Saved {path.name}")

    # ---- status / title ---------------------------------------------------
    def _mark_dirty(self, *args):
        self.dirty = True
        self._update_title()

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
