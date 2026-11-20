from __future__ import annotations

import ctypes
import time


def move_cursor_to_scroll_center(native_region: dict[str, int], fixed_height: int) -> None:
    x = native_region["left"] + native_region["width"] // 2
    scroll_height = max(1, native_region["height"] - fixed_height)
    y = native_region["top"] + fixed_height + scroll_height // 2
    ctypes.windll.user32.SetCursorPos(int(x), int(y))
    time.sleep(0.08)


def activate_scroll_target(
    native_region: dict[str, int],
    fixed_height: int,
    previous_hwnd: int | None = None,
) -> int | None:
    """Resolve and foreground the native control below the scroll-body center."""

    class _Point(ctypes.Structure):
        _fields_ = [("x", ctypes.c_long), ("y", ctypes.c_long)]

    x = native_region["left"] + native_region["width"] // 2
    scroll_height = max(1, native_region["height"] - fixed_height)
    y = native_region["top"] + fixed_height + scroll_height // 2
    try:
        from ctypes import wintypes

        user32 = ctypes.windll.user32
        user32.WindowFromPoint.argtypes = [_Point]
        user32.WindowFromPoint.restype = wintypes.HWND
        user32.GetAncestor.argtypes = [wintypes.HWND, wintypes.UINT]
        user32.GetAncestor.restype = wintypes.HWND
        user32.SetForegroundWindow.argtypes = [wintypes.HWND]
        user32.SetForegroundWindow.restype = wintypes.BOOL

        hwnd_value = user32.WindowFromPoint(_Point(int(x), int(y)))
        hwnd = int(hwnd_value or 0)
        if not hwnd and previous_hwnd:
            hwnd = int(previous_hwnd)
        if hwnd:
            root_value = user32.GetAncestor(wintypes.HWND(hwnd), 2)
            root = int(root_value or hwnd)
            user32.SetForegroundWindow(wintypes.HWND(root))
            time.sleep(0.06)
            return hwnd
    except Exception:
        pass
    return previous_hwnd


def send_wheel_down(
    notches: int,
    *,
    target_hwnd: int | None = None,
    native_region: dict[str, int] | None = None,
    fixed_height: int = 0,
    direct_to_target: bool = False,
) -> bool:
    wheel_delta = -120 * int(notches)
    x = y = 0
    if native_region is not None:
        x = native_region["left"] + native_region["width"] // 2
        body_height = max(1, native_region["height"] - fixed_height)
        y = native_region["top"] + fixed_height + body_height // 2
        try:
            ctypes.windll.user32.SetCursorPos(int(x), int(y))
        except Exception:
            pass

    if direct_to_target and target_hwnd:
        try:
            wparam = (wheel_delta & 0xFFFF) << 16
            lparam = ((int(y) & 0xFFFF) << 16) | (int(x) & 0xFFFF)
            from ctypes import wintypes

            user32 = ctypes.windll.user32
            user32.PostMessageW.argtypes = [
                wintypes.HWND,
                wintypes.UINT,
                wintypes.WPARAM,
                wintypes.LPARAM,
            ]
            user32.PostMessageW.restype = wintypes.BOOL
            if user32.PostMessageW(
                wintypes.HWND(int(target_hwnd)),
                0x020A,
                wintypes.WPARAM(wparam),
                wintypes.LPARAM(lparam),
            ):
                return True
        except Exception:
            pass

    try:
        class _MouseInput(ctypes.Structure):
            _fields_ = [
                ("dx", ctypes.c_long),
                ("dy", ctypes.c_long),
                ("mouseData", ctypes.c_ulong),
                ("dwFlags", ctypes.c_ulong),
                ("time", ctypes.c_ulong),
                ("dwExtraInfo", ctypes.c_void_p),
            ]

        class _InputUnion(ctypes.Union):
            _fields_ = [("mi", _MouseInput)]

        class _Input(ctypes.Structure):
            _fields_ = [("type", ctypes.c_ulong), ("union", _InputUnion)]

        event = _Input(
            type=0,
            union=_InputUnion(
                mi=_MouseInput(
                    0,
                    0,
                    ctypes.c_ulong(wheel_delta & 0xFFFFFFFF).value,
                    0x0800,
                    0,
                    None,
                )
            ),
        )
        sent = ctypes.windll.user32.SendInput(1, ctypes.byref(event), ctypes.sizeof(event))
        if sent == 1:
            return True
    except Exception:
        pass

    try:
        ctypes.windll.user32.mouse_event(
            0x0800,
            0,
            0,
            ctypes.c_ulong(wheel_delta & 0xFFFFFFFF).value,
            0,
        )
        return True
    except Exception:
        return False


__all__ = ["activate_scroll_target", "move_cursor_to_scroll_center", "send_wheel_down"]
