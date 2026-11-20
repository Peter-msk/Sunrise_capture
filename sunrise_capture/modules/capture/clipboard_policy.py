from __future__ import annotations

"""Memory-safe automatic clipboard policy for full-resolution captures."""

from PIL import Image

AUTO_CLIPBOARD_PIXEL_LIMIT = 50_000_000
CLIPBOARD_WARNING_PIXEL_THRESHOLD = 24_000_000


def pixel_count(image: Image.Image) -> int:
    return max(0, int(image.width)) * max(0, int(image.height))


def should_auto_copy_capture(image: Image.Image) -> bool:
    return pixel_count(image) <= AUTO_CLIPBOARD_PIXEL_LIMIT


def clipboard_policy_message(image: Image.Image) -> str:
    pixels = pixel_count(image)
    if pixels > AUTO_CLIPBOARD_PIXEL_LIMIT:
        return (
            "초대형 캡처는 메모리 급증을 막기 위해 자동 클립보드 복사를 생략했습니다. "
            "최근 항목의 복사 버튼을 누르면 원본 크기로 복사할 수 있습니다."
        )
    if pixels >= CLIPBOARD_WARNING_PIXEL_THRESHOLD:
        return "대형 캡처를 원본 크기로 클립보드에 복사했습니다."
    return ""


__all__ = [
    "AUTO_CLIPBOARD_PIXEL_LIMIT",
    "CLIPBOARD_WARNING_PIXEL_THRESHOLD",
    "clipboard_policy_message",
    "pixel_count",
    "should_auto_copy_capture",
]
