from __future__ import annotations

"""Scroll-selection public API."""

from .geometry import (
    DEFAULT_FIXED_RATIO, MAX_FIXED_RATIO, MIN_FIXED_HEIGHT, MIN_FIXED_RATIO, MIN_SCROLL_HEIGHT,
    calculate_fixed_height, clamp_fixed_ratio, fit_rect_to_screen,
)
from .toolbar import ScrollCaptureToolbar
from .live_selector import ScrollAreaSelector

__all__ = [
    "DEFAULT_FIXED_RATIO", "MAX_FIXED_RATIO", "MIN_FIXED_HEIGHT", "MIN_FIXED_RATIO",
    "MIN_SCROLL_HEIGHT", "ScrollAreaSelector", "ScrollCaptureToolbar",
    "calculate_fixed_height", "clamp_fixed_ratio", "fit_rect_to_screen",
]
