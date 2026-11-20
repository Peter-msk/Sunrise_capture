from __future__ import annotations

from PySide6.QtGui import QKeySequence
from PySide6.QtWidgets import QKeySequenceEdit


class HotkeyEditor(QKeySequenceEdit):
    def __init__(self, value: str, parent=None):
        super().__init__(parent)
        self.setKeySequence(QKeySequence(value))
        self.setClearButtonEnabled(True)
        self.setToolTip("입력칸을 클릭한 뒤 원하는 단축키 조합을 누르세요. 예: Ctrl+Shift+F6")

    def value(self) -> str:
        seq = self.keySequence()
        text = seq.toString(QKeySequence.NativeText)
        if not text:
            text = seq.toString(QKeySequence.PortableText)
        if "," in text:
            text = text.split(",", 1)[0].strip()
        return text.strip()

__all__ = ["HotkeyEditor"]
