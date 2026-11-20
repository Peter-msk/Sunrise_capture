from __future__ import annotations

"""Pure responsive layout metrics for the Sunrise Capture dashboard.

This module intentionally has no Qt imports.  The dashboard can therefore test
its density decisions on every build host, while the widgets remain responsible
only for applying the returned values.
"""

from dataclasses import dataclass


# Dashboard geometry is defined once here and consumed by both the runtime UI
# and the source self-test.  Keeping these values in a Qt-free module prevents
# stale build gates from rejecting a valid layout after responsive UI changes.
DASHBOARD_WINDOW_WIDTH = 1140
DASHBOARD_WINDOW_HEIGHT = 720
DASHBOARD_MIN_WIDTH = 1040
DASHBOARD_MIN_HEIGHT = 680
SIDEBAR_WIDTH = 224
BRAND_TITLE_MIN_WIDTH = 166

FEATURE_CARD_ROW_HEIGHT_4COL = 144
FEATURE_CARD_ROW_HEIGHT_NARROW = 158
COMPACT_CARD_GAP = 8
CAPTURE_CARD_ROW_HEIGHT = 116

# Monitor capture buttons are content-driven.  These values are bounds for one
# rendered button row rather than a fixed panel reservation.
MONITOR_BUTTON_GAP = 8
MONITOR_PANEL_HEADER_HEIGHT = 30
MONITOR_PANEL_VERTICAL_CHROME = 20
COMPACT_MONITOR_PANEL_MIN_HEIGHT = 92
COMPACT_MONITOR_PANEL_MAX_HEIGHT = 320


def compact_panel_height(row_count: int, row_height: int, gap: int = COMPACT_CARD_GAP) -> int:
    """Return the exact fixed height for a compact card grid."""

    rows = max(1, int(row_count))
    height = max(1, int(row_height))
    spacing = max(0, int(gap))
    return (height * rows) + (spacing * max(0, rows - 1))


@dataclass(frozen=True)
class CardLayoutMetrics:
    margin_h: int
    margin_v: int
    spacing: int
    icon_slot: int
    title_point_size: float
    description_point_size: float
    title_lines: int
    description_lines: int


@dataclass(frozen=True)
class MonitorButtonMetrics:
    icon_size: int
    point_size: float
    minimum_height: int


@dataclass(frozen=True)
class MonitorGridMetrics:
    columns: int
    rows: int
    exact_height: int


def resolve_card_layout(width: int, height: int, *, compact: bool) -> CardLayoutMetrics:
    """Return a balanced card profile for the actual available rectangle.

    The normal 4-column dashboard receives the largest text/icon profile.  When
    the window or DPI leaves less room, sizes step down together so neither text
    nor vector icons are clipped or disproportionately large.
    """

    width = max(0, int(width or 0))
    height = max(0, int(height or 0))

    if compact:
        # Compact action cards deliberately use a larger visual core inside a
        # shorter outer button.  Width is reduced by changing columns/wrapping
        # before text or icons are allowed to become unreadably small.
        if width >= 194 and height >= 112:
            return CardLayoutMetrics(4, 3, 1, 46, 12.0, 8.75, 2, 2)
        if width >= 164 and height >= 108:
            return CardLayoutMetrics(4, 3, 1, 42, 11.4, 8.35, 2, 2)
        return CardLayoutMetrics(3, 3, 1, 36, 10.5, 7.8, 2, 2)

    if width >= 214 and height >= 140:
        return CardLayoutMetrics(6, 5, 2, 52, 12.4, 9.0, 2, 2)
    if width >= 176 and height >= 134:
        return CardLayoutMetrics(5, 4, 2, 47, 11.7, 8.55, 2, 2)
    return CardLayoutMetrics(4, 4, 1, 40, 10.8, 8.0, 2, 2)



def resolve_monitor_grid_layout(
    width: int,
    count: int,
    *,
    row_height: int = 58,
    gap: int = MONITOR_BUTTON_GAP,
) -> MonitorGridMetrics:
    """Return an exact, content-driven monitor grid geometry."""

    available = max(1, int(width or 0))
    total = max(0, int(count or 0))
    if total <= 0:
        return MonitorGridMetrics(columns=0, rows=0, exact_height=0)
    if available >= 760:
        capacity = 4
    elif available >= 560:
        capacity = 3
    elif available >= 360:
        capacity = 2
    else:
        capacity = 1
    columns = max(1, min(total, capacity))
    rows = (total + columns - 1) // columns
    bounded_row_height = max(1, int(row_height))
    bounded_gap = max(0, int(gap))
    exact_height = (rows * bounded_row_height) + (max(0, rows - 1) * bounded_gap)
    return MonitorGridMetrics(columns=columns, rows=rows, exact_height=exact_height)

def resolve_monitor_button_layout(width: int) -> MonitorButtonMetrics:
    """Return monitor-button metrics that remain readable without overflow."""

    width = max(0, int(width or 0))
    if width >= 170:
        return MonitorButtonMetrics(icon_size=34, point_size=10.2, minimum_height=58)
    if width >= 132:
        return MonitorButtonMetrics(icon_size=30, point_size=9.6, minimum_height=56)
    return MonitorButtonMetrics(icon_size=26, point_size=8.9, minimum_height=54)


__all__ = [
    "DASHBOARD_WINDOW_WIDTH",
    "DASHBOARD_WINDOW_HEIGHT",
    "DASHBOARD_MIN_WIDTH",
    "DASHBOARD_MIN_HEIGHT",
    "SIDEBAR_WIDTH",
    "BRAND_TITLE_MIN_WIDTH",
    "FEATURE_CARD_ROW_HEIGHT_4COL",
    "FEATURE_CARD_ROW_HEIGHT_NARROW",
    "COMPACT_CARD_GAP",
    "CAPTURE_CARD_ROW_HEIGHT",
    "MONITOR_BUTTON_GAP",
    "MONITOR_PANEL_HEADER_HEIGHT",
    "MONITOR_PANEL_VERTICAL_CHROME",
    "COMPACT_MONITOR_PANEL_MIN_HEIGHT",
    "COMPACT_MONITOR_PANEL_MAX_HEIGHT",
    "compact_panel_height",
    "CardLayoutMetrics",
    "MonitorButtonMetrics",
    "MonitorGridMetrics",
    "resolve_card_layout",
    "resolve_monitor_button_layout",
    "resolve_monitor_grid_layout",
]
