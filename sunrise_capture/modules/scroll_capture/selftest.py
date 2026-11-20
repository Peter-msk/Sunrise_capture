from __future__ import annotations

from PIL import Image

from .engine import ScrollStitcher, compose_fixed_and_scroll
from .models import MODULE_RELEASE_CODE, MODULE_VERSION, StitchConfig, StitchDecision

def run_scroll_capture_self_test() -> dict[str, object]:
    """Run deterministic core checks without Qt, MSS, or a Windows desktop."""
    from PIL import ImageDraw, ImageFont

    width, page_height, viewport = 480, 2600, 580
    page = Image.new("RGB", (width, page_height), "white")
    draw = ImageDraw.Draw(page)
    font = ImageFont.load_default()
    for index, y in enumerate(range(18, page_height - 30, 52), start=1):
        shade = 237 if index % 2 else 248
        draw.rectangle((8, y - 7, width - 8, y + 34), fill=(shade, shade, shade))
        draw.text((56, y + 3), f"ROW {index:03d} SUNRISE SCROLL TEST", fill="black", font=font)
        draw.line((16, y + 28, width - 20, y + 28), fill=(95, 110, 130))

    config = StitchConfig(
        minimum_confidence=0.58,
        max_output_height=8000,
        max_output_pixels=20_000_000,
        seam_search_radius=5,
    )
    offsets = [0, 340, 680, 1020, 1360, 1700, 2020]
    stitcher = ScrollStitcher(config)
    shifts: list[int] = []
    confidences: list[float] = []
    for offset in offsets:
        frame = page.crop((0, offset, width, offset + viewport))
        result = stitcher.add_frame(frame)
        if result.decision == StitchDecision.REJECTED:
            raise AssertionError(f"self-test alignment rejected: {result}")
        if result.decision == StitchDecision.APPENDED:
            shifts.append(result.shift)
            confidences.append(result.confidence)
    end = stitcher.add_frame(page.crop((0, offsets[-1], width, offsets[-1] + viewport)))
    if end.decision != StitchDecision.END:
        raise AssertionError(f"self-test end detection failed: {end}")
    output = stitcher.build()
    expected_height = viewport + offsets[-1]
    if abs(output.height - expected_height) > 30:
        raise AssertionError(f"self-test output height mismatch: {output.height} vs {expected_height}")
    fixed = Image.new("RGB", (width, 90), (24, 43, 72))
    composed = compose_fixed_and_scroll(fixed, output)
    if composed.size != (width, output.height + 90):
        raise AssertionError("self-test fixed composition failed")
    report = {
        "ok": True,
        "module_version": MODULE_VERSION,
        "release_code": MODULE_RELEASE_CODE,
        "frame_count": stitcher.frame_count,
        "detected_shifts": shifts,
        "minimum_confidence": min(confidences) if confidences else 1.0,
        "output_size": composed.size,
        "end_detected": True,
    }
    stitcher.close()
    output.close()
    composed.close()
    fixed.close()
    page.close()
    return report


__all__ = ["run_scroll_capture_self_test"]
