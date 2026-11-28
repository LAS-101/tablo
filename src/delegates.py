"""Item delegates — currently the Notion-style tag pill renderer."""
from __future__ import annotations

from PySide6.QtCore import QRect, QSize, Qt
from PySide6.QtGui import QColor, QFont, QPainter, QPen
from PySide6.QtWidgets import QStyle, QStyledItemDelegate

from .tags import color_for_tag


class TagPillDelegate(QStyledItemDelegate):
    """Paints each whitespace-separated token in a cell as a colored pill."""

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
        if option.state & QStyle.State_Selected:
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
                break  # no more horizontal room (single-line, clipped)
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
