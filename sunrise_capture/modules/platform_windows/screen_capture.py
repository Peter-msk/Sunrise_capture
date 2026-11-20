from __future__ import annotations

from typing import Dict, List, Optional, Tuple

from PIL import Image
from PySide6.QtCore import QRect

from ..core.logging_service import log_error

def grab_virtual_screen() -> Tuple[Image.Image, Dict]:
    import mss
    with mss.MSS() as sct:
        monitor = dict(sct.monitors[0])
        raw = sct.grab(monitor)
        img = Image.frombytes("RGB", raw.size, raw.rgb)
        return img, monitor

def grab_monitor(index: int) -> Tuple[Image.Image, Dict]:
    import mss
    with mss.MSS() as sct:
        monitors = sct.monitors
        if index < 1 or index >= len(monitors):
            index = 0
        monitor = dict(monitors[index])
        raw = sct.grab(monitor)
        img = Image.frombytes("RGB", raw.size, raw.rgb)
        return img, monitor

def monitors() -> List[Dict]:
    import mss
    with mss.MSS() as sct:
        return [dict(m) for m in sct.monitors]

def monitor_for_rect(global_rect: QRect) -> Dict:
    """Return a physical monitor for a global rectangle, never the virtual desktop by default."""
    mons = monitors()
    if not mons:
        return {"left": 0, "top": 0, "width": max(1, global_rect.width()), "height": max(1, global_rect.height())}

    # MSS index 0 is the virtual-desktop bounding box.  It is not a physical
    # monitor and centering UI against it makes overlays jump between displays.
    physical = mons[1:] if len(mons) > 1 else mons
    cx = global_rect.x() + global_rect.width() // 2
    cy = global_rect.y() + global_rect.height() // 2

    for monitor in physical:
        if (
            monitor["left"] <= cx < monitor["left"] + monitor["width"]
            and monitor["top"] <= cy < monitor["top"] + monitor["height"]
        ):
            return monitor

    # A floating image may be partly above the top edge or in a monitor gap.
    # Prefer the physical screen with the largest visible intersection.
    def overlap_area(monitor: Dict) -> int:
        left = max(global_rect.left(), int(monitor["left"]))
        top = max(global_rect.top(), int(monitor["top"]))
        right = min(global_rect.right() + 1, int(monitor["left"]) + int(monitor["width"]))
        bottom = min(global_rect.bottom() + 1, int(monitor["top"]) + int(monitor["height"]))
        return max(0, right - left) * max(0, bottom - top)

    best = max(physical, key=overlap_area)
    if overlap_area(best) > 0:
        return best

    # If there is no overlap, choose the nearest physical monitor center.
    def center_distance_sq(monitor: Dict) -> int:
        mx = int(monitor["left"]) + int(monitor["width"]) // 2
        my = int(monitor["top"]) + int(monitor["height"]) // 2
        return (cx - mx) ** 2 + (cy - my) ** 2

    return min(physical, key=center_distance_sq)

def active_window_rect() -> Optional[Tuple[int, int, int, int]]:
    try:
        import win32gui
        hwnd = win32gui.GetForegroundWindow()
        if not hwnd or win32gui.IsIconic(hwnd):
            return None
        left, top, right, bottom = win32gui.GetWindowRect(hwnd)
        if right <= left or bottom <= top:
            return None
        return left, top, right, bottom
    except Exception as e:
        log_error(f"active_window_rect failed: {e}")
        return None

def crop_global_rect(base_img: Image.Image, monitor: Dict, rect: QRect) -> Image.Image:
    x = rect.x() - int(monitor["left"])
    y = rect.y() - int(monitor["top"])
    w = rect.width()
    h = rect.height()
    x = max(0, x)
    y = max(0, y)
    w = min(w, base_img.width - x)
    h = min(h, base_img.height - y)
    return base_img.crop((x, y, x + w, y + h))

__all__ = ["grab_virtual_screen", "grab_monitor", "monitors", "monitor_for_rect", "active_window_rect", "crop_global_rect"]
