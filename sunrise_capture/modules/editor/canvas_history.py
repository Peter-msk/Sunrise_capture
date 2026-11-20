from __future__ import annotations

import copy
from PySide6.QtGui import QColor


class CanvasHistoryMixin:
    def sizeHint(self):
        return self.base.size()

    def set_tool(self, tool: str):
            # Keep a dedicated yellow/translucent marker colour instead of reusing
            # the ordinary pen colour. This prevents the highlighter from behaving
            # like a thick opaque pen while preserving the user's normal pen colour.
        if self.tool == "highlighter":
            self.highlighter_color = QColor(self.color)
        else:
            self.pen_color = QColor(self.color)
        self.tool = tool
        self.color = QColor(self.highlighter_color if tool == "highlighter" else self.pen_color)
        if tool != "select":
            self.selected_index = None
        self.update()

    def set_color(self, color: QColor):
        self.color = QColor(color)
        if self.tool == "highlighter":
            self.highlighter_color = QColor(color)
        else:
            self.pen_color = QColor(color)

    def set_width(self, width: int):
        self.width = width

    def set_line_style(self, line_style: str):
        self.line_style = "dashed" if str(line_style).lower() == "dashed" else "solid"

    def set_highlighter_transparency(self, transparency: int):
        try:
            value = int(transparency)
        except (TypeError, ValueError):
            value = self.highlighter_transparency
        self.highlighter_transparency = max(0, min(100, value))

    def color_string(self):
        return self.color.name(QColor.HexArgb)

    def pen_color_string(self):
        return self.pen_color.name(QColor.HexRgb)

    def commit_history(self):
        self._history.commit(self.items)

    def restore_items(self, items):
        self.items = copy.deepcopy(items)
        self.selected_index = None
        self.render_all()
        self.changed.emit()
        self.update()

    def undo(self):
        state = self._history.undo()
        if state is not None:
            self.restore_items(state)

    def redo(self):
        state = self._history.redo()
        if state is not None:
            self.restore_items(state)

    def duplicate_selected(self):
        if self.selected_index is None or not (0 <= self.selected_index < len(self.items)):
            return
        item = copy.deepcopy(self.items[self.selected_index])
        if item.get("type") == "marker":
            item["number"] = self.marker_counter
            self.marker_counter += 1
        self.offset_item(item, 12, 12)
        self.items.append(item)
        self.selected_index = len(self.items) - 1
        self.commit_history()
        self.render_all()
        self.changed.emit()
        self.update()

    def delete_selected(self):
        if self.selected_index is None:
            return
        if 0 <= self.selected_index < len(self.items):
            del self.items[self.selected_index]
            self.selected_index = None
            self.commit_history()
            self.render_all()
            self.changed.emit()
            self.update()

__all__ = ["CanvasHistoryMixin"]
