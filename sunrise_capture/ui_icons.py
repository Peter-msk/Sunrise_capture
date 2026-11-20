from __future__ import annotations

"""Unified vector icon set used by the Sunrise Capture dashboard.

The dashboard icons are painted at runtime instead of relying on emoji or
platform fonts.  Every icon follows the same 24x24 optical grid, safe margin,
stroke weight and round-cap/round-join rules so the set stays visually balanced
from compact cards through high-DPI Windows displays.
"""

from PySide6.QtCore import Qt, QPointF, QRectF
from PySide6.QtGui import QColor, QBrush, QIcon, QPainter, QPen, QPixmap, QPolygonF
from PySide6.QtWidgets import QLabel, QSizePolicy


_ICON_GRID = 24.0
_STROKE_MAIN = 1.28
_STROKE_DETAIL = 1.02


def _pen(color: QColor, width: float = _STROKE_MAIN, style=Qt.SolidLine) -> QPen:
    pen = QPen(color)
    pen.setWidthF(width)
    pen.setStyle(style)
    pen.setCapStyle(Qt.RoundCap)
    pen.setJoinStyle(Qt.RoundJoin)
    return pen


def _detail_pen(color: QColor) -> QPen:
    return _pen(color, _STROKE_DETAIL)


def _draw_arrow_head(painter: QPainter, tip: QPointF, direction: QPointF, size: float = 2.35) -> None:
    """Draw a compact open arrow head.

    ``direction`` points from the tip towards the shaft.
    """

    length = max(0.001, (direction.x() ** 2 + direction.y() ** 2) ** 0.5)
    ux, uy = direction.x() / length, direction.y() / length
    px, py = -uy, ux
    p1 = QPointF(tip.x() + ux * size + px * size * 0.58, tip.y() + uy * size + py * size * 0.58)
    p2 = QPointF(tip.x() + ux * size - px * size * 0.58, tip.y() + uy * size - py * size * 0.58)
    painter.drawLine(tip, p1)
    painter.drawLine(tip, p2)


def _draw_corner_frame(painter: QPainter, rect: QRectF, arm: float = 4.2) -> None:
    """Draw four capture/crop corners without a heavy enclosing rectangle."""

    l, t, r, b = rect.left(), rect.top(), rect.right(), rect.bottom()
    painter.drawLine(QPointF(l, t + arm), QPointF(l, t))
    painter.drawLine(QPointF(l, t), QPointF(l + arm, t))
    painter.drawLine(QPointF(r - arm, t), QPointF(r, t))
    painter.drawLine(QPointF(r, t), QPointF(r, t + arm))
    painter.drawLine(QPointF(l, b - arm), QPointF(l, b))
    painter.drawLine(QPointF(l, b), QPointF(l + arm, b))
    painter.drawLine(QPointF(r - arm, b), QPointF(r, b))
    painter.drawLine(QPointF(r, b), QPointF(r, b - arm))


def _draw_monitor(painter: QPainter, c: QColor, rect: QRectF = QRectF(3.5, 4.2, 17, 12.5)) -> None:
    painter.setPen(_pen(c))
    painter.setBrush(Qt.NoBrush)
    painter.drawRoundedRect(rect, 1.55, 1.55)
    cx = rect.center().x()
    bottom = rect.bottom()
    painter.drawLine(QPointF(cx, bottom), QPointF(cx, 19.6))
    painter.drawLine(QPointF(cx - 3.6, 19.6), QPointF(cx + 3.6, 19.6))


def _draw_document(painter: QPainter, c: QColor, rect: QRectF = QRectF(5.0, 2.7, 14.0, 18.6)) -> None:
    painter.setPen(_pen(c))
    painter.setBrush(Qt.NoBrush)
    painter.drawRoundedRect(rect, 1.3, 1.3)
    fold_x = rect.right() - 5.0
    fold_y = rect.top() + 5.0
    painter.drawLine(QPointF(fold_x, rect.top()), QPointF(fold_x, fold_y))
    painter.drawLine(QPointF(fold_x, fold_y), QPointF(rect.right(), fold_y))


