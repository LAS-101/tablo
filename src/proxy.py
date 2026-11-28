"""Sort/filter proxy with numeric-aware comparison."""
from __future__ import annotations

from PySide6.QtCore import QSortFilterProxyModel, Qt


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
