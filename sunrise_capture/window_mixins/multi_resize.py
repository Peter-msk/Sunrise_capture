from __future__ import annotations

from typing import List

from PySide6.QtCore import QRect, QTimer
from PySide6.QtGui import QGuiApplication
from PySide6.QtWidgets import QMessageBox

from .._shared import APP_DISPLAY_NAME
from ..core import grab_virtual_screen, log_error
from ..modules.capture.multi_selector import MultiAreaSelectorBox
from ..modules.capture.resize_overlay import MultiResizeTemplateOverlay


class MultiResizeMixin:
    def _hide_settings_dialog_for_multi_resize(self):
        """Hide the non-modal settings window while drag overlays are active."""
        self._settings_hidden_for_multi_resize = False
        dlg = getattr(self, "_settings_dialog", None)
        try:
            if dlg is not None and dlg.isVisible():
                self._settings_hidden_for_multi_resize = True
                dlg.hide()
        except RuntimeError:
            self._settings_dialog = None
            self._settings_hidden_for_multi_resize = False
        except Exception as e:
            log_error(f"hide settings for multi resize failed: {e}")

    def _restore_settings_dialog_after_multi_resize(self):
        """Restore settings window only after the overlay has completely finished."""
        if not getattr(self, "_settings_hidden_for_multi_resize", False):
            return
        self._settings_hidden_for_multi_resize = False
        dlg = getattr(self, "_settings_dialog", None)
        try:
            if dlg is not None:
                dlg.show()
        except RuntimeError:
            self._settings_dialog = None
        except Exception as e:
            log_error(f"restore settings after multi resize failed: {e}")

    def _fixed_multi_resize_requested(self, target_text: str):
        targets = self._parse_multi_target_numbers(target_text)
        if not targets:
            QMessageBox.information(self, APP_DISPLAY_NAME, '크기를 수정할 다중 영역 번호를 찾지 못했습니다.\n\n예: 전체 / 1,3,5 / 2-4')
            return

        self._hide_settings_dialog_for_multi_resize()

        selector = getattr(self, 'fixed_selector', None)
        if selector:
            try:
                selector.hide()
            except Exception:
                pass

        img, monitor = grab_virtual_screen()
        overlay = MultiResizeTemplateOverlay(
            img,
            monitor,
            on_selected=lambda rect, nums=targets: self._fixed_multi_resize_template_selected(rect, nums),
            on_cancelled=self._fixed_multi_resize_template_cancelled,
        )
        self._multi_template_overlay = overlay
        overlay.show()
        overlay.raise_()
        overlay.activateWindow()

    def _fixed_multi_resize_template_cancelled(self):
        self._multi_template_overlay = None
        selector = getattr(self, 'fixed_selector', None)
        if selector:
            try:
                selector.show()
                selector.raise_()
            except Exception:
                pass
        self._restore_settings_dialog_after_multi_resize()

    def _fixed_multi_resize_template_selected(self, template_rect: QRect, target_numbers: List[int]):
        self._multi_template_overlay = None
        new_w = max(MultiAreaSelectorBox.MIN_W, int(template_rect.width()))
        new_h = max(MultiAreaSelectorBox.MIN_H, int(template_rect.height()))
        changed = 0
        target_set = set(int(n) for n in target_numbers)

        for box in list(getattr(self, 'multi_selectors', [])):
            try:
                if int(getattr(box, 'box_index', 0)) not in target_set:
                    continue
                g = QRect(box.geometry())
                new_rect = QRect(g.x(), g.y(), new_w, new_h)
                screen = QGuiApplication.screenAt(new_rect.center()) or QGuiApplication.primaryScreen()
                if screen:
                    avail = screen.availableGeometry()
                    if new_rect.right() > avail.right():
                        new_rect.moveLeft(max(avail.x(), avail.right() - new_rect.width() + 1))
                    if new_rect.bottom() > avail.bottom():
                        new_rect.moveTop(max(avail.y(), avail.bottom() - new_rect.height() + 1))
                    if new_rect.left() < avail.left():
                        new_rect.moveLeft(avail.left())
                    if new_rect.top() < avail.top():
                        new_rect.moveTop(avail.top())
                box.setGeometry(new_rect)
                box.update()
                changed += 1
            except Exception as e:
                log_error(f'multi resize target failed: {e}')

        self._sync_fixed_multi_controller_state()
        selector = getattr(self, 'fixed_selector', None)
        if selector:
            try:
                selector.show()
                selector.raise_()
                selector.activateWindow()
            except Exception:
                pass
        self._show_topmost_notice(f'다중 영역 {changed}개의 크기를 {new_w}×{new_h}로 수정했습니다.')
        QTimer.singleShot(900, self._restore_settings_dialog_after_multi_resize)

    def _fixed_multi_clear_requested(self):
        for box in list(getattr(self, 'multi_selectors', [])):
            try:
                box.close()
            except Exception:
                pass
        self.multi_selectors = []
        self._sync_fixed_multi_controller_state()
        selector = getattr(self, 'fixed_selector', None)
        if selector:
            try:
                selector.set_multi_selector_state([], [])
            except Exception:
                pass

__all__ = ["MultiResizeMixin"]