def feature_icon_name(title: str, fallback: str = "capture") -> str:
    mapping = {
        "공지사항": "megaphone",
        "홈": "home",
        "캡처": "camera",
        "최근 항목": "clock",
        "설정/문의": "settings",
        "영역 캡처": "capture_area",
        "영역 지정 후 캡처": "repeat_capture",
        "JPG 바로 저장": "jpg",
        "다중 영역 캡처": "multi_capture",
        "영역 녹화": "record",
        "스크롤 캡처": "scroll_capture",
        "전체 화면 캡처": "full_screen",
        "활성 창 캡처": "active_window",
        "전후 화면 비교": "multi_capture",
        "설정/백업": "settings_backup",
        "업데이트": "update",
        "설명서": "manual",
        "상태초기화": "reset",
        "로그 기록": "log",
        "진단 정보": "diagnostic",
        "문의": "mail",
        "제출 방법": "submit",
    }
    return mapping.get(str(title or "").strip(), fallback)


def make_ui_pixmap(
    name: str,
    size: int = 24,
    color: str = "#1768e8",
    device_pixel_ratio: float = 1.0,
) -> QPixmap:
    size = max(12, int(size))
    dpr = max(1.0, min(4.0, float(device_pixel_ratio or 1.0)))
    physical_size = max(size, int(round(size * dpr)))
    pixmap = QPixmap(physical_size, physical_size)
    pixmap.setDevicePixelRatio(dpr)
    pixmap.fill(Qt.transparent)

    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.Antialiasing, True)
    painter.setRenderHint(QPainter.TextAntialiasing, True)
    painter.scale(size / _ICON_GRID, size / _ICON_GRID)

    c = QColor(color)
    painter.setPen(_pen(c))
    painter.setBrush(Qt.NoBrush)

    name = str(name or "capture").strip().lower()

    if name == "megaphone":
        painter.drawPolygon(QPolygonF([QPointF(4.2, 9.6), QPointF(13.2, 6.2), QPointF(13.2, 17.8), QPointF(4.2, 14.4)]))
        painter.drawRoundedRect(QRectF(2.7, 10.1, 2.8, 3.8), 0.8, 0.8)
        painter.drawLine(QPointF(7.2, 14.8), QPointF(8.8, 18.8))
        painter.drawLine(QPointF(8.8, 18.8), QPointF(11.3, 18.8))
        painter.setPen(_detail_pen(c))
        painter.drawArc(QRectF(14.0, 7.5, 5.2, 9.0), -55 * 16, 110 * 16)
        painter.drawArc(QRectF(14.2, 5.0, 8.1, 14.0), -50 * 16, 100 * 16)

    elif name == "home":
        painter.drawPolyline(QPolygonF([QPointF(4.0, 11.2), QPointF(12.0, 4.7), QPointF(20.0, 11.2)]))
        painter.drawRoundedRect(QRectF(6.2, 10.2, 11.6, 9.4), 1.15, 1.15)
        painter.setPen(_detail_pen(c))
        painter.drawRoundedRect(QRectF(10.1, 14.0, 3.8, 5.6), 0.7, 0.7)

    elif name == "camera":
        painter.drawRoundedRect(QRectF(3.2, 8.1, 17.6, 10.8), 1.8, 1.8)
        painter.drawRoundedRect(QRectF(7.2, 5.7, 5.6, 2.9), 0.75, 0.75)
        painter.drawEllipse(QRectF(8.7, 10.3, 6.6, 6.6))
        painter.setBrush(QBrush(c))
        painter.setPen(Qt.NoPen)
        painter.drawEllipse(QRectF(17.3, 10.3, 1.35, 1.35))

    elif name == "clock":
        painter.drawEllipse(QRectF(3.8, 3.8, 16.4, 16.4))
        painter.drawLine(QPointF(12.0, 7.2), QPointF(12.0, 12.1))
        painter.drawLine(QPointF(12.0, 12.1), QPointF(15.9, 14.3))

    elif name == "settings":
        painter.drawEllipse(QRectF(8.1, 8.1, 7.8, 7.8))
        painter.drawEllipse(QRectF(10.7, 10.7, 2.6, 2.6))
        for dx, dy in ((0, -1), (0.7, -0.7), (1, 0), (0.7, 0.7), (0, 1), (-0.7, 0.7), (-1, 0), (-0.7, -0.7)):
            x1, y1 = 12 + dx * 5.0, 12 + dy * 5.0
            x2, y2 = 12 + dx * 7.0, 12 + dy * 7.0
            painter.drawLine(QPointF(x1, y1), QPointF(x2, y2))

    elif name == "capture_area":
        _draw_corner_frame(painter, QRectF(3.0, 3.0, 18.0, 18.0), 4.8)
        painter.setPen(_detail_pen(c))
        painter.drawRoundedRect(QRectF(7.4, 8.8, 9.2, 6.9), 1.2, 1.2)
        painter.drawRoundedRect(QRectF(9.3, 7.5, 3.4, 1.6), 0.5, 0.5)
        painter.drawEllipse(QRectF(10.25, 10.35, 3.5, 3.5))

    elif name == "repeat_capture":
        painter.setPen(_pen(c))
        _draw_corner_frame(painter, QRectF(3.1, 3.2, 15.0, 15.0), 4.3)
        painter.drawArc(QRectF(8.0, 8.0, 12.7, 12.7), 30 * 16, 238 * 16)
        _draw_arrow_head(painter, QPointF(19.0, 9.2), QPointF(-1.0, 0.14), 2.35)

    elif name == "jpg":
        # File/image metaphor only.  The card title already says JPG, so text is
        # intentionally omitted to avoid glyph clipping and visual collisions.
        _draw_document(painter, c)
        painter.setPen(_detail_pen(c))
        painter.drawEllipse(QRectF(8.0, 9.0, 2.0, 2.0))
        painter.drawPolyline(QPolygonF([
            QPointF(7.1, 16.8), QPointF(10.2, 13.5), QPointF(12.4, 15.4),
            QPointF(14.6, 12.8), QPointF(17.0, 16.8),
        ]))
        painter.drawLine(QPointF(7.1, 17.2), QPointF(17.0, 17.2))

    elif name == "multi_capture":
        # Four light tiles with a common selection frame read more clearly than
        # four equally heavy boxes at card scale.
        painter.setPen(_detail_pen(c))
        for x, y in ((5.0, 5.0), (12.5, 5.0), (5.0, 12.5), (12.5, 12.5)):
            painter.drawRoundedRect(QRectF(x, y, 6.5, 6.5), 1.05, 1.05)
        painter.setPen(_pen(c))
        _draw_corner_frame(painter, QRectF(3.0, 3.0, 18.0, 18.0), 3.4)

    elif name == "record":
        # Clean record mark: capture frame + record dot.  No embedded "REC"
        # text, because small text clipped at high DPI and fought the card title.
        _draw_corner_frame(painter, QRectF(3.0, 4.0, 18.0, 16.0), 4.4)
        painter.setPen(Qt.NoPen)
        painter.setBrush(QBrush(c))
        painter.drawEllipse(QRectF(8.2, 8.2, 7.6, 7.6))

    elif name == "scroll_capture":
        _draw_monitor(painter, c, QRectF(3.0, 5.1, 13.0, 10.6))
        painter.setPen(_pen(c))
        painter.drawLine(QPointF(20.0, 6.1), QPointF(20.0, 17.9))
        _draw_arrow_head(painter, QPointF(20.0, 4.2), QPointF(0.0, 1.0), 2.25)
        _draw_arrow_head(painter, QPointF(20.0, 19.8), QPointF(0.0, -1.0), 2.25)

    elif name in {"full_screen", "monitor"}:
        _draw_monitor(painter, c)
        if name == "full_screen":
            painter.setPen(_detail_pen(c))
            _draw_corner_frame(painter, QRectF(6.2, 6.3, 11.6, 7.9), 2.0)

    elif name == "active_window":
        painter.drawRoundedRect(QRectF(3.8, 4.4, 16.4, 15.2), 1.45, 1.45)
        painter.drawLine(QPointF(3.8, 8.1), QPointF(20.2, 8.1))
        painter.setPen(Qt.NoPen)
        painter.setBrush(QBrush(c))
        for x in (6.0, 8.4, 10.8):
            painter.drawEllipse(QRectF(x, 6.0, 1.0, 1.0))
        painter.setBrush(Qt.NoBrush)
        painter.setPen(_detail_pen(c))
        painter.drawRoundedRect(QRectF(7.0, 10.4, 10.0, 6.1), 0.9, 0.9)

    elif name == "settings_backup":
        _draw_document(painter, c, QRectF(4.6, 3.0, 14.8, 18.0))
        painter.setPen(_detail_pen(c))
        painter.drawArc(QRectF(8.0, 10.0, 8.0, 8.0), 35 * 16, 250 * 16)
        _draw_arrow_head(painter, QPointF(15.1, 11.0), QPointF(-1.0, 0.15), 1.9)

    elif name == "update":
        painter.drawArc(QRectF(4.2, 4.2, 15.6, 15.6), 42 * 16, 282 * 16)
        _draw_arrow_head(painter, QPointF(18.2, 6.4), QPointF(-0.9, 0.1), 2.35)
        painter.drawLine(QPointF(12.0, 8.2), QPointF(12.0, 15.5))
        _draw_arrow_head(painter, QPointF(12.0, 16.4), QPointF(0.0, -1.0), 2.2)

    elif name == "manual":
        painter.drawRoundedRect(QRectF(3.5, 4.0, 7.7, 15.7), 0.9, 0.9)
        painter.drawRoundedRect(QRectF(12.8, 4.0, 7.7, 15.7), 0.9, 0.9)
        painter.drawLine(QPointF(12.0, 4.7), QPointF(12.0, 20.0))
        painter.setPen(_detail_pen(c))
        painter.drawLine(QPointF(5.7, 8.0), QPointF(9.0, 8.0))
        painter.drawLine(QPointF(15.0, 8.0), QPointF(18.3, 8.0))

    elif name == "reset":
        painter.drawArc(QRectF(4.2, 4.2, 15.6, 15.6), 25 * 16, 296 * 16)
        _draw_arrow_head(painter, QPointF(18.3, 6.2), QPointF(-1.0, 0.05), 2.35)
        painter.drawLine(QPointF(12.0, 8.0), QPointF(12.0, 12.8))
        painter.drawLine(QPointF(12.0, 12.8), QPointF(15.4, 12.8))

    elif name == "log":
        _draw_document(painter, c, QRectF(5.0, 2.7, 14.0, 18.6))
        painter.setPen(_detail_pen(c))
        for y in (10.8, 14.2, 17.6):
            painter.drawLine(QPointF(7.5, y), QPointF(16.5, y))

    elif name == "diagnostic":
        _draw_monitor(painter, c, QRectF(2.8, 4.3, 18.4, 12.6))
        painter.setPen(_detail_pen(c))
        painter.drawPolyline(QPolygonF([
            QPointF(5.1, 11.3), QPointF(8.1, 11.3), QPointF(9.5, 8.7),
            QPointF(11.8, 14.3), QPointF(13.8, 10.5), QPointF(18.8, 10.5),
        ]))

    elif name == "mail":
        painter.drawRoundedRect(QRectF(3.2, 5.5, 17.6, 13.2), 1.45, 1.45)
        painter.drawPolyline(QPolygonF([QPointF(4.2, 7.0), QPointF(12.0, 12.8), QPointF(19.8, 7.0)]))

    elif name == "submit":
        painter.drawPolygon(QPolygonF([
            QPointF(3.2, 10.8), QPointF(20.7, 4.3), QPointF(15.0, 19.8),
            QPointF(11.7, 14.0), QPointF(3.2, 10.8),
        ]))
        painter.setPen(_detail_pen(c))
        painter.drawLine(QPointF(11.7, 14.0), QPointF(18.3, 7.0))

    else:
        _draw_corner_frame(painter, QRectF(3.0, 3.0, 18.0, 18.0), 4.6)
        painter.drawEllipse(QRectF(8.5, 8.5, 7.0, 7.0))

    painter.end()
    return pixmap


