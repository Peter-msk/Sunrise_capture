from __future__ import annotations

from .qt_compat import QRect

MIN_FIXED_HEIGHT = 20
MIN_SCROLL_HEIGHT = 100
MIN_SELECTION_WIDTH = 120
MIN_SELECTION_HEIGHT = 180
MIN_FIXED_RATIO = 0.02
MAX_FIXED_RATIO = 0.75
DEFAULT_FIXED_RATIO = 0.18

def clamp_fixed_ratio(value: float) -> float:
    try:
        ratio = float(value)
    except (TypeError, ValueError):
        ratio = DEFAULT_FIXED_RATIO
    return max(MIN_FIXED_RATIO, min(MAX_FIXED_RATIO, ratio))

def calculate_fixed_height(selection_height: int, ratio: float) -> int:
    """Return a safe fixed-region height for the current selection."""
    height = max(0, int(selection_height))
    maximum = max(0, height - MIN_SCROLL_HEIGHT)
    if maximum < MIN_FIXED_HEIGHT:
        return 0
    proposed = int(round(height * clamp_fixed_ratio(ratio)))
    return max(MIN_FIXED_HEIGHT, min(maximum, proposed))

def fit_rect_to_screen(rect: QRect, screen_rect: QRect) -> QRect:
    """Keep one capture rectangle fully inside a physical monitor geometry."""
    candidate = QRect(rect).normalized()
    bounds = QRect(screen_rect)
    width = min(max(MIN_SELECTION_WIDTH, candidate.width()), bounds.width())
    height = min(max(MIN_SELECTION_HEIGHT, candidate.height()), bounds.height())
    left = max(bounds.left(), min(candidate.left(), bounds.right() - width + 1))
    top = max(bounds.top(), min(candidate.top(), bounds.bottom() - height + 1))
    return QRect(left, top, width, height)

__all__ = [
    "MIN_FIXED_HEIGHT", "MIN_SCROLL_HEIGHT", "MIN_SELECTION_WIDTH", "MIN_SELECTION_HEIGHT",
    "MIN_FIXED_RATIO", "MAX_FIXED_RATIO", "DEFAULT_FIXED_RATIO",
    "clamp_fixed_ratio", "calculate_fixed_height", "fit_rect_to_screen",
]
