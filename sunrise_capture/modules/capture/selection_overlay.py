from __future__ import annotations

from typing import Dict

from PIL import Image
from PySide6.QtCore import QPoint, QRect, Qt, Signal
from PySide6.QtGui import QColor, QFont, QPainter, QPen
from PySide6.QtWidgets import QWidget

from ..storage.image_convert import pil_to_pixmap

class CaptureSelectionOverlay(QWidget):
    """
    흰색 배경이 찍히는 문제를 피하기 위해, 실제 투명창을 화면에 올린 뒤 다시 캡처하지 않습니다.
    먼저 전체 화면을 캡처하고, 그 이미지를 오버레이 배경으로 보여준 다음,
    사용자가 만든 캡처박스 영역을 해당 이미지에서 잘라냅니다.
    """
    captured = Signal(Image.Image, QRect)
    cancelled = Signal()

    HANDLE = 9

    def __init__(self, screenshot: Image.Image, monitor: Dict):
        super().__init__()
        self.screenshot = screenshot
        self.monitor = monitor
        self.pixmap = pil_to_pixmap(screenshot)
        self.rect_local = QRect()
        self.start_pos = QPoint()
        self.drag_mode = "new"
        self.dragging = False
        self.hover_handle = None

        self.setWindowFlags(Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.Tool)
        self.setCursor(Qt.CrossCursor)
        self.setMouseTracking(True)
        self.setGeometry(
            int(monitor["left"]),
            int(monitor["top"]),
            int(monitor["width"]),
            int(monitor["height"])
        )

    def handle_rects(self, rect: QRect):
        s = self.HANDLE
        pts = {
            "tl": rect.topLeft(),
            "tr": rect.topRight(),
            "bl": rect.bottomLeft(),
            "br": rect.bottomRight(),
            "t": QPoint(rect.center().x(), rect.top()),
            "b": QPoint(rect.center().x(), rect.bottom()),
            "l": QPoint(rect.left(), rect.center().y()),
            "r": QPoint(rect.right(), rect.center().y()),
        }
        return {k: QRect(p.x() - s // 2, p.y() - s // 2, s, s) for k, p in pts.items()}

    def hit_test(self, pos: QPoint):
        if self.rect_local.isNull():
            return "new"
        rect = self.rect_local.normalized()
        for name, hr in self.handle_rects(rect).items():
            if hr.contains(pos):
                return name
        if rect.contains(pos):
            return "move"
        return "new"

    def cursor_for_mode(self, mode: str):
        if mode in ("tl", "br"):
            return Qt.SizeFDiagCursor
        if mode in ("tr", "bl"):
            return Qt.SizeBDiagCursor
        if mode in ("l", "r"):
            return Qt.SizeHorCursor
        if mode in ("t", "b"):
            return Qt.SizeVerCursor
        if mode == "move":
            return Qt.SizeAllCursor
        return Qt.CrossCursor

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.drawPixmap(0, 0, self.pixmap)

        # 전체는 어둡게, 캡처박스 안은 원본처럼 보이게 처리
        painter.fillRect(self.rect(), QColor(0, 0, 0, 80))

        if not self.rect_local.isNull():
            r = self.rect_local.normalized().intersected(self.rect())
            painter.drawPixmap(r, self.pixmap, r)

            painter.setPen(QPen(QColor("#ff1744"), 2))
            painter.setBrush(Qt.NoBrush)
            painter.drawRect(r)

            painter.setBrush(QColor("#ff1744"))
            painter.setPen(Qt.NoPen)
            for hr in self.handle_rects(r).values():
                painter.drawRect(hr)

            painter.setPen(QPen(QColor(255, 255, 255)))
            painter.setFont(QFont("맑은 고딕", 10))
            painter.drawText(r.topLeft() + QPoint(8, -8), f"{r.width()} x {r.height()}")

        painter.setPen(QPen(QColor(255, 255, 255, 235)))
        painter.setFont(QFont("맑은 고딕", 10))
        guide = "드래그: 캡처박스 생성/이동 | 모서리/변: 크기 조정 | Enter 또는 더블클릭: 캡처 | Esc: 취소"
        painter.drawText(20, 32, guide)

    def mousePressEvent(self, event):
        if event.button() != Qt.LeftButton:
            return
        self.start_pos = event.position().toPoint()
        self.drag_mode = self.hit_test(self.start_pos)
        self.dragging = True
        if self.drag_mode == "new":
            self.rect_local = QRect(self.start_pos, self.start_pos)
        self.update()

    def mouseMoveEvent(self, event):
        pos = event.position().toPoint()
        if not self.dragging:
            mode = self.hit_test(pos)
            self.setCursor(self.cursor_for_mode(mode))
            return

        old = self.rect_local.normalized()
        dx = pos.x() - self.start_pos.x()
        dy = pos.y() - self.start_pos.y()

        if self.drag_mode == "new":
            self.rect_local = QRect(self.start_pos, pos).normalized()
        elif self.drag_mode == "move":
            moved = QRect(old)
            moved.translate(dx, dy)
            moved = moved.intersected(self.rect())
            if moved.width() > 0 and moved.height() > 0:
                self.rect_local = moved
            self.start_pos = pos
        else:
            left, top, right, bottom = old.left(), old.top(), old.right(), old.bottom()
            if "l" in self.drag_mode:
                left = pos.x()
            if "r" in self.drag_mode:
                right = pos.x()
            if "t" in self.drag_mode:
                top = pos.y()
            if "b" in self.drag_mode:
                bottom = pos.y()
            self.rect_local = QRect(QPoint(left, top), QPoint(right, bottom)).normalized().intersected(self.rect())

        self.update()

    def mouseReleaseEvent(self, event):
        if event.button() == Qt.LeftButton:
            self.dragging = False
            if self.rect_local.width() < 4 or self.rect_local.height() < 4:
                self.rect_local = QRect()
            self.update()

    def mouseDoubleClickEvent(self, event):
        if event.button() == Qt.LeftButton:
            self.confirm_capture()

    def keyPressEvent(self, event):
        if event.key() in (Qt.Key_Return, Qt.Key_Enter):
            self.confirm_capture()
        elif event.key() == Qt.Key_Escape:
            self.cancelled.emit()
            self.close()
        elif not self.rect_local.isNull():
            step = 10 if event.modifiers() & Qt.ShiftModifier else 1
            r = QRect(self.rect_local)
            if event.key() == Qt.Key_Left:
                r.translate(-step, 0)
            elif event.key() == Qt.Key_Right:
                r.translate(step, 0)
            elif event.key() == Qt.Key_Up:
                r.translate(0, -step)
            elif event.key() == Qt.Key_Down:
                r.translate(0, step)
            self.rect_local = r.intersected(self.rect())
            self.update()

    def confirm_capture(self):
        if self.rect_local.isNull() or self.rect_local.width() < 4 or self.rect_local.height() < 4:
            return
        r = self.rect_local.normalized().intersected(self.rect())
        cropped = self.screenshot.crop((r.x(), r.y(), r.x() + r.width(), r.y() + r.height()))
        global_rect = QRect(
            int(self.monitor["left"]) + r.x(),
            int(self.monitor["top"]) + r.y(),
            r.width(),
            r.height()
        )
        self.captured.emit(cropped, global_rect)
        self.close()

__all__ = ['CaptureSelectionOverlay']
