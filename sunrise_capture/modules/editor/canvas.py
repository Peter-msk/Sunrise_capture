from __future__ import annotations

from PySide6.QtCore import QPoint, QSize, Signal
from PySide6.QtGui import QColor, QImage, QPixmap
from PySide6.QtWidgets import QWidget

from .canvas_history import CanvasHistoryMixin
from .canvas_input import CanvasInputMixin
from .canvas_items import CanvasItemsMixin
from .canvas_rendering import CanvasRenderingMixin
from .history import SnapshotHistory

class AnnotationCanvas(CanvasHistoryMixin, CanvasRenderingMixin, CanvasItemsMixin, CanvasInputMixin, QWidget):
    """
    객체 기반 편집 캔버스.

    현재 편집 캔버스는 되돌리기/다시 실행, 객체 기반 도형·텍스트·모자이크,
    선택/이동을 지원합니다.
    """
    changed = Signal()
    zoom_changed = Signal(float)

    MIN_ZOOM = 0.05
    MAX_ZOOM = 4.0
    ZOOM_STEP = 0.1

    def __init__(
        self,
        pixmap: QPixmap,
        initial_color: str = "#ff0000",
        initial_width: int = 4,
        initial_highlighter_transparency: int = 72,
    ):
        super().__init__()
        self.base = pixmap.toImage().convertToFormat(QImage.Format_ARGB32)
        self.working = self.base.copy()
        self.zoom_factor = 1.0

        self.items = []
        self._history = SnapshotHistory(limit=80)
        self.marker_counter = 1

        self.tool = "select"
        initial_qcolor = QColor(str(initial_color or "#ff0000"))
        self.pen_color = initial_qcolor if initial_qcolor.isValid() else QColor("#ff0000")
        self.highlighter_color = QColor("#fff200")
        try:
            self.highlighter_transparency = max(0, min(100, int(initial_highlighter_transparency)))
        except (TypeError, ValueError):
            self.highlighter_transparency = 72
        self.line_style = "solid"
        self.color = QColor(self.pen_color)
        try:
            self.width = max(1, min(100, int(initial_width)))
        except Exception:
            self.width = 4

        self.start = QPoint()
        self.last = QPoint()
        self.drawing = False
        self.preview_item = None
        self.current_points = []
        self._render_pending = False

        self.selected_index = None
        self.moving = False
        self.moved = False
        self.move_last = QPoint()
        self.move_original = None

        self.setMouseTracking(True)
        self.set_zoom(self.zoom_factor)
        self.commit_history()

    def set_zoom(self, zoom: float):
        """표시 배율만 변경하고 편집·저장 좌표계는 원본 픽셀로 유지합니다."""
        try:
            value = float(zoom)
        except (TypeError, ValueError):
            value = self.zoom_factor

        value = max(self.MIN_ZOOM, min(self.MAX_ZOOM, value))
        self.zoom_factor = value
        display_size = QSize(
            max(1, int(round(self.base.width() * value))),
            max(1, int(round(self.base.height() * value))),
        )
        self.setFixedSize(display_size)
        self.zoom_changed.emit(self.zoom_factor)
        self.update()

    def zoom_in(self):
        self.set_zoom(self.zoom_factor + self.ZOOM_STEP)

    def zoom_out(self):
        self.set_zoom(self.zoom_factor - self.ZOOM_STEP)

    def reset_zoom(self):
        self.set_zoom(1.0)

    def fit_to_view(self, viewport_size, margin: int = 24):
        """주어진 뷰포트 안에 원본 전체가 들어오도록 배율을 계산합니다."""
        width = max(1, int(getattr(viewport_size, "width", lambda: 1)()))
        height = max(1, int(getattr(viewport_size, "height", lambda: 1)()))
        available_width = max(1, width - max(0, int(margin)))
        available_height = max(1, height - max(0, int(margin)))
        fit = min(
            available_width / max(1, self.base.width()),
            available_height / max(1, self.base.height()),
            1.0,
        )
        self.set_zoom(fit)
        return self.zoom_factor

    def image_point(self, display_point: QPoint) -> QPoint:
        """화면(배율 적용) 좌표를 원본 이미지 좌표로 변환합니다."""
        factor = max(self.MIN_ZOOM, float(self.zoom_factor))
        max_x = max(0, self.base.width() - 1)
        max_y = max(0, self.base.height() - 1)
        x = max(0, min(max_x, int(display_point.x() / factor)))
        y = max(0, min(max_y, int(display_point.y() / factor)))
        return QPoint(x, y)

__all__ = ["AnnotationCanvas"]
