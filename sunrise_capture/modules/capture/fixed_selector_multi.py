from __future__ import annotations

from typing import Optional

from PySide6.QtGui import QCursor, QGuiApplication
from PySide6.QtWidgets import QInputDialog

from ..._shared import APP_DISPLAY_NAME


class FixedSelectorMultiMixin:
    def _multi_widgets(self):
        return [
            self.multi_count_label, self.multi_count_spin, self.multi_create_btn,
            self.multi_upto_label, self.multi_upto_spin, self.multi_run_btn,
            self.multi_toggle_label, self.multi_resize_btn,
            *self.multi_number_buttons, self.multi_clear_btn,
            self.multi_template_save_btn, self.multi_template_load_btn, self.multi_back_btn,
        ]

    def _sync_multi_mode_widgets(self):
        for widget in self._multi_widgets():
            widget.setVisible(self.multi_mode)
        self.close_btn.setVisible(self.multi_mode)
        self._refresh_multi_number_buttons()
        self.update()

    def enter_multi_mode(self):
        if not self.multi_mode:
            self.multi_mode = True
            if self.toolbar:
                self.toolbar.hide()
        self._sync_multi_mode_widgets()
        screen = QGuiApplication.screenAt(QCursor.pos()) or QGuiApplication.primaryScreen()
        if screen:
            geo = screen.availableGeometry()
            self.setGeometry(geo.x() + 8, geo.y() + 70, 430, 460)
        else:
            self.resize(430, 420)
        self.update()

    def set_multi_selector_state(self, all_numbers, visible_numbers=None, preferred_number: Optional[int] = None):
        total = []
        for value in all_numbers or []:
            try:
                n = int(value)
            except Exception:
                continue
            if 1 <= n <= 20 and n not in total:
                total.append(n)
        total.sort()
        if visible_numbers is None:
            visible_numbers = total
        visible = []
        for value in visible_numbers or []:
            try:
                n = int(value)
            except Exception:
                continue
            if n in total and n not in visible:
                visible.append(n)
        visible.sort()
        self.multi_total_numbers = total
        self.multi_existing_numbers = visible
        self.multi_created_count = len(total)
        max_number = max(total) if total else 1
        self.multi_upto_spin.setRange(1, max_number)
        self.multi_upto_spin.setValue(max_number)
        self._refresh_multi_number_buttons()
        self.update()

    def _refresh_multi_number_buttons(self):
        total = set(getattr(self, 'multi_total_numbers', []) or [])
        visible = set(getattr(self, 'multi_existing_numbers', []) or [])
        for idx, btn in enumerate(getattr(self, 'multi_number_buttons', []), start=1):
            exists = idx in total
            btn.blockSignals(True)
            btn.setVisible(bool(self.multi_mode and exists))
            btn.setEnabled(exists)
            btn.setChecked(idx in visible)
            btn.setText(str(idx))
            btn.setToolTip(f'{idx}번 영역: 클릭하면 숨김/표시를 전환합니다.' if exists else '')
            btn.blockSignals(False)

    def multi_numbers_text(self) -> str:
        if not self.multi_total_numbers:
            return '없음'
        hidden = [n for n in self.multi_total_numbers if n not in self.multi_existing_numbers]
        active = ', '.join(str(n) for n in self.multi_existing_numbers) if self.multi_existing_numbers else '없음'
        if hidden:
            return f'활성 {active} / 숨김 {", ".join(str(n) for n in hidden)}'
        return f'활성 {active}'

    def emit_multi_prepare(self):
        self.request_multi_prepare.emit(max(1, int(self.multi_count_spin.value())))

    def emit_multi_capture(self):
        self.request_multi_capture.emit(max(1, int(self.multi_upto_spin.value())))

    def emit_multi_toggle(self, number: int):
        self.request_multi_toggle.emit(max(1, int(number)))

    def emit_multi_resize_request(self):
        text, ok = QInputDialog.getText(
            self,
            APP_DISPLAY_NAME,
            "크기를 수정할 다중 영역 번호를 입력하세요.\n\n예: 전체 / 1,3,5 / 2-4",
            text="전체",
        )
        if ok and str(text).strip():
            self.request_multi_resize.emit(str(text).strip())

__all__ = ["FixedSelectorMultiMixin"]
