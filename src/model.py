"""Qt table model backed by a pandas DataFrame."""
from __future__ import annotations

import pandas as pd
from PySide6.QtCore import QAbstractTableModel, QModelIndex, Qt


class DataFrameModel(QAbstractTableModel):
    """Exposes a pandas DataFrame to Qt views, with structural editing."""

    def __init__(self, df: pd.DataFrame | None = None):
        super().__init__()
        self._df = df if df is not None else pd.DataFrame()

    # ---- data access ------------------------------------------------------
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
    def add_row(self, at: int | None = None) -> int:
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

    def add_column(self, name: str) -> str:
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
