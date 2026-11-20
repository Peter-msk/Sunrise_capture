from __future__ import annotations

import copy
from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QImage, QKeySequence, QPainter, QPen, QPixmap


class CanvasInputMixin:
    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.SmoothPixmapTransform, True)
        painter.scale(self.zoom_factor, self.zoom_factor)
        painter.drawImage(0, 0, self.working)

        if self.preview_item is not None:
            temp = QImage(self.working.size(), QImage.Format_ARGB32)
            temp.fill(Qt.transparent)
            self.render_item(temp, self.preview_item)
            painter.drawImage(0, 0, temp)

        if self.selected_index is not None and 0 <= self.selected_index < len(self.items):
            r = self.bbox_item(self.items[self.selected_index])
            selection_pen = QPen(QColor("#1e88e5"), 1, Qt.DashLine)
            selection_pen.setWidthF(max(0.25, 1.0 / max(self.zoom_factor, 0.01)))
            painter.setPen(selection_pen)
            painter.setBrush(Qt.NoBrush)
            painter.drawRect(r)

    def mousePressEvent(self, event):
        if event.button() != Qt.LeftButton:
            return

        pos = self.image_point(event.position().toPoint())
        self.start = pos
        self.last = pos

        if self.tool == "select":
            self.selected_index = self.hit_test(pos)
            if self.selected_index is not None:
                self.moving = True
                self.moved = False
                self.move_last = pos
                self.move_original = copy.deepcopy(self.items)
            self.update()
            return

        if self.tool == "text":
            self.add_text(pos)
            return
        if self.tool == "marker":
            self.add_marker(pos)
            return

        self.drawing = True
        self.preview_item = None
        self.current_points = [self.point_to_list(pos)]

    def mouseMoveEvent(self, event):
        pos = self.image_point(event.position().toPoint())
        self.last = pos

        if self.tool == "select" and self.moving and self.selected_index is not None:
            dx = pos.x() - self.move_last.x()
            dy = pos.y() - self.move_last.y()
            if dx or dy:
                self.offset_item(self.items[self.selected_index], dx, dy)
                self.move_last = pos
                self.moved = True
                self.request_render()
            return

        if not self.drawing:
            return

        if self.tool in ("pen", "highlighter"):
            self.current_points.append(self.point_to_list(pos))
            self.preview_item = {
                "type": self.tool,
                "points": list(self.current_points),
                "color": self.color_string(),
                "width": int(self.width),
                "transparency": self.highlighter_transparency,
            }
        elif self.tool in ("rect", "ellipse", "line", "arrow", "mosaic"):
            self.preview_item = self.make_item(self.tool, self.start, pos)

        self.update()

    def mouseReleaseEvent(self, event):
        pos = self.image_point(event.position().toPoint())
        self.last = pos

        if self.tool == "select":
            if self.moving and self.moved:
                # A final synchronous render makes the committed state and the
                # displayed state identical even if a queued move is pending.
                self.request_render(immediate=True)
                self.commit_history()
                self.changed.emit()
            self.moving = False
            self.move_original = None
            self.update()
            return

        if not self.drawing:
            return

        item = None
        if self.tool in ("pen", "highlighter"):
            if len(self.current_points) >= 2:
                item = {
                    "type": self.tool,
                    "points": list(self.current_points),
                    "color": self.color_string(),
                    "width": int(self.width),
                    "transparency": self.highlighter_transparency,
                }
        elif self.tool in ("rect", "ellipse", "line", "arrow", "mosaic"):
            item = self.make_item(self.tool, self.start, pos)

        self.drawing = False
        self.preview_item = None
        self.current_points = []

        if item:
            self.items.append(item)
            self.selected_index = len(self.items) - 1
            self.commit_history()
            self.render_all()
            self.changed.emit()
            self.update()

    def keyPressEvent(self, event):
        if self.drawing and self.tool in ("rect", "ellipse") and event.key() == Qt.Key_Shift:
            self.preview_item = self.make_item(self.tool, self.start, self.last)
            self.update()
            return

        if event.matches(QKeySequence.Undo):
            self.undo()
            return
        if event.matches(QKeySequence.Redo):
            self.redo()
            return
        if event.key() in (Qt.Key_Delete, Qt.Key_Backspace):
            self.delete_selected()
            return

        if self.tool == "select" and self.selected_index is not None:
            step = 10 if event.modifiers() & Qt.ShiftModifier else 1
            dx = dy = 0
            if event.key() == Qt.Key_Left:
                dx = -step
            elif event.key() == Qt.Key_Right:
                dx = step
            elif event.key() == Qt.Key_Up:
                dy = -step
            elif event.key() == Qt.Key_Down:
                dy = step

            if dx or dy:
                self.offset_item(self.items[self.selected_index], dx, dy)
                self.commit_history()
                self.render_all()
                self.changed.emit()
                self.update()

    def keyReleaseEvent(self, event):
        if self.drawing and self.tool in ("rect", "ellipse") and event.key() == Qt.Key_Shift:
            self.preview_item = self.make_item(self.tool, self.start, self.last)
            self.update()
            return

    def result_pixmap(self) -> QPixmap:
        self.render_all()
        return QPixmap.fromImage(self.working)

__all__ = ["CanvasInputMixin"]
