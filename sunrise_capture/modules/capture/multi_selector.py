from __future__ import annotations

from PySide6.QtCore import QPoint, QRect, Qt
from PySide6.QtGui import QColor, QFont, QPainter, QPen
from PySide6.QtWidgets import QWidget


class MultiAreaSelectorBox(QWidget):
    HANDLE = 8
    MIN_W = 80
    MIN_H = 60

    def __init__(self, box_index: int, rect: QRect, parent=None):
        super().__init__(parent)
        self.box_index = int(box_index)
        self.mode = None
        self.press_global = QPoint()
        self.start_geo = QRect()
        self.setWindowFlags(Qt.Window | Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.Tool)
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self.setMouseTracking(True)
        self.setGeometry(rect)

    def handle_rects(self):
        r = self.rect().adjusted(1, 1, -2, -2)
        s = self.HANDLE
        pts = {
            'tl': r.topLeft(), 'tr': r.topRight(), 'bl': r.bottomLeft(), 'br': r.bottomRight(),
            't': QPoint(r.center().x(), r.top()), 'b': QPoint(r.center().x(), r.bottom()),
            'l': QPoint(r.left(), r.center().y()), 'r': QPoint(r.right(), r.center().y()),
        }
        return {k: QRect(p.x() - s // 2, p.y() - s // 2, s, s) for k, p in pts.items()}

    def hit_test(self, pos: QPoint):
        for name, hr in self.handle_rects().items():
            if hr.contains(pos):
                return name
        if self.rect().contains(pos):
            return 'move'
        return 'none'

    def cursor_for_mode(self, mode: str):
        if mode in ('tl', 'br'):
            return Qt.SizeFDiagCursor
        if mode in ('tr', 'bl'):
            return Qt.SizeBDiagCursor
        if mode in ('l', 'r'):
            return Qt.SizeHorCursor
        if mode in ('t', 'b'):
            return Qt.SizeVerCursor
        if mode == 'move':
            return Qt.SizeAllCursor
        return Qt.ArrowCursor

    def paintEvent(self, event):
        painter = QPainter(self)
        r = self.rect().adjusted(1, 1, -2, -2)
        painter.setBrush(QColor(255, 255, 255, 1))
        painter.setPen(QPen(QColor('#00bcd4'), 2))
        painter.drawRect(r)

        painter.setBrush(QColor(0, 0, 0, 120))
        painter.setPen(Qt.NoPen)
        circle_size = min(64, max(34, min(r.width(), r.height()) // 2))
        circle = QRect(0, 0, circle_size, circle_size)
        circle.moveCenter(r.center())
        painter.drawEllipse(circle)

        painter.setPen(QPen(QColor(255, 255, 255, 240)))
        painter.setFont(QFont('맑은 고딕', max(12, circle_size // 3), QFont.Bold))
        painter.drawText(circle, Qt.AlignCenter, str(self.box_index))

        painter.setBrush(QColor('#00bcd4'))
        painter.setPen(Qt.NoPen)
        for hr in self.handle_rects().values():
            painter.drawRect(hr)

    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton:
            self.press_global = event.globalPosition().toPoint()
            self.start_geo = self.geometry()
            self.mode = self.hit_test(event.position().toPoint())
            self.raise_()
            self.setCursor(self.cursor_for_mode(self.mode))
            event.accept()

    def mouseMoveEvent(self, event):
        pos = event.position().toPoint()
        if self.mode is None:
            self.setCursor(self.cursor_for_mode(self.hit_test(pos)))
            return
        gp = event.globalPosition().toPoint()
        delta = gp - self.press_global
        g = QRect(self.start_geo)
        mode = self.mode
        if mode == 'move':
            g.translate(delta)
        else:
            left, top, right, bottom = g.left(), g.top(), g.right(), g.bottom()
            if 'l' in mode:
                left += delta.x()
            if 'r' in mode:
                right += delta.x()
            if 't' in mode:
                top += delta.y()
            if 'b' in mode:
                bottom += delta.y()
            g = QRect(QPoint(left, top), QPoint(right, bottom)).normalized()
        if g.width() < self.MIN_W:
            g.setWidth(self.MIN_W)
        if g.height() < self.MIN_H:
            g.setHeight(self.MIN_H)
        self.setGeometry(g)
        self.update()
        event.accept()

    def mouseReleaseEvent(self, event):
        self.mode = None
        self.setCursor(Qt.ArrowCursor)
        event.accept()

__all__ = ["MultiAreaSelectorBox"]
