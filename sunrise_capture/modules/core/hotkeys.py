from __future__ import annotations

from ..._shared import MOD_ALT, MOD_CONTROL, MOD_SHIFT, MOD_WIN, VK_SNAPSHOT

def parse_hotkey(text: str):
    if not text:
        return 0, None
    normalized = (
        text.replace(" ", "")
            .replace("＋", "+")
            .replace("Ctrl", "Control")
            .replace("CTRL", "Control")
            .replace("control", "Control")
    )
    parts = [p.strip().lower() for p in normalized.split("+") if p.strip()]
    modifiers = 0
    key = None
    named_keys = {
        "printscreen": VK_SNAPSHOT,
        "prtsc": VK_SNAPSHOT,
        "snapshot": VK_SNAPSHOT,
        "esc": 0x1B,
        "escape": 0x1B,
        "tab": 0x09,
        "space": 0x20,
        "insert": 0x2D,
        "delete": 0x2E,
        "home": 0x24,
        "end": 0x23,
        "pageup": 0x21,
        "pagedown": 0x22,
        "left": 0x25,
        "up": 0x26,
        "right": 0x27,
        "down": 0x28,
    }
    for p in parts:
        if p in ("ctrl", "control"):
            modifiers |= MOD_CONTROL
        elif p == "shift":
            modifiers |= MOD_SHIFT
        elif p == "alt":
            modifiers |= MOD_ALT
        elif p in ("win", "meta", "windows"):
            modifiers |= MOD_WIN
        elif p.startswith("f") and p[1:].isdigit():
            n = int(p[1:])
            if 1 <= n <= 24:
                key = 0x70 + n - 1
        elif len(p) == 1:
            ch = p.upper()
            if "A" <= ch <= "Z" or "0" <= ch <= "9":
                key = ord(ch)
        elif p in named_keys:
            key = named_keys[p]
    return modifiers, key

__all__ = ["parse_hotkey"]
