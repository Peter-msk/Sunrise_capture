from __future__ import annotations

import traceback
from PySide6.QtCore import Qt
from PySide6.QtGui import QFont, QFontMetrics
from PySide6.QtWidgets import QFrame, QLabel, QSizePolicy, QVBoxLayout
from ...core import log_error
from ...ui_icons import FeatureIconLabel
from .layout_metrics import resolve_card_layout


class ClickableCard(QFrame):
    """Responsive dashboard action card.

    Card density is derived from the actual widget rectangle instead of one
    hard-coded font/icon size.  The normal dashboard therefore uses larger text
    and vector icons, while narrow or high-DPI layouts step down as a unit so
    labels never clip and icons never dominate the available area.
    """

    def __init__(self, title: str, desc: str, icon_text: str, icon_color: str, slot, parent=None, compact: bool = False):
        super().__init__(parent)
        self._slot = slot
        self._card_title = title
        self._card_desc = desc
        self._compact_card = bool(compact)
        self.setObjectName("ActionCardFrame")
        # This is a local component contract.  Dashboard themes do not own the
        # card geometry or state colours, so card tuning cannot leak to other
        # panels or dialogs.
        self.setStyleSheet("""
            QFrame#ActionCardFrame { background: #ffffff; border: 1px solid #d5deea; border-radius: 12px; }
            QFrame#ActionCardFrame:hover { background: #f7fbff; border-color: #6aa6ef; }
            QFrame#ActionCardFrame[primaryCard=\"true\"] { background: #fbfdff; border: 2px solid #1768e8; }
            QFrame#ActionCardFrame[dangerCard=\"true\"] { background: #fffdfd; border: 1px solid #f2b9bd; }
            QFrame#ActionCardFrame[dangerCard=\"true\"]:hover { background: #fff8f8; border-color: #e77d84; }
            QLabel#CardIcon { background: transparent; }
            QLabel#CardTitle { color: #101827; font-weight: 850; }
            QLabel#CardDesc { color: #536176; }
        """)
        self.setProperty("primaryCard", title == "영역 캡처")
        self.setProperty("dangerCard", title == "영역 녹화")
        self.setCursor(Qt.PointingHandCursor)
        if self._compact_card:
            self.setMinimumWidth(134)
            self.setMinimumHeight(108)
            self.setMaximumHeight(124)
        else:
            self.setMinimumWidth(154)
            self.setMinimumHeight(136)
            self.setMaximumHeight(176)
        self.setMaximumWidth(16777215)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        self.setToolTip(f"{title}\n{desc}" if desc else title)

        self._layout = QVBoxLayout(self)
        self._layout.setContentsMargins(6, 5, 6, 5)
        self._layout.setSpacing(1)

        self._icon = FeatureIconLabel(title, icon_color)
        self._icon.setObjectName("CardIcon")
        self._icon.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)

        self._title_label = QLabel(title)
        self._title_label.setObjectName("CardTitle")
        self._title_label.setAlignment(Qt.AlignCenter)
        self._title_label.setWordWrap(True)
        self._title_label.setMinimumWidth(0)
        self._title_label.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        self._title_label.setToolTip(title)

        self._description_label = QLabel(desc)
        self._description_label.setObjectName("CardDesc")
        self._description_label.setAlignment(Qt.AlignCenter)
        self._description_label.setWordWrap(True)
        self._description_label.setMinimumWidth(0)
        self._description_label.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        self._description_label.setToolTip(desc)

        self._layout.setAlignment(Qt.AlignCenter)
        self._layout.addWidget(self._icon, 0, Qt.AlignCenter)
        self._layout.addWidget(self._title_label)
        self._layout.addWidget(self._description_label)
        self._apply_responsive_metrics()

    @staticmethod
    def _label_height(label: QLabel, lines: int) -> int:
        metrics = QFontMetrics(label.font())
        return max(metrics.lineSpacing() * max(1, int(lines)) + 2, metrics.height() + 2)

    def _apply_responsive_metrics(self) -> None:
        metrics = resolve_card_layout(self.width(), self.height(), compact=self._compact_card)
        self._layout.setContentsMargins(metrics.margin_h, metrics.margin_v, metrics.margin_h, metrics.margin_v)
        self._layout.setSpacing(metrics.spacing)

        self._icon.setFixedHeight(metrics.icon_slot)
        self._icon.setMinimumWidth(metrics.icon_slot)

        title_font = QFont(self._title_label.font())
        title_font.setPointSizeF(metrics.title_point_size)
        title_font.setWeight(QFont.Weight.DemiBold)
        self._title_label.setFont(title_font)
        title_height = self._label_height(self._title_label, metrics.title_lines)
        self._title_label.setMinimumHeight(title_height)
        self._title_label.setMaximumHeight(title_height)

        desc_font = QFont(self._description_label.font())
        desc_font.setPointSizeF(metrics.description_point_size)
        desc_font.setWeight(QFont.Weight.Normal)
        self._description_label.setFont(desc_font)
        desc_height = self._label_height(self._description_label, metrics.description_lines)
        self._description_label.setMinimumHeight(desc_height)
        self._description_label.setMaximumHeight(desc_height)

    def resizeEvent(self, event):
        self._apply_responsive_metrics()
        super().resizeEvent(event)

    def _handle_slot_error(self, exc: Exception):
        """Log failed card commands and notify without an application-modal popup."""
        try:
            log_error(f"card action failed [{self._card_title}]: {exc}\n{traceback.format_exc()}")
        except Exception:
            pass
        message = f"'{self._card_title}' 실행에 실패했습니다. 오류 내용은 로그 기록에서 확인할 수 있습니다."
        try:
            show_notice = getattr(self.window(), "_show_topmost_notice", None)
            if callable(show_notice) and show_notice(message, timeout_ms=3500) is not None:
                return
            # Non-Qt-host fallback: leave a useful diagnostic on the card itself.
            self.setToolTip(message)
        except Exception:
            pass

    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton and callable(self._slot):
            try:
                # Invoke once. Retrying a TypeError with an event can duplicate
                # side-effects and mask an exception raised inside the handler.
                self._slot()
            except Exception as exc:
                self._handle_slot_error(exc)
        try:
            super().mousePressEvent(event)
        except Exception as exc:
            self._handle_slot_error(exc)

__all__ = ["ClickableCard"]
