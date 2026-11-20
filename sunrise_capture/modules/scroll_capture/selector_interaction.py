from __future__ import annotations

from .geometry import MIN_SELECTION_HEIGHT, MIN_SELECTION_WIDTH
from .qt_compat import QColor, QFont, QKeyEvent, QMouseEvent, QPainter, QPen, QPoint, QRect, Qt


class ScrollSelectorInteractionMixin:
    def handle_rects(self) -> dict[str, QRect]:
        rect = self.rect().adjusted(1, 1, -2, -2)
        size = self.HANDLE
        points = {
            "tl": rect.topLeft(),
            "tr": rect.topRight(),
            "bl": rect.bottomLeft(),
            "br": rect.bottomRight(),
            "t": QPoint(rect.center().x(), rect.top()),
            "b": QPoint(rect.center().x(), rect.bottom()),
            "l": QPoint(rect.left(), rect.center().y()),
            "r": QPoint(rect.right(), rect.center().y()),
        }
        return {
            key: QRect(point.x() - size // 2, point.y() - size // 2, size, size)
            for key, point in points.items()
        }

    def _hit_test(self, point: QPoint) -> str:
        for name, handle in self.handle_rects().items():
            if handle.contains(point):
                return name
        if self._use_fixed_region and abs(point.y() - self._split_y) <= 14:
            return "split"
        return "move" if self.rect().contains(point) else "none"

    @staticmethod
    def _cursor_for_mode(mode: str):
        if mode in ("tl", "br"):
            return Qt.CursorShape.SizeFDiagCursor
        if mode in ("tr", "bl"):
            return Qt.CursorShape.SizeBDiagCursor
        if mode in ("l", "r"):
            return Qt.CursorShape.SizeHorCursor
        if mode in ("t", "b", "split"):
            return Qt.CursorShape.SizeVerCursor
        if mode == "move":
            return Qt.CursorShape.SizeAllCursor
        return Qt.CursorShape.ArrowCursor

    def paintEvent(self, _event) -> None:  # noqa: N802
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        rect = self.rect().adjusted(1, 1, -2, -2)

        painter.setBrush(QColor(255, 255, 255, 2))
        border = QPen(QColor("#2563eb"), 3)
        if self._passthrough:
            border.setStyle(Qt.PenStyle.DashLine)
        border.setCosmetic(True)
        painter.setPen(border)
        painter.drawRect(rect)

        # Target-manipulation mode is intentionally almost invisible.  The
        # selector keeps only a dashed outline so fixed-header buttons and
        # labels remain readable while all input passes to the page below.
        if not self._passthrough:
            if self._use_fixed_region and self._split_y > 0:
                fixed_rect = QRect(rect.left(), rect.top(), rect.width(), self._split_y)
                scroll_rect = QRect(
                    rect.left(),
                    rect.top() + self._split_y,
                    rect.width(),
                    max(1, rect.height() - self._split_y),
                )
                painter.fillRect(fixed_rect, QColor(245, 158, 11, 42))
                painter.fillRect(scroll_rect, QColor(16, 185, 129, 34))
                split_pen = QPen(QColor("#f59e0b"), 3)
                split_pen.setCosmetic(True)
                painter.setPen(split_pen)
                painter.drawLine(rect.left(), self._split_y, rect.right(), self._split_y)
            else:
                painter.fillRect(rect, QColor(16, 185, 129, 30))

            painter.setBrush(QColor("#2563eb"))
            painter.setPen(Qt.PenStyle.NoPen)
            for handle in self.handle_rects().values():
                painter.drawRect(handle)

        if not self._passthrough and self.width() >= 250 and self.height() >= 150:
            fixed = self._split_y if self._use_fixed_region else 0
            scroll = max(0, rect.height() - fixed)
            badge = QRect(10, 10, min(360, self.width() - 20), 31)
            painter.setBrush(QColor(15, 23, 42, 205))
            painter.setPen(QPen(QColor(255, 255, 255, 75), 1))
            painter.drawRoundedRect(badge, 8, 8)
            painter.setPen(QColor("#ffffff"))
            painter.setFont(QFont("Malgun Gothic", 9, QFont.Weight.Bold))
            label = (
                f"고정 {fixed}px · 스크롤 {scroll}px"
                if self._use_fixed_region
                else f"전체 스크롤 영역 {scroll}px"
            )
            painter.drawText(badge, Qt.AlignmentFlag.AlignCenter, label)

    def mousePressEvent(self, event: QMouseEvent) -> None:  # noqa: N802
        if event.button() == Qt.MouseButton.RightButton:
            self._move_to_cursor_screen()
            event.accept()
            return
        if event.button() != Qt.MouseButton.LeftButton:
            event.ignore()
            return
        point = event.position().toPoint()
        self._mode = self._hit_test(point)
        self._press_global = event.globalPosition().toPoint()
        self._start_geometry = QRect(self.geometry())
        self._dragging_split = self._mode == "split"
        self.setCursor(self._cursor_for_mode(self._mode))
        try:
            self.grabMouse()
        except Exception:
            pass
        event.accept()

    def mouseMoveEvent(self, event: QMouseEvent) -> None:  # noqa: N802
        point = event.position().toPoint()
        if self._mode is None:
            self.setCursor(self._cursor_for_mode(self._hit_test(point)))
            return
        if self._dragging_split:
            self._set_split_from_local_y(point.y())
            event.accept()
            return

        delta = event.globalPosition().toPoint() - self._press_global
        geometry = QRect(self._start_geometry)
        mode = self._mode
        if mode == "move":
            geometry.translate(delta)
        elif mode in ("tl", "tr", "bl", "br", "l", "r", "t", "b"):
            left, top, right, bottom = (
                geometry.left(), geometry.top(), geometry.right(), geometry.bottom()
            )
            if "l" in mode:
                left += delta.x()
            if "r" in mode:
                right += delta.x()
            if "t" in mode:
                top += delta.y()
            if "b" in mode:
                bottom += delta.y()
            geometry = QRect(QPoint(left, top), QPoint(right, bottom)).normalized()

        if geometry.width() < MIN_SELECTION_WIDTH:
            if "l" in mode:
                geometry.setLeft(geometry.right() - MIN_SELECTION_WIDTH + 1)
            else:
                geometry.setWidth(MIN_SELECTION_WIDTH)
        if geometry.height() < MIN_SELECTION_HEIGHT:
            if "t" in mode:
                geometry.setTop(geometry.bottom() - MIN_SELECTION_HEIGHT + 1)
            else:
                geometry.setHeight(MIN_SELECTION_HEIGHT)
        self.setGeometry(geometry)
        self.update()
        event.accept()

    def mouseReleaseEvent(self, event: QMouseEvent) -> None:  # noqa: N802
        try:
            self.releaseMouse()
        except Exception:
            pass
        self._mode = None
        self._dragging_split = False
        self.setCursor(Qt.CursorShape.ArrowCursor)
        self._update_toolbar_status()
        event.accept()

    def mouseDoubleClickEvent(self, event: QMouseEvent) -> None:  # noqa: N802
        if event.button() == Qt.MouseButton.LeftButton and not self._passthrough:
            self._confirm()
            event.accept()

    def keyPressEvent(self, event: QKeyEvent) -> None:  # noqa: N802
        key = event.key()
        if key == Qt.Key.Key_Escape:
            self.close()
            return
        if key in (Qt.Key.Key_Return, Qt.Key.Key_Enter):
            self._confirm()
            return
        if key == Qt.Key.Key_F:
            self._set_fixed_enabled(not self._use_fixed_region)
            return
        step = 10 if event.modifiers() & Qt.KeyboardModifier.ShiftModifier else 1
        geometry = QRect(self.geometry())
        if key == Qt.Key.Key_Left:
            geometry.translate(-step, 0)
        elif key == Qt.Key.Key_Right:
            geometry.translate(step, 0)
        elif key == Qt.Key.Key_Up:
            geometry.translate(0, -step)
        elif key == Qt.Key.Key_Down:
            geometry.translate(0, step)
        else:
            event.ignore()
            return
        self.setGeometry(geometry)
        event.accept()

__all__ = ["ScrollSelectorInteractionMixin"]
