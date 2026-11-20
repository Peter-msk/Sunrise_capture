from __future__ import annotations

import io
from PIL import Image, ImageChops, ImageStat

def _encode_image_part(image: Image.Image) -> bytes:
    """Store an RGB part as fast PNG to reduce long-capture memory pressure."""
    buffer = io.BytesIO()
    _normalize_image(image).save(buffer, format="PNG", compress_level=2, optimize=False)
    return buffer.getvalue()

def _decode_image_part(payload: bytes) -> Image.Image:
    with Image.open(io.BytesIO(payload)) as source:
        return source.convert("RGB")

def compose_fixed_and_scroll(
    fixed: Image.Image | None,
    scroll_body: Image.Image,
) -> Image.Image:
    scroll_body = _normalize_image(scroll_body)
    if fixed is None or fixed.height <= 0:
        return scroll_body.copy()
    fixed = _normalize_image(fixed)
    if fixed.width != scroll_body.width:
        raise ValueError(
            f"fixed/scroll width mismatch: {fixed.width} != {scroll_body.width}"
        )
    result = Image.new(
        "RGB",
        (fixed.width, fixed.height + scroll_body.height),
        "white",
    )
    result.paste(fixed, (0, 0))
    result.paste(scroll_body, (0, fixed.height))
    return result

def frame_difference_score(a: Image.Image, b: Image.Image, target_width: int = 216) -> float:
    """Return a small grayscale mean-absolute-difference score.

    A score near zero means the frames are visually identical.  This is used by
    the capture worker to wait until browser smooth-scrolling has settled.
    """

    a = _normalize_image(a)
    b = _normalize_image(b)
    if a.size != b.size:
        return 255.0
    return _quick_difference(a, b, target_width)

def _normalize_image(image: Image.Image) -> Image.Image:
    if image.mode == "RGB":
        return image
    if image.mode == "RGBA":
        background = Image.new("RGB", image.size, "white")
        background.paste(image, mask=image.getchannel("A"))
        return background
    return image.convert("RGB")

def _quick_difference(a: Image.Image, b: Image.Image, target_width: int) -> float:
    width = min(target_width, a.width)
    height = max(8, int(round(a.height * width / a.width)))
    aa = a.convert("L").resize((width, height), Image.Resampling.BILINEAR)
    bb = b.convert("L").resize((width, height), Image.Resampling.BILINEAR)
    diff = ImageChops.difference(aa, bb)
    return float(ImageStat.Stat(diff).mean[0])

__all__ = ["compose_fixed_and_scroll", "frame_difference_score"]
