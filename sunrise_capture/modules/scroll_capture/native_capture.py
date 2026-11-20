from __future__ import annotations

import time
from typing import Any, Iterable

from PIL import Image

from .engine import frame_difference_score
from .models import CaptureRegion, ScrollCaptureSettings


def select_native_monitor(region: CaptureRegion, monitors: Iterable[dict[str, int]]) -> dict[str, int]:
    candidates = list(monitors)[1:]
    if not candidates:
        raise RuntimeError("MSS에서 사용 가능한 모니터를 찾지 못했습니다.")

    dpr = max(0.5, region.device_pixel_ratio)
    expected_w = region.screen_width * dpr
    expected_h = region.screen_height * dpr
    expected_left = region.screen_x * dpr
    expected_top = region.screen_y * dpr
    preferred = region.screen_index

    def score(item: tuple[int, dict[str, int]]) -> float:
        index, monitor = item
        size_error = (
            abs(monitor["width"] - expected_w) / max(1.0, expected_w)
            + abs(monitor["height"] - expected_h) / max(1.0, expected_h)
        )
        coordinate_error = (
            abs(monitor["left"] - expected_left) / max(1.0, expected_w)
            + abs(monitor["top"] - expected_top) / max(1.0, expected_h)
        )
        coordinate_penalty = min(0.08, coordinate_error * 0.02)
        horizontal_side_mismatch = (monitor["left"] < 0) != (region.screen_x < 0)
        vertical_side_mismatch = (monitor["top"] < 0) != (region.screen_y < 0)
        side_penalty = 0.04 * int(horizontal_side_mismatch) + 0.03 * int(vertical_side_mismatch)
        index_penalty = 0.0 if index == preferred else 0.04
        return size_error + index_penalty + coordinate_penalty + side_penalty

    return min(enumerate(candidates), key=score)[1]


def to_native_region(region: CaptureRegion, monitors: Iterable[dict[str, int]]) -> dict[str, int]:
    monitor = select_native_monitor(region, monitors)
    scale_x = monitor["width"] / max(1, region.screen_width)
    scale_y = monitor["height"] / max(1, region.screen_height)
    left = monitor["left"] + round((region.x - region.screen_x) * scale_x)
    top = monitor["top"] + round((region.y - region.screen_y) * scale_y)
    width = max(1, round(region.width * scale_x))
    height = max(1, round(region.height * scale_y))

    left = max(monitor["left"], min(left, monitor["left"] + monitor["width"] - 1))
    top = max(monitor["top"], min(top, monitor["top"] + monitor["height"] - 1))
    width = min(width, monitor["left"] + monitor["width"] - left)
    height = min(height, monitor["top"] + monitor["height"] - top)
    if width < 32 or height < 64:
        raise RuntimeError("DPI 변환 후 캡처 영역이 너무 작습니다.")
    return {
        "left": int(left),
        "top": int(top),
        "width": int(width),
        "height": int(height),
        "scale_y_milli": int(round(scale_y * 1000)),
    }


def native_fixed_height(region: CaptureRegion, native_region: dict[str, int]) -> int:
    scale_y = native_region.get("scale_y_milli", 1000) / 1000.0
    return max(0, min(native_region["height"] - 100, round(region.fixed_height * scale_y)))


def grab_frame(sct: Any, native_region: dict[str, int]) -> Image.Image:
    monitor = {
        "left": native_region["left"],
        "top": native_region["top"],
        "width": native_region["width"],
        "height": native_region["height"],
    }
    shot = sct.grab(monitor)
    return Image.frombytes("RGB", shot.size, shot.rgb)


def wait_for_stable_frame(
    sct: Any,
    native_region: dict[str, int],
    fixed_height: int,
    settings: ScrollCaptureSettings,
    stop_event: Any,
) -> Image.Image:
    deadline = time.monotonic() + settings.settle_timeout_ms / 1000.0
    previous = grab_frame(sct, native_region)
    stable = 0
    try:
        while time.monotonic() < deadline and not stop_event.is_set():
            time.sleep(settings.settle_interval_ms / 1000.0)
            current: Image.Image | None = None
            try:
                current = grab_frame(sct, native_region)
                prev_scroll = previous.crop((0, fixed_height, previous.width, previous.height))
                curr_scroll = current.crop((0, fixed_height, current.width, current.height))
                try:
                    score = frame_difference_score(prev_scroll, curr_scroll)
                finally:
                    prev_scroll.close()
                    curr_scroll.close()
                if score <= settings.stable_score:
                    stable += 1
                    if stable >= settings.stable_rounds:
                        previous.close()
                        return current
                else:
                    stable = 0
                previous.close()
                previous = current
                current = None
            finally:
                if current is not None:
                    current.close()
        return previous
    except Exception:
        previous.close()
        raise


__all__ = [
    "grab_frame",
    "native_fixed_height",
    "select_native_monitor",
    "to_native_region",
    "wait_for_stable_frame",
]
