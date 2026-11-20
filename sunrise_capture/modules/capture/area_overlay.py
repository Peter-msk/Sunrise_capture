from __future__ import annotations

from typing import Dict
from PIL import Image
from PySide6.QtCore import QPoint, QRect, QTimer, Qt, Signal
from PySide6.QtGui import QColor, QFont, QPainter, QPen
from PySide6.QtWidgets import QWidget
from ...core import log_error, pil_to_pixmap

class ImmediateAreaCaptureOverlay(QWidget):
    """
    즉시 영역 캡처용 오버레이.
    사용자가 마우스로 드래그하고 왼쪽 버튼을 놓는 순간 바로 캡처합니다.
    흰 배경 문제를 피하기 위해, 먼저 캡처한 스크린샷 이미지를 배경으로 보여주고
    선택 영역은 해당 이미지에서 잘라냅니다.
    """
    captured = Signal(Image.Image, QRect)
    cancelled = Signal()

    def __init__(self, screenshot: Image.Image, monitor: Dict):
        super().__init__()
        self.screenshot = screenshot
        self.monitor = monitor
        self.pixmap = pil_to_pixmap(screenshot)
        self.start_pos = QPoint()
        self.end_pos = QPoint()
        self.dragging = False
        self._finishing = False

        self.setWindowFlags(Qt.Window | Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.Tool)
        # do not let Qt delete the C++ object while mouseReleaseEvent is still unwinding.
        # Some slots open modal dialogs and can spin the event loop before this handler returns.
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
                painter.setPen(QPen(QColor("#ff1744"), 2))
                painter.setBrush(Qt.NoBrush)
                painter.drawRect(r)
                painter.setPen(QPen(QColor(255, 255, 255)))
                painter.setFont(QFont("맑은 고딕", 10))
                painter.drawText(r.topLeft() + QPoint(8, -8), f"{r.width()} x {r.height()}")

        painter.setPen(QPen(QColor(255, 255, 255, 235)))
        painter.setFont(QFont("맑은 고딕", 10))
        painter.drawText(20, 32, "드래그 후 마우스를 놓는 순간 바로 캡처 | Esc 취소")

    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton:
            self.setFocus(Qt.MouseFocusReason)
            self.start_pos = event.position().toPoint()
            self.end_pos = self.start_pos
            self.dragging = True
            self.update()
            event.accept()

    def mouseMoveEvent(self, event):
        if self.dragging:
            self.end_pos = event.position().toPoint()
            self.update()
            event.accept()

    def _finish_overlay(self, emit_func):
        """
        Finish the one-shot overlay without re-entering a deleted Qt object.
        Signal handlers may show dialogs or restore selector windows; therefore
        signal emission is deferred until after the mouse/key event handler returns.
        """
        if getattr(self, "_finishing", False):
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

        def do_emit_and_delete():
            try:
                emit_func()
            except RuntimeError as e:
                log_error(f"ImmediateAreaCaptureOverlay deferred signal failed: {e}")
            except Exception as e:
                log_error(f"ImmediateAreaCaptureOverlay deferred signal failed: {e}")
            finally:
                try:
                    self.deleteLater()
                except Exception:
                    pass

        QTimer.singleShot(0, do_emit_and_delete)

    def mouseReleaseEvent(self, event):
        if event.button() == Qt.LeftButton and self.dragging:
            self.end_pos = event.position().toPoint()
            r = QRect(self.start_pos, self.end_pos).normalized().intersected(self.rect())
            try:
                event.accept()
            except Exception:
                pass
            if r.width() >= 4 and r.height() >= 4:
                cropped = self.screenshot.crop((r.x(), r.y(), r.x() + r.width(), r.y() + r.height()))
                global_rect = QRect(
                    int(self.monitor["left"]) + r.x(),
                    int(self.monitor["top"]) + r.y(),
                    r.width(),
                    r.height()
                )
                self._finish_overlay(lambda c=cropped, gr=global_rect: self.captured.emit(c, gr))
            else:
                self._finish_overlay(lambda: self.cancelled.emit())

    def keyPressEvent(self, event):
        if event.key() == Qt.Key_Escape:
            try:
                event.accept()
            except Exception:
                pass
            self._finish_overlay(lambda: self.cancelled.emit())

__all__ = ['ImmediateAreaCaptureOverlay']
