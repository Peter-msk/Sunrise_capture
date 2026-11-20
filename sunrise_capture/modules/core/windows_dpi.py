from __future__ import annotations

import ctypes
import os


def set_process_dpi_awareness() -> None:
    """Configure Windows process DPI awareness before any QApplication exists."""
    if os.name != "nt":
        return
    try:
        user32 = ctypes.windll.user32
        user32.SetProcessDpiAwarenessContext(ctypes.c_void_p(-4))
        return
    except Exception:
        pass
    try:
        ctypes.windll.shcore.SetProcessDpiAwareness(2)
    except Exception:
        pass


__all__ = ["set_process_dpi_awareness"]
