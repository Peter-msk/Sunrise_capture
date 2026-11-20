from __future__ import annotations

from PySide6.QtCore import QPoint, QRect
from PySide6.QtGui import QGuiApplication

from .flow_action_math import action_bar_bounds, select_physical_rect


def _rect_tuple(rect: QRect) -> tuple[int, int, int, int]:
    return (rect.x(), rect.y(), rect.width(), rect.height())


def select_screen_rect(global_pos: QPoint, screen_rects, fallback_rect: QRect | None = None) -> QRect:
    selected = select_physical_rect(
        (global_pos.x(), global_pos.y()),
        [_rect_tuple(QRect(rect)) for rect in screen_rects],
        _rect_tuple(fallback_rect) if fallback_rect and fallback_rect.isValid() else None,
    )
    return QRect(*selected) if selected is not None else QRect()


def available_screen_rect_for_point(global_pos: QPoint, fallback_rect: QRect | None = None) -> QRect:
    screen = QGuiApplication.screenAt(global_pos)
    if screen is not None:
        return QRect(screen.availableGeometry())
    return select_screen_rect(global_pos, [screen.availableGeometry() for screen in QGuiApplication.screens()], fallback_rect)


def action_bar_rect(screen_rect: QRect, preferred_width: int = 400, bar_height: int = 58, margin: int = 12) -> QRect:
    bounds = action_bar_bounds(_rect_tuple(screen_rect), preferred_width, bar_height, margin)
    return QRect(*bounds)


__all__ = ["select_screen_rect", "available_screen_rect_for_point", "action_bar_rect"]