def make_ui_icon(name: str, color: str = "#ffffff", size: int = 24) -> QIcon:
    # Include both 1x and 2x rasterizations. QIcon selects the appropriate
    # device-pixel-ratio representation when a window moves between monitors.
    icon = QIcon()
    icon.addPixmap(make_ui_pixmap(name, size=size, color=color, device_pixel_ratio=1.0))
    icon.addPixmap(make_ui_pixmap(name, size=size, color=color, device_pixel_ratio=2.0))
    return icon


class FeatureIconLabel(QLabel):
    """Transparent, auto-fitting icon surface for cards and footer tips."""

    def __init__(self, feature: str, color: str = "#1768e8", parent=None):
        super().__init__(parent)
        self._feature = feature
        self._color = color
        self.setAlignment(Qt.AlignCenter)
        self.setScaledContents(False)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)

    def set_feature(self, feature: str, color: str | None = None) -> None:
        self._feature = feature
        if color is not None:
            self._color = color
        self._refresh_pixmap()

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self._refresh_pixmap()

    def showEvent(self, event):
        super().showEvent(event)
        self._refresh_pixmap()

    def _refresh_pixmap(self) -> None:
        # Optical padding is intentionally larger than the widget padding.
        # This prevents the vector from looking oversized inside compact cards.
        side = max(12, min(max(12, self.width()), max(12, self.height())) - 10)
        name = feature_icon_name(self._feature, self._feature)
        try:
            dpr = max(1.0, float(self.devicePixelRatioF()))
        except Exception:
            dpr = 1.0
        self.setPixmap(make_ui_pixmap(name, side, self._color, device_pixel_ratio=dpr))


__all__ = [
    "feature_icon_name",
    "make_ui_pixmap",
    "make_ui_icon",
    "FeatureIconLabel",
]
