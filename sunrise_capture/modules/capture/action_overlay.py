from __future__ import annotations

from typing import Dict, List, Optional

from PySide6.QtCore import QPoint, QRect, Qt
from PySide6.QtWidgets import QFrame, QHBoxLayout, QPushButton, QWidget

from ..core.logging_service import log_error
from .flow_action_geometry import action_bar_rect, available_screen_rect_for_point


class ActionButton(QPushButton):
    def __init__(self, label: str, action: str, parent=None):
        super().__init__(label, parent)
        self.action_name = action
        self.setMinimumSize(118, 38)
        self.setCheckable(False)
        self.setStyleSheet(self.normal_style())

    def normal_style(self):
        return """
        QPushButton {
            color: #000000;
            background: rgba(255,244,191,246);
            border: 1px solid #999;
            border-radius: 8px;
            padding: 6px;
            font-family: '맑은 고딕';
            font-size: 10pt;
        }
        """

    def active_style(self):
        return """
        QPushButton {
            background: rgba(244,177,131,246);
            color: #000000;
            border: 2px solid #e65100;
            border-radius: 8px;
            padding: 6px;
            font-family: '맑은 고딕';
            font-size: 10pt;
            font-weight: bold;
        }
        """

    def set_active(self, active: bool):
        self.setStyleSheet(self.active_style() if active else self.normal_style())


class ActionOverlayBar(QWidget):
    """
    Drop-action bar shown while the user holds and drags a floating capture.

    The bar is anchored to a *physical Qt screen*, not the MSS virtual-desktop
    rectangle.  This keeps the three actions stable when the cursor approaches a
    monitor's top edge or moves between monitors with negative/global coordinates.
    """

    BAR_HEIGHT = 58
    BAR_DEFAULT_WIDTH = 400

    def __init__(self, monitor: Dict | None = None, parent=None):
        super().__init__(parent)
        self.setWindowFlags(Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.Tool)
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self.setAttribute(Qt.WA_ShowWithoutActivating, True)
        self.buttons: List[ActionButton] = []
        self.monitor = dict(monitor or {})
        self.screen_rect = QRect()

        self.frame = QFrame(self)
        self.frame.setStyleSheet("""
        QFrame {
            background: rgba(32,32,32,185);
            border-radius: 12px;
        }
        """)

        layout = QHBoxLayout(self.frame)
        layout.setContentsMargins(10, 8, 10, 8)
        layout.setSpacing(8)

        for label, action in [
            ("삭제", "delete"),
            ("다른이름 저장", "save_as"),
            ("지정경로 저장", "save_direct"),
        ]:
            btn = ActionButton(label, action, self.frame)
            self.buttons.append(btn)
            layout.addWidget(btn)

        if self.monitor:
            self.reposition_for_monitor(self.monitor)

    def reposition_for_screen_rect(self, screen_rect: QRect) -> None:
        """Place the bar inside exactly one physical screen's available geometry."""
        if not screen_rect.isValid() or screen_rect.isEmpty():
            return
        self.screen_rect = QRect(screen_rect)
        target = action_bar_rect(
            self.screen_rect,
            preferred_width=self.BAR_DEFAULT_WIDTH,
            bar_height=self.BAR_HEIGHT,
        )
        self.setGeometry(target)
        self.frame.setGeometry(0, 0, target.width(), target.height())

    def reposition_for_global_point(self, global_pos: QPoint, fallback_rect: QRect | None = None) -> None:
        """Anchor to the physical screen under the gesture cursor."""
        try:
            screen_rect = available_screen_rect_for_point(global_pos, fallback_rect)
            self.reposition_for_screen_rect(screen_rect)
        except Exception as exc:
            log_error(f"ActionOverlayBar cursor reposition failed: {exc}")

    def reposition_for_monitor(self, monitor: Dict) -> None:
        """Compatibility entry used for initial placement from capture monitor metadata."""
        try:
            if monitor:
                self.monitor = dict(monitor)
            mon = self.monitor or {}
            rect = QRect(
                int(mon.get("left", 0)),
                int(mon.get("top", 0)),
                max(1, int(mon.get("width", self.BAR_DEFAULT_WIDTH))),
                max(1, int(mon.get("height", self.BAR_HEIGHT + 24))),
            )
            self.reposition_for_screen_rect(rect)
        except Exception as exc:
            log_error(f"ActionOverlayBar monitor reposition failed: {exc}")

    def action_at(self, global_pos: QPoint) -> Optional[str]:
        local = self.mapFromGlobal(global_pos)
        child = self.childAt(local)
        while child is not None:
            if isinstance(child, ActionButton):
                return child.action_name
            child = child.parentWidget()
        return None

    def highlight_at(self, global_pos: QPoint) -> Optional[str]:
        action = self.action_at(global_pos)
        for btn in self.buttons:
            btn.set_active(btn.action_name == action)
        return action


__all__ = ["ActionButton", "ActionOverlayBar"]
