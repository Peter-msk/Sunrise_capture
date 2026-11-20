from __future__ import annotations

from collections.abc import Iterable

RectTuple = tuple[int, int, int, int]
PointTuple = tuple[int, int]


def _valid_rect(rect: RectTuple) -> bool:
    return rect[2] > 0 and rect[3] > 0


def _contains(rect: RectTuple, point: PointTuple) -> bool:
    x, y, width, height = rect
    px, py = point
    return x <= px < x + width and y <= py < y + height


def _intersection_area(a: RectTuple, b: RectTuple) -> int:
    ax, ay, aw, ah = a
    bx, by, bw, bh = b
    left = max(ax, bx)
    top = max(ay, by)
    right = min(ax + aw, bx + bw)
    bottom = min(ay + ah, by + bh)
    return max(0, right - left) * max(0, bottom - top)


def _distance_sq_to_rect(point: PointTuple, rect: RectTuple) -> int:
    px, py = point
    x, y, width, height = rect
    right = x + width - 1
    bottom = y + height - 1
    dx = x - px if px < x else px - right if px > right else 0
    dy = y - py if py < y else py - bottom if py > bottom else 0
    return dx * dx + dy * dy


def select_physical_rect(
    point: PointTuple,
    screen_rects: Iterable[RectTuple],
    fallback_rect: RectTuple | None = None,
) -> RectTuple | None:
    """Choose one physical screen without ever synthesizing a virtual desktop rectangle."""
    rects = [tuple(map(int, rect)) for rect in screen_rects if _valid_rect(tuple(map(int, rect)))]
    if not rects:
        return fallback_rect if fallback_rect and _valid_rect(fallback_rect) else None

    for rect in rects:
        if _contains(rect, point):
            return rect

    if fallback_rect and _valid_rect(fallback_rect):
        best = max(rects, key=lambda rect: _intersection_area(rect, fallback_rect))
        if _intersection_area(best, fallback_rect) > 0:
            return best

    return min(rects, key=lambda rect: _distance_sq_to_rect(point, rect))


def action_bar_bounds(
    screen_rect: RectTuple,
    preferred_width: int = 400,
    bar_height: int = 58,
    margin: int = 12,
) -> RectTuple:
    """Return an action-bar rectangle completely contained by one physical screen."""
    x, y, screen_width, screen_height = map(int, screen_rect)
    if screen_width <= 0 or screen_height <= 0:
        return (0, 0, preferred_width, bar_height)

    usable_width = max(1, screen_width - margin * 2)
    width = min(preferred_width, usable_width)
    left = x + max(margin, (screen_width - width) // 2)
    left = min(left, x + screen_width - width)

    usable_height = max(1, screen_height - margin * 2)
    height = min(bar_height, usable_height)
    top = min(y + margin, y + screen_height - height)
    top = max(y, top)
    return (left, top, width, height)


__all__ = ["RectTuple", "PointTuple", "select_physical_rect", "action_bar_bounds"]
