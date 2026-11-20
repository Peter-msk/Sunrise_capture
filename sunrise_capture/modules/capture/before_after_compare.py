from __future__ import annotations

"""Build a report-ready comparison of the exact same screen coordinates.

This pure-Pillow module does not need the Windows desktop or a Qt event loop.
It never uploads image data and never silently resizes either source image.
"""

from collections import deque
from PIL import Image, ImageChops, ImageDraw


def compare_images(before: Image.Image, after: Image.Image, *, threshold: int = 28) -> tuple[Image.Image, dict]:
    if before.size != after.size or not before.width or not before.height:
        raise ValueError("comparison sources must have the same nonempty dimensions")
    w, h = before.size
    before_rgb = before.convert("RGB")
    after_rgb = after.convert("RGB")
    diff = ImageChops.difference(before_rgb, after_rgb)
    # The strongest-channel delta is deliberate: grayscale averaging would
    # miss saturated colour changes in an otherwise unchanged interface.
    import numpy as np
    delta = np.asarray(diff, dtype=np.uint8)
    changed = delta.max(axis=2) >= int(threshold)
    changed_pixels = int(np.count_nonzero(changed))

    step = 48
    occupied = set()
    for gy, y in enumerate(range(0, h, step)):
        for gx, x in enumerate(range(0, w, step)):
            tile = changed[y:min(h, y + step), x:min(w, x + step)]
            # One or two animated cursor pixels should not produce a highlight.
            if int(np.count_nonzero(tile)) >= max(4, int(tile.size * 0.01)):
                occupied.add((gx, gy))
    regions = []
    while occupied:
        initial = occupied.pop()
        pending = deque([initial])
        x0 = x1 = initial[0]
        y0 = y1 = initial[1]
        while pending:
            cx, cy = pending.popleft()
            x0, x1 = min(x0, cx), max(x1, cx)
            y0, y1 = min(y0, cy), max(y1, cy)
            for neighbor in ((cx - 1, cy), (cx + 1, cy), (cx, cy - 1), (cx, cy + 1)):
                if neighbor in occupied:
                    occupied.remove(neighbor)
                    pending.append(neighbor)
        regions.append((x0 * step, y0 * step, min(w - 1, (x1 + 1) * step - 1), min(h - 1, (y1 + 1) * step - 1)))

    header = 38
    margin = 12
    canvas = Image.new("RGB", (w * 2 + margin * 3, h + header + margin), "#f2f6fc")
    x_before = margin
    x_after = margin * 2 + w
    canvas.paste(before_rgb, (x_before, header))
    canvas.paste(after_rgb, (x_after, header))
    draw = ImageDraw.Draw(canvas)
    draw.text((x_before + 4, 12), "BEFORE", fill="#17243b")
    draw.text((x_after + 4, 12), "AFTER / CHANGES", fill="#17243b")
    for x0, y0, x1, y1 in regions:
        draw.rectangle((x_after + x0, header + y0, x_after + x1, header + y1), outline="#ed2536", width=3)
    ratio = round(100 * changed_pixels / (w * h), 2)
    return canvas, {"changed_pixels": changed_pixels, "changed_percent": ratio, "change_regions": len(regions), "source_size": [w, h], "threshold": int(threshold)}


__all__ = ["compare_images"]
