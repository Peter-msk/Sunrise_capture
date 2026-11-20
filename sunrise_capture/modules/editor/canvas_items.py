from __future__ import annotations

from PySide6.QtCore import QPoint, QRect, Qt
from PySide6.QtWidgets import QApplication, QInputDialog


class CanvasItemsMixin:
    def make_item(self, tool: str, start: QPoint, end: QPoint):
        common = {"type": tool, "color": self.color_string(), "width": int(self.width)}

        if tool in ("rect", "ellipse"):
            if QApplication.keyboardModifiers() & Qt.ShiftModifier:
                r = self.constrained_rect(start, end)
            else:
                r = QRect(start, end).normalized()
            common["rect"] = self.rect_to_list(r)
            common["line_style"] = self.line_style
            return common

        if tool == "mosaic":
            r = QRect(start, end).normalized()
            common["rect"] = self.rect_to_list(r)
            return common

        if tool in ("line", "arrow"):
            common["start"] = self.point_to_list(start)
            common["end"] = self.point_to_list(end)
            common["line_style"] = self.line_style
            return common

        return common

    def add_text(self, pos: QPoint):
        text, ok = QInputDialog.getText(self, "텍스트 추가", "입력할 텍스트:")
        if not ok or not text:
            return
        item = {
            "type": "text",
            "pos": self.point_to_list(pos),
            "text": text,
            "color": self.color_string(),
            "size": max(10, self.width * 4),
            "width": int(self.width),
        }
        self.items.append(item)
        self.commit_history()
        self.render_all()
        self.changed.emit()
        self.update()

    def add_marker(self, pos: QPoint):
        radius = max(14, int(self.width) * 4)
        item = {
            "type": "marker",
            "pos": self.point_to_list(pos),
            "number": self.marker_counter,
            "radius": radius,
            "color": self.color_string(),
            "width": int(self.width),
        }
        self.marker_counter += 1
        self.items.append(item)
        self.selected_index = len(self.items) - 1
        self.commit_history()
        self.render_all()
        self.changed.emit()
        self.update()

    def bbox_item(self, item: dict) -> QRect:
        typ = item.get("type")
        width = int(item.get("width", 4))
        pad = max(8, width * (4 if typ == "highlighter" else 3))

        if typ in ("rect", "ellipse", "mosaic"):
            return self.rect_from_list(item.get("rect", [0, 0, 0, 0])).adjusted(-pad, -pad, pad, pad)

        if typ in ("line", "arrow"):
            p1 = self.point_from_list(item.get("start", [0, 0]))
            p2 = self.point_from_list(item.get("end", [0, 0]))
            return QRect(p1, p2).normalized().adjusted(-pad, -pad, pad, pad)

        if typ in ("pen", "highlighter"):
            pts = item.get("points", [])
            if not pts:
                return QRect()
            xs = [p[0] for p in pts]
            ys = [p[1] for p in pts]
            return QRect(min(xs), min(ys), max(xs) - min(xs), max(ys) - min(ys)).adjusted(-pad, -pad, pad, pad)

        if typ == "text":
            pos = self.point_from_list(item.get("pos", [0, 0]))
            size = int(item.get("size", 16))
            text = item.get("text", "")
            return QRect(pos.x(), pos.y() - size, max(40, len(text) * size), size + 12).adjusted(-pad, -pad, pad, pad)

        if typ == "marker":
            pos = self.point_from_list(item.get("pos", [0, 0]))
            radius = max(12, int(item.get("radius", 16)))
            return QRect(pos.x() - radius, pos.y() - radius, radius * 2, radius * 2).adjusted(-4, -4, 4, 4)

        return QRect()

    def hit_test(self, pos: QPoint):
        for i in range(len(self.items) - 1, -1, -1):
            if self.bbox_item(self.items[i]).contains(pos):
                return i
        return None

    def offset_item(self, item: dict, dx: int, dy: int):
        typ = item.get("type")

        if typ in ("rect", "ellipse", "mosaic"):
            r = self.rect_from_list(item.get("rect", [0, 0, 0, 0]))
            r.translate(dx, dy)
            item["rect"] = self.rect_to_list(r)

        elif typ in ("line", "arrow"):
            for key in ("start", "end"):
                p = self.point_from_list(item.get(key, [0, 0]))
                p += QPoint(dx, dy)
                item[key] = self.point_to_list(p)

        elif typ in ("pen", "highlighter"):
            item["points"] = [[x + dx, y + dy] for x, y in item.get("points", [])]

        elif typ in ("text", "marker"):
            p = self.point_from_list(item.get("pos", [0, 0]))
            p += QPoint(dx, dy)
            item["pos"] = self.point_to_list(p)

__all__ = ["CanvasItemsMixin"]
