from __future__ import annotations

import ctypes
import os
from dataclasses import dataclass


@dataclass(frozen=True)
class WindowInfo:
    hwnd: int
    title: str
    rect: tuple[int, int, int, int]


def _window_rect(user32, hwnd: int) -> tuple[int, int, int, int] | None:
    rect = ctypes.wintypes.RECT()  # type: ignore[attr-defined]
    if not user32.GetWindowRect(ctypes.c_void_p(int(hwnd)), ctypes.byref(rect)):
        return None
    width = int(rect.right - rect.left)
    height = int(rect.bottom - rect.top)
    if width < 2 or height < 2:
        return None
    return int(rect.left), int(rect.top), int(rect.right), int(rect.bottom)


def get_window_rect(hwnd: int) -> tuple[int, int, int, int] | None:
    if os.name != "nt" or not hwnd:
        return None
    try:
        import ctypes.wintypes  # noqa: F401
        user32 = ctypes.windll.user32
        handle = ctypes.c_void_p(int(hwnd))
        if not user32.IsWindow(handle) or not user32.IsWindowVisible(handle) or user32.IsIconic(handle):
            return None
        return _window_rect(user32, int(hwnd))
    except Exception:
        return None


def enumerate_visible_windows(*, own_pid: int | None = None) -> list[WindowInfo]:
    if os.name != "nt":
        return []
    try:
        import ctypes.wintypes
        user32 = ctypes.windll.user32
        own_pid = int(own_pid or os.getpid())
        result: list[WindowInfo] = []
        enum_proc_type = ctypes.WINFUNCTYPE(ctypes.c_bool, ctypes.c_void_p, ctypes.c_void_p)

        @enum_proc_type
        def enum_proc(hwnd, _lparam):
            try:
                if not user32.IsWindowVisible(hwnd) or user32.IsIconic(hwnd):
                    return True
                length = int(user32.GetWindowTextLengthW(hwnd))
                if length <= 0:
                    return True
                buffer = ctypes.create_unicode_buffer(length + 1)
                user32.GetWindowTextW(hwnd, buffer, length + 1)
                title = str(buffer.value).strip()
                if not title:
                    return True
                pid = ctypes.wintypes.DWORD()
                user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
                if int(pid.value) == own_pid:
                    return True
                rect = _window_rect(user32, int(hwnd))
                if rect is None:
                    return True
                result.append(WindowInfo(hwnd=int(hwnd), title=title, rect=rect))
            except Exception:
                pass
            return True

        user32.EnumWindows(enum_proc, 0)
        result.sort(key=lambda item: item.title.casefold())
        return result
    except Exception:
        return []


def prepare_window_for_capture(hwnd: int) -> bool:
    """Best-effort foreground promotion; only valid, visible windows are eligible."""
    if get_window_rect(hwnd) is None:
        return False
    if os.name != "nt":
        return False
    try:
        ctypes.windll.user32.SetForegroundWindow(ctypes.c_void_p(int(hwnd)))
        return True
    except Exception:
        return False


def is_window_in_foreground(hwnd: int) -> bool:
    """Avoid silently capturing another application over the requested window."""
    if get_window_rect(hwnd) is None or os.name != "nt":
        return False
    try:
        user32 = ctypes.windll.user32
        user32.GetForegroundWindow.restype = ctypes.c_void_p
        foreground = int(user32.GetForegroundWindow() or 0)
        return foreground == int(hwnd)
    except Exception:
        return False


__all__ = ["WindowInfo", "enumerate_visible_windows", "get_window_rect", "prepare_window_for_capture", "is_window_in_foreground"]
