from __future__ import annotations

"""Output-resolution policy shared by multi-area and scroll capture.

The selected percentage changes the final pixel dimensions only after native
screen pixels have been captured and, for scroll capture, stitched.  This keeps
capture alignment independent from output scaling and prevents repeated
resampling loss.
"""

import math

from PIL import Image

MIN_OUTPUT_RESOLUTION_PERCENT = 25
MAX_OUTPUT_RESOLUTION_PERCENT = 400
DEFAULT_OUTPUT_RESOLUTION_PERCENT = 100
MAX_SCALED_OUTPUT_PIXELS = 100_000_000


def normalize_output_resolution_percent(value: object) -> int:
    """Return a safe integer percentage for persisted/user-entered values."""
    try:
        numeric = int(value)
    except (TypeError, ValueError, OverflowError):
        numeric = DEFAULT_OUTPUT_RESOLUTION_PERCENT
    return max(MIN_OUTPUT_RESOLUTION_PERCENT, min(MAX_OUTPUT_RESOLUTION_PERCENT, numeric))


def scaled_output_size(width: int, height: int, percent: object) -> tuple[int, int]:
    """Calculate final dimensions using one consistent rounded scale."""
    source_width = max(1, int(width))
    source_height = max(1, int(height))
    scale = normalize_output_resolution_percent(percent) / 100.0
    return (
        max(1, int(round(source_width * scale))),
        max(1, int(round(source_height * scale))),
    )


def native_pixel_budget_for_scale(
    percent: object,
    *,
    final_pixel_limit: int = MAX_SCALED_OUTPUT_PIXELS,
    native_pixel_limit: int = MAX_SCALED_OUTPUT_PIXELS,
) -> int:
    """Return a pre-scale capture budget that cannot exceed the final limit."""
    scale = normalize_output_resolution_percent(percent) / 100.0
    final_limit = max(1_000_000, int(final_pixel_limit))
    native_limit = max(1_000_000, int(native_pixel_limit))
    if scale <= 1.0:
        return native_limit
    budget = int(math.floor(final_limit / (scale * scale)))
    return max(1_000_000, min(native_limit, budget))


def resize_capture_for_output(
    image: Image.Image,
    percent: object,
    *,
    max_output_pixels: int = MAX_SCALED_OUTPUT_PIXELS,
) -> Image.Image:
    """Resize once at the final output boundary using high-quality Lanczos.

    The original object is returned unchanged for 100%.  Callers therefore own
    and close only a distinct returned image when ``result is not image``.
    """
    normalized = normalize_output_resolution_percent(percent)
    target_width, target_height = scaled_output_size(image.width, image.height, normalized)
    pixel_count = target_width * target_height
    limit = max(1_000_000, int(max_output_pixels))
    if pixel_count > limit:
        raise ValueError(
            "설정한 출력 해상도로 변환하면 이미지가 너무 커집니다. "
            f"예상 크기: {target_width:,}×{target_height:,} "
            f"({pixel_count:,}픽셀), 안전 상한: {limit:,}픽셀"
        )
    if normalized == 100 or (target_width == image.width and target_height == image.height):
        return image
    return image.resize((target_width, target_height), Image.Resampling.LANCZOS)


__all__ = [
    "DEFAULT_OUTPUT_RESOLUTION_PERCENT",
    "MAX_OUTPUT_RESOLUTION_PERCENT",
    "MAX_SCALED_OUTPUT_PIXELS",
    "MIN_OUTPUT_RESOLUTION_PERCENT",
    "native_pixel_budget_for_scale",
    "normalize_output_resolution_percent",
    "resize_capture_for_output",
    "scaled_output_size",
]
