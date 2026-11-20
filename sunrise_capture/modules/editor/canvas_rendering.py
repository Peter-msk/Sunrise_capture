from __future__ import annotations

import math
from PIL import Image
from PySide6.QtCore import QPoint, QPointF, QRect, QTimer, Qt
from PySide6.QtGui import QColor, QFont, QImage, QPainter, QPainterPath, QPen

from ...core import pil_to_qimage, qimage_to_pil


class CanvasRenderingMixin:
    def request_render(self, *, immediate: bool = False) -> None:
        """Merge high-frequency move events into a single full canvas render."""
        if immediate:
            self._render_pending = False
            self.render_all()
            self.update()
            return
        if self._render_pending:
            return
        self._render_pending = True
        QTimer.singleShot(0, self._flush_requested_render)

    def _flush_requested_render(self) -> None:
        if not self._render_pending:
            return
        self._render_pending = False
        self.render_all()
        self.update()

    def render_all(self):
        img = self.base.copy()
        for item in self.items:
            img = self.render_item(img, item)
        self.working = img

    def render_item(self, image: QImage, item: dict) -> QImage:
        if item.get("type") == "mosaic":
            return self.render_mosaic(image, item)

        painter = QPainter(image)
        painter.setRenderHint(QPainter.Antialiasing, True)
        typ = item.get("type")
        color = QColor(item.get("color", "#ff0000"))
        width = int(item.get("width", 4))
        line_style = Qt.DashLine if item.get("line_style", "solid") == "dashed" else Qt.SolidLine

        if typ == "highlighter":
            try:
                transparency = max(0, min(100, int(item.get("transparency", 72))))
            except (TypeError, ValueError):
                transparency = 72
            color.setAlpha(round(255 * (100 - transparency) / 100))
            marker_width = max(10, width * 4)
            pen = QPen(color, marker_width, Qt.SolidLine, Qt.FlatCap, Qt.BevelJoin)
        else:
            pen = QPen(color, width, line_style, Qt.RoundCap, Qt.RoundJoin)

        painter.setPen(pen)
        painter.setBrush(Qt.NoBrush)

        if typ in ("pen", "highlighter"):
            pts = [QPoint(x, y) for x, y in item.get("points", [])]
            if len(pts) >= 2:
                path = QPainterPath(QPointF(pts[0]))
                for point in pts[1:]:
                    path.lineTo(QPointF(point))
                painter.drawPath(path)

        elif typ == "rect":
            painter.drawRect(self.rect_from_list(item.get("rect", [0, 0, 0, 0])))

        elif typ == "ellipse":
            painter.drawEllipse(self.rect_from_list(item.get("rect", [0, 0, 0, 0])))

        elif typ == "line":
            painter.drawLine(self.point_from_list(item.get("start", [0, 0])), self.point_from_list(item.get("end", [0, 0])))

        elif typ == "arrow":
            start = self.point_from_list(item.get("start", [0, 0]))
            end = self.point_from_list(item.get("end", [0, 0]))
            painter.drawLine(start, end)
            # 점선 화살표도 화살촉은 끊기지 않도록 실선으로 표시합니다.
            painter.setPen(QPen(color, width, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
            self.draw_arrow_head(painter, start, end, width)

        elif typ == "text":
            painter.setPen(QPen(color))
            font = QFont("맑은 고딕", int(item.get("size", 16)))
            painter.setFont(font)
            painter.drawText(self.point_from_list(item.get("pos", [0, 0])), item.get("text", ""))

        elif typ == "marker":
            center = self.point_from_list(item.get("pos", [0, 0]))
            radius = max(12, int(item.get("radius", max(12, width * 4))))
            painter.setPen(QPen(QColor("#ffffff"), max(1, radius // 10)))
            painter.setBrush(color)
            painter.drawEllipse(center, radius, radius)
            painter.setPen(QColor("#ffffff"))
            font = QFont("맑은 고딕", max(10, int(radius * 0.85)), QFont.Bold)
            painter.setFont(font)
            painter.drawText(QRect(center.x() - radius, center.y() - radius, radius * 2, radius * 2), Qt.AlignCenter, str(item.get("number", 1)))

        painter.end()
        return image

    def render_mosaic(self, image: QImage, item: dict) -> QImage:
        rect = self.rect_from_list(item.get("rect", [0, 0, 0, 0])).normalized()
        rect = rect.intersected(QRect(0, 0, image.width(), image.height()))
        if rect.width() < 4 or rect.height() < 4:
            return image

        img = qimage_to_pil(image)
        try:
            box = (rect.x(), rect.y(), rect.x() + rect.width(), rect.y() + rect.height())
            region = img.crop(box)
            try:
                small_w = max(1, rect.width() // 16)
                small_h = max(1, rect.height() // 16)
                mosaic = region.resize((small_w, small_h), Image.Resampling.BILINEAR)
                mosaic = mosaic.resize((rect.width(), rect.height()), Image.Resampling.NEAREST)
                img.paste(mosaic, box)
                mosaic.close()
            finally:
                region.close()
            return pil_to_qimage(img)
        finally:
            img.close()

    def point_from_list(self, values):
        return QPoint(int(values[0]), int(values[1]))

    def rect_from_list(self, values):
        return QRect(int(values[0]), int(values[1]), int(values[2]), int(values[3])).normalized()

    def rect_to_list(self, rect: QRect):
        r = rect.normalized()
        return [r.x(), r.y(), r.width(), r.height()]

    def point_to_list(self, point: QPoint):
        return [point.x(), point.y()]

    def draw_arrow_head(self, painter: QPainter, start: QPoint, end: QPoint, width: int):
        angle = math.atan2(end.y() - start.y(), end.x() - start.x())
        length = max(12, width * 4)
        a1 = angle + math.pi * 0.82
        a2 = angle - math.pi * 0.82
        p1 = QPoint(int(end.x() + math.cos(a1) * length), int(end.y() + math.sin(a1) * length))
        p2 = QPoint(int(end.x() + math.cos(a2) * length), int(end.y() + math.sin(a2) * length))
        painter.drawLine(end, p1)
        painter.drawLine(end, p2)

    def constrained_rect(self, start: QPoint, end: QPoint) -> QRect:
        """
        Shift를 누른 상태에서 사각형/원 도구를 사용할 때
        정사각형 또는 정원을 만들기 위한 보정 사각형입니다.
        """
        dx = end.x() - start.x()
        dy = end.y() - start.y()
        side = min(abs(dx), abs(dy))
        if side <= 0:
            return QRect(start, end).normalized()

        x2 = start.x() + (side if dx >= 0 else -side)
        y2 = start.y() + (side if dy >= 0 else -side)
        return QRect(start, QPoint(x2, y2)).normalized()

__all__ = ["CanvasRenderingMixin"]
