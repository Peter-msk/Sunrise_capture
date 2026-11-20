from __future__ import annotations

from PySide6.QtCore import QPoint, QRect, QTimer, Qt
from PySide6.QtGui import QColor, QFont, QGuiApplication, QPainter, QPen

from ...core import log_error


class FixedSelectorGeometryMixin:
    def resizeEvent(self, event):
        if self.multi_mode:
            btn_h = 30
            self.multi_count_label.setGeometry(14, 44, 88, btn_h)
            self.multi_count_spin.setGeometry(112, 44, 96, btn_h)
            self.multi_create_btn.setGeometry(222, 44, 142, btn_h)
            self.multi_upto_label.setGeometry(14, 84, 88, btn_h)
            self.multi_upto_spin.setGeometry(112, 84, 96, btn_h)
            self.multi_run_btn.setGeometry(222, 84, 142, btn_h)
            self.multi_toggle_label.setGeometry(14, 124, 88, btn_h)
            btn_w, gap = 36, 7
            start_x, start_y = 112, 124
            for idx, btn in enumerate(self.multi_number_buttons):
                row, col = idx // 5, idx % 5
                btn.setGeometry(start_x + col * (btn_w + gap), start_y + row * 34, btn_w, btn_h)
            self.multi_resize_btn.setGeometry(14, 270, 158, btn_h)
            self.multi_clear_btn.setGeometry(184, 270, 112, btn_h)
            self.multi_back_btn.setGeometry(308, 270, 78, btn_h)
            self.multi_template_save_btn.setGeometry(14, 310, 178, btn_h)
            self.multi_template_load_btn.setGeometry(204, 310, 182, btn_h)
            self.close_btn.setGeometry(self.width() - 38, 7, 30, btn_h)
        else:
            self._position_toolbar()
        if event is not None:
            super().resizeEvent(event)

    def moveEvent(self, event):
        self._position_toolbar()
        if event is not None:
            super().moveEvent(event)

    def showEvent(self, event):
        if self.toolbar is not None:
            self._position_toolbar()
            self.toolbar.show()
            self.toolbar.raise_()
        if event is not None:
            super().showEvent(event)

    def hideEvent(self, event):
        if self.toolbar is not None:
            self.toolbar.hide()
        if event is not None:
            super().hideEvent(event)

    def _position_toolbar(self):
        if self.toolbar is None or self.multi_mode or self._toolbar_positioning:
            return
        self._toolbar_positioning = True
        try:
            if not self.toolbar.position_near(self):
                self._reserve_toolbar_lane()
                self.toolbar.position_near(self)
            self.toolbar.raise_()
            QTimer.singleShot(0, self.toolbar.raise_)
        finally:
            self._toolbar_positioning = False

    def _reserve_toolbar_lane(self) -> None:
        """Create a non-overlapping toolbar lane only when every screen is full."""
        try:
            selector_geo = self.frameGeometry()
            screen = QGuiApplication.screenAt(selector_geo.center()) or QGuiApplication.primaryScreen()
            if screen is None:
                return
            available = screen.availableGeometry()
            lane_height = 56
            usable_height = available.height() - lane_height
            if usable_height < self.MIN_H:
                return

            width = min(max(self.MIN_W, selector_geo.width()), available.width())
            height = min(max(self.MIN_H, selector_geo.height()), usable_height)
            left = max(available.left(), min(selector_geo.left(), available.right() - width + 1))
            top = max(available.top() + lane_height, min(selector_geo.top(), available.bottom() - height + 1))
            self.setGeometry(left, top, width, height)
        except Exception as exc:
            log_error(f"reserve area toolbar lane failed: {exc}")

    def capture_rect_local(self) -> QRect:
        return self.rect().adjusted(1, 1, -2, -2)

    def capture_rect_global(self) -> QRect:
        r = self.capture_rect_local()
        top_left = self.mapToGlobal(r.topLeft())
        return QRect(top_left.x(), top_left.y(), r.width(), r.height())

    def paintEvent(self, event):
        painter = QPainter(self)
        if self.multi_mode:
            painter.setRenderHint(QPainter.Antialiasing, True)
            painter.setPen(QPen(QColor(255, 255, 255, 190), 1))
            painter.setBrush(QColor(20, 20, 20, 214))
            painter.drawRoundedRect(self.rect().adjusted(0, 0, -1, -1), 12, 12)
            painter.setPen(QPen(QColor(167, 139, 250, 230), 2))
            painter.drawLine(12, 34, self.width() - 42, 34)
            painter.setPen(QPen(QColor(255, 255, 255, 245)))
            painter.setFont(QFont('맑은 고딕', 10, QFont.Bold))
            painter.drawText(14, 24, '다중 영역 캡처 컨트롤')
            painter.setPen(QPen(QColor(230, 230, 230, 230)))
            painter.setFont(QFont('맑은 고딕', 8))
            guide = (
                f'생성 영역: {self.multi_created_count}개 / 최대 20개\n'
                f'{self.multi_numbers_text()}\n'
                '번호 버튼: 누르면 해당 영역 숨김, 다시 누르면 원래 자리/크기로 표시\n'
                '크기 일괄 수정: 전체 또는 지정 번호만 새 드래그 크기로 변경'
            )
            painter.drawText(QRect(14, 350, self.width() - 28, 96), Qt.TextWordWrap, guide)
            return

        rect = self.rect().adjusted(1, 1, -2, -2)
        painter.setBrush(QColor(255, 255, 255, 1))
        painter.setPen(QPen(QColor(self.spec.accent), 2))
        painter.drawRect(rect)
        painter.setBrush(QColor(self.spec.accent))
        painter.setPen(Qt.NoPen)
        for handle in self.handle_rects().values():
            painter.drawRect(handle)
        if self.width() >= 150 and self.height() >= 72:
            painter.setPen(QPen(QColor(255, 255, 255, 235)))
            painter.setBrush(QColor(15, 23, 42, 150))
            badge = QRect(8, 8, min(150, self.width() - 16), 26)
            painter.drawRoundedRect(badge, 7, 7)
            painter.setFont(QFont('맑은 고딕', 8, QFont.Bold))
            painter.drawText(badge, Qt.AlignCenter, f'{self.width()} × {self.height()}')

    def handle_rects(self):
        if self.multi_mode:
            return {}
        r = self.rect().adjusted(1, 1, -2, -2)
        s = self.HANDLE
        points = {
            'tl': r.topLeft(), 'tr': r.topRight(), 'bl': r.bottomLeft(), 'br': r.bottomRight(),
            't': QPoint(r.center().x(), r.top()), 'b': QPoint(r.center().x(), r.bottom()),
            'l': QPoint(r.left(), r.center().y()), 'r': QPoint(r.right(), r.center().y()),
        }
        return {key: QRect(point.x() - s // 2, point.y() - s // 2, s, s) for key, point in points.items()}

    def _point_in_control_widget(self, pos: QPoint) -> bool:
        for widget in self._multi_widgets() + [self.close_btn]:
            try:
                if widget.isVisible() and widget.geometry().contains(pos):
                    return True
            except Exception:
                pass
        return False

    def hit_test(self, pos: QPoint):
        if self.multi_mode:
            if self._point_in_control_widget(pos):
                return 'none'
            return 'move' if self.rect().contains(pos) else 'none'
        for name, handle in self.handle_rects().items():
            if handle.contains(pos):
                return name
        return 'move' if self.rect().contains(pos) else 'none'

    @staticmethod
    def cursor_for_mode(mode: str):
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

    def mousePressEvent(self, event):
        if event.button() in (Qt.LeftButton, Qt.RightButton):
            local_pos = event.position().toPoint()
            if self.multi_mode and self._point_in_control_widget(local_pos):
                self.mode = None
                self.setCursor(Qt.ArrowCursor)
                event.ignore()
                return
            self.press_global = event.globalPosition().toPoint()
            self.start_geo = self.geometry()
            self.moved = False
            self.mode = self.hit_test(local_pos)
            self.setCursor(self.cursor_for_mode(self.mode))
            try:
                self.grabMouse()
            except Exception:
                pass
            event.accept()

    def mouseMoveEvent(self, event):
        pos = event.position().toPoint()
        if self.mode is None:
            self.setCursor(self.cursor_for_mode(self.hit_test(pos)))
            return
        global_pos = event.globalPosition().toPoint()
        delta = global_pos - self.press_global
        if delta.manhattanLength() > 3:
            self.moved = True
        geometry = QRect(self.start_geo)
        mode = self.mode
        if mode == 'move':
            geometry.translate(delta)
        elif mode in ('tl', 'tr', 'bl', 'br', 'l', 'r', 't', 'b'):
            left, top, right, bottom = geometry.left(), geometry.top(), geometry.right(), geometry.bottom()
            if 'l' in mode:
                left += delta.x()
            if 'r' in mode:
                right += delta.x()
            if 't' in mode:
                top += delta.y()
            if 'b' in mode:
                bottom += delta.y()
            geometry = QRect(QPoint(left, top), QPoint(right, bottom)).normalized()
        if geometry.width() < self.MIN_W:
            if 'l' in mode:
                geometry.setLeft(geometry.right() - self.MIN_W + 1)
            else:
                geometry.setWidth(self.MIN_W)
        if geometry.height() < self.MIN_H:
            if 't' in mode:
                geometry.setTop(geometry.bottom() - self.MIN_H + 1)
            else:
                geometry.setHeight(self.MIN_H)
        self.setGeometry(geometry)
        self._position_toolbar()
        self.update()
        event.accept()

    def mouseReleaseEvent(self, event):
        try:
            self.releaseMouse()
        except Exception:
            pass
        self.mode = None
        self.setCursor(Qt.ArrowCursor)
        event.accept()

    def keyPressEvent(self, event):
        if event.key() == Qt.Key_Escape:
            self.close()
        else:
            event.ignore()

    def closeEvent(self, event):
        if self.toolbar is not None:
            try:
                self.toolbar.hide()
                self.toolbar.deleteLater()
            except Exception:
                pass
            self.toolbar = None
        if not self._cancel_emitted:
            self._cancel_emitted = True
            self.cancelled.emit()
        super().closeEvent(event)

__all__ = ["FixedSelectorGeometryMixin"]
