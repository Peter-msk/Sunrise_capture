from __future__ import annotations

from typing import Dict, Optional
from PIL import Image
from PySide6.QtCore import QPoint, QRect, QTimer, Qt
from PySide6.QtGui import QColor, QFont, QPainter, QPen
from PySide6.QtWidgets import QWidget
from ...core import log_error, pil_to_pixmap

class MultiResizeTemplateOverlay(QWidget):
    """
    다중 영역 크기 일괄 수정 전용 템플릿 선택 오버레이.
    ImmediateAreaCaptureOverlay 신호를 재사용하지 않고 QRect 콜백만 지연 호출합니다.
    목적은 완료 알림/설정창 복원 중 Qt 이벤트 루프가 재진입해 오버레이 C++ 객체가 먼저 삭제되는 문제를 차단하는 것입니다.
    """
    def __init__(self, screenshot: Image.Image, monitor: Dict, on_selected=None, on_cancelled=None):
        super().__init__()
        self.screenshot = screenshot
        self.monitor = monitor
        self.pixmap = pil_to_pixmap(screenshot)
        self.start_pos = QPoint()
        self.end_pos = QPoint()
        self.dragging = False
        self._finishing = False
        self._on_selected = on_selected
        self._on_cancelled = on_cancelled

        self.setWindowFlags(Qt.Window | Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.Tool)
        self.setAttribute(Qt.WA_DeleteOnClose, False)
        self.setFocusPolicy(Qt.StrongFocus)
        self.setCursor(Qt.CrossCursor)
        self.setMouseTracking(True)
        self.setGeometry(
            int(monitor["left"]),
            int(monitor["top"]),
            int(monitor["width"]),
            int(monitor["height"])
        )

    def showEvent(self, event):
        super().showEvent(event)
        QTimer.singleShot(0, self.force_activate)

    def force_activate(self):
        try:
            self.raise_()
            self.activateWindow()
            self.setFocus(Qt.ActiveWindowFocusReason)
        except Exception:
            pass
        try:
            self.grabMouse(Qt.CrossCursor)
        except Exception:
            pass
        try:
            self.grabKeyboard()
        except Exception:
            pass

    def closeEvent(self, event):
        try:
            self.releaseMouse()
        except Exception:
            pass
        try:
            self.releaseKeyboard()
        except Exception:
            pass
        super().closeEvent(event)

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.drawPixmap(0, 0, self.pixmap)
        painter.fillRect(self.rect(), QColor(0, 0, 0, 80))

        if self.dragging:
            r = QRect(self.start_pos, self.end_pos).normalized().intersected(self.rect())
            if r.width() > 0 and r.height() > 0:
                painter.drawPixmap(r, self.pixmap, r)
                painter.setPen(QPen(QColor("#00bcd4"), 2))
                painter.setBrush(Qt.NoBrush)
                painter.drawRect(r)
                painter.setPen(QPen(QColor(255, 255, 255)))
                painter.setFont(QFont("맑은 고딕", 10))
                painter.drawText(r.topLeft() + QPoint(8, -8), f"{r.width()} x {r.height()}")

        painter.setPen(QPen(QColor(255, 255, 255, 235)))
        painter.setFont(QFont("맑은 고딕", 10))
        painter.drawText(20, 32, "다중 영역 새 크기 지정: 드래그 후 마우스를 놓으세요 | Esc 취소")

    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton and not self._finishing:
            self.setFocus(Qt.MouseFocusReason)
            self.start_pos = event.position().toPoint()
            self.end_pos = self.start_pos
            self.dragging = True
            self.update()
            event.accept()

    def mouseMoveEvent(self, event):
        if self.dragging and not self._finishing:
            self.end_pos = event.position().toPoint()
            self.update()
            event.accept()

    def _finish(self, selected_rect: Optional[QRect]):
        if self._finishing:
            return
        self._finishing = True
        self.dragging = False
        try:
            self.releaseMouse()
        except Exception:
            pass
        try:
            self.releaseKeyboard()
        except Exception:
            pass
        try:
            self.hide()
        except Exception:
            pass

        widget = self
        rect_copy = QRect(selected_rect) if isinstance(selected_rect, QRect) and selected_rect.isValid() else None
        selected_cb = self._on_selected
        cancelled_cb = self._on_cancelled
        self._on_selected = None
        self._on_cancelled = None

        def dispatch_and_delete():
            try:
                if rect_copy is not None and selected_cb:
                    selected_cb(rect_copy)
                elif cancelled_cb:
                    cancelled_cb()
            except Exception as e:
                log_error(f"MultiResizeTemplateOverlay dispatch failed: {e}")
            finally:
                try:
                    widget.deleteLater()
                except Exception:
                    pass

        # The delay lets Qt finish the mouse/key event before UI restoration or notices run.
        QTimer.singleShot(80, dispatch_and_delete)

    def mouseReleaseEvent(self, event):
        if event.button() == Qt.LeftButton and self.dragging and not self._finishing:
            self.end_pos = event.position().toPoint()
            r = QRect(self.start_pos, self.end_pos).normalized().intersected(self.rect())
            try:
                event.accept()
            except Exception:
                pass
            if r.width() >= 4 and r.height() >= 4:
                global_rect = QRect(
                    int(self.monitor["left"]) + r.x(),
                    int(self.monitor["top"]) + r.y(),
                    r.width(),
                    r.height()
                )
                self._finish(global_rect)
            else:
                self._finish(None)

    def keyPressEvent(self, event):
        if event.key() == Qt.Key_Escape and not self._finishing:
            try:
                event.accept()
            except Exception:
                pass
            self._finish(None)

__all__ = ['MultiResizeTemplateOverlay']
