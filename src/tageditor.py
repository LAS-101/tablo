"""Popover editor for a Tag cell.

Shows the tags already used in the column as a checkable list (tick the ones
this cell should have) and a field to type/create a brand-new tag.
"""
from __future__ import annotations

from PySide6.QtCore import QSize, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QIcon, QPainter, QPixmap
from PySide6.QtWidgets import (
    QApplication,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from .tags import color_for_tag


def _color_swatch(color: str, size: int = 12) -> QIcon:
    """A small rounded square of the given color, for a list item's icon."""
    pix = QPixmap(size, size)
    pix.fill(Qt.transparent)
    p = QPainter(pix)
    p.setRenderHint(QPainter.Antialiasing, True)
    p.setPen(Qt.NoPen)
    p.setBrush(QColor(color))
    p.drawRoundedRect(0, 0, size, size, 3, 3)
    p.end()
    return QIcon(pix)

_STYLE = """
#tagEditor { background: #232323; border: 1px solid #3a3a3a; border-radius: 8px; }
QListWidget {
    background: #1d1d1d; border: 1px solid #333; border-radius: 6px;
    color: #e6e6e6; outline: none;
}
QListWidget::item { padding: 4px 6px; }
QListWidget::item:hover { background: #2a2a2a; }
QLineEdit {
    background: #262626; color: #e6e6e6; border: 1px solid #353535;
    border-radius: 6px; padding: 5px 8px;
}
QLineEdit:focus { border-color: #4a6fa5; }
QPushButton {
    background: #2f4660; color: #fff; border: none; border-radius: 6px; padding: 6px;
}
QPushButton:hover { background: #365273; }
"""


class TagEditor(QWidget):
    """Composite editor; emits `committed` (apply) or `canceled` (discard)."""

    committed = Signal()
    canceled = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("tagEditor")
        self._committed = False
        self._build()
        self.setStyleSheet(_STYLE)
        app = QApplication.instance()
        if app is not None:
            app.focusChanged.connect(self._on_focus_changed)

    def _build(self):
        lay = QVBoxLayout(self)
        lay.setContentsMargins(8, 8, 8, 8)
        lay.setSpacing(6)

        self.input = QLineEdit()
        self.input.setPlaceholderText("New tag — Enter to add")
        self.input.returnPressed.connect(self._add_from_input)
        lay.addWidget(self.input)

        self.list = QListWidget()
        self.list.setSelectionMode(QListWidget.NoSelection)
        self.list.setIconSize(QSize(12, 12))
        lay.addWidget(self.list, 1)

        self.done_btn = QPushButton("Done")
        self.done_btn.clicked.connect(self._commit)
        lay.addWidget(self.done_btn)

    # ---- data in/out ------------------------------------------------------
    def _make_item(self, tag: str, checked: bool) -> QListWidgetItem:
        """A checkable list item showing the tag in its own color."""
        bg, fg = color_for_tag(tag)
        item = QListWidgetItem(_color_swatch(bg), tag)
        item.setFlags(item.flags() | Qt.ItemIsUserCheckable)
        item.setCheckState(Qt.Checked if checked else Qt.Unchecked)
        item.setForeground(QColor(bg))  # label in the tag's color
        return item

    def set_tags(self, current: list[str], available: list[str]):
        """Populate the list: current tags first (checked), then the rest."""
        ordered = list(current) + [t for t in available if t not in current]
        self.list.clear()
        for t in ordered:
            self.list.addItem(self._make_item(t, t in current))
        self.input.setFocus()

    def get_tags(self) -> list[str]:
        return [
            self.list.item(i).text()
            for i in range(self.list.count())
            if self.list.item(i).checkState() == Qt.Checked
        ]

    # ---- interactions -----------------------------------------------------
    def _add_from_input(self):
        text = self.input.text().strip()
        if not text:
            self._commit()  # Enter on an empty field = Done
            return
        for tok in text.split():
            self._ensure_checked(tok)
        self.input.clear()

    def _ensure_checked(self, tag: str):
        for i in range(self.list.count()):
            item = self.list.item(i)
            if item.text() == tag:
                item.setCheckState(Qt.Checked)
                return
        self.list.addItem(self._make_item(tag, checked=True))

    def _commit(self):
        if self._committed:
            return
        self._committed = True
        self._disconnect()
        self.committed.emit()

    def _disconnect(self):
        app = QApplication.instance()
        if app is not None:
            try:
                app.focusChanged.disconnect(self._on_focus_changed)
            except (RuntimeError, TypeError):
                pass

    def _on_focus_changed(self, old, now):
        # commit when focus leaves the editor entirely (e.g. click another cell)
        if now is None or now is self or self.isAncestorOf(now):
            return
        QTimer.singleShot(0, self._commit)  # defer: don't delete self mid-event

    def keyPressEvent(self, event):
        if event.key() == Qt.Key_Escape:
            self._committed = True
            self._disconnect()
            self.canceled.emit()
            return
        super().keyPressEvent(event)

    def sizeHint(self):
        return QSize(260, 300)
