from __future__ import annotations

import re
from typing import List, Optional

from PySide6.QtCore import QRect
from PySide6.QtGui import QGuiApplication
from PySide6.QtWidgets import QInputDialog, QMessageBox

from .._shared import APP_DISPLAY_NAME
from ..core import app_data_dir, grab_virtual_screen, log_error, monitors
from ..modules.capture.area_overlay import ImmediateAreaCaptureOverlay
from ..modules.capture.multi_selector import MultiAreaSelectorBox
from ..modules.capture.multi_templates import MultiAreaTemplate, load_templates, materialize_rect, normalize_rect, upsert_template


class MultiTemplateMixin:
    def _multi_template_store_path(self):
        return app_data_dir() / "multi_area_templates.json"

    def _virtual_monitor_bounds(self) -> tuple[int, int, int, int]:
        mons = monitors()
        if mons:
            mon = mons[0]
            return int(mon["left"]), int(mon["top"]), int(mon["width"]), int(mon["height"])
        screen = QGuiApplication.primaryScreen()
        geo = screen.virtualGeometry() if screen else QRect(0, 0, 1920, 1080)
        return geo.x(), geo.y(), geo.width(), geo.height()

    def _fixed_multi_template_save_requested(self):
        boxes = list(getattr(self, "multi_selectors", []) or [])
        if not boxes:
            QMessageBox.information(self, APP_DISPLAY_NAME, "저장할 다중 영역이 없습니다. 먼저 영역을 생성해 주세요.")
            return
        name, ok = QInputDialog.getText(getattr(self, "fixed_selector", None) or self, APP_DISPLAY_NAME, "현재 다중 영역 템플릿 이름:")
        name = str(name or "").strip()
        if not ok or not name:
            return
        bounds = self._virtual_monitor_bounds()
        rects = []
        for box in boxes:
            try:
                geo = box.geometry()
                rects.append(normalize_rect(
                    int(box.box_index),
                    (geo.x(), geo.y(), geo.width(), geo.height()),
                    bounds,
                    visible=box.isVisible(),
                ))
            except Exception as exc:
                log_error(f"multi template save item failed: {exc}")
        if not rects:
            QMessageBox.warning(self, APP_DISPLAY_NAME, "템플릿으로 저장할 유효한 영역이 없습니다.")
            return
        upsert_template(self._multi_template_store_path(), MultiAreaTemplate(name=name, rects=tuple(rects)))
        self._show_topmost_notice(f"다중 영역 템플릿 '{name}'을 저장했습니다.")

    def _fixed_multi_template_load_requested(self):
        templates = load_templates(self._multi_template_store_path())
        if not templates:
            QMessageBox.information(self, APP_DISPLAY_NAME, "저장된 다중 영역 템플릿이 없습니다.")
            return
        names = sorted(templates, key=str.casefold)
        name, ok = QInputDialog.getItem(getattr(self, "fixed_selector", None) or self, APP_DISPLAY_NAME, "불러올 다중 영역 템플릿:", names, 0, False)
        if not ok or not name:
            return
        template = templates[str(name)]
        bounds = self._virtual_monitor_bounds()
        self._fixed_multi_clear_requested()
        created = []
        for item in template.rects[:20]:
            x, y, w, h = materialize_rect(item, bounds)
            box = MultiAreaSelectorBox(item.number, QRect(x, y, w, h))
            if item.visible:
                box.show()
                box.raise_()
            else:
                box.hide()
            created.append(box)
        self.multi_selectors = created
        self._sync_fixed_multi_controller_state()
        selector = getattr(self, "fixed_selector", None)
        if selector:
            selector.show()
            selector.raise_()
            selector.activateWindow()
        self._show_topmost_notice(f"다중 영역 템플릿 '{name}'을 불러왔습니다.")

    def _fixed_multi_prepare_requested(self, count: int):
        count = max(1, int(count))
        selector = getattr(self, 'fixed_selector', None)
        if selector:
            selector.hide()

        img, monitor = grab_virtual_screen()
        overlay = ImmediateAreaCaptureOverlay(img, monitor)
        overlay.captured.connect(lambda _cropped, rect, c=count: self._fixed_multi_template_selected(rect, c))
        overlay.cancelled.connect(self._fixed_multi_template_cancelled)
        self._multi_template_overlay = overlay
        overlay.show()
        overlay.raise_()
        overlay.activateWindow()

    def _fixed_multi_template_cancelled(self):
        selector = getattr(self, 'fixed_selector', None)
        if selector:
            try:
                selector.show()
                selector.raise_()
            except Exception:
                pass
        self._multi_template_overlay = None

    def _fixed_multi_template_selected(self, template_rect: QRect, count: int):
        self._multi_template_overlay = None
        self._fixed_multi_clear_requested()

        count = max(1, min(20, int(count)))
        screen = QGuiApplication.screenAt(template_rect.center()) or QGuiApplication.primaryScreen()
        avail = screen.availableGeometry() if screen else template_rect.adjusted(-400, -400, 400, 400)

        created = []
        base_w = max(80, template_rect.width())
        base_h = max(60, template_rect.height())
        for idx in range(count):
            dx = (idx % 4) * 26
            dy = (idx // 4) * 26
            rect = QRect(template_rect.x() + dx, template_rect.y() + dy, base_w, base_h)
            if rect.right() > avail.right():
                rect.moveLeft(max(avail.x(), avail.right() - rect.width() + 1))
            if rect.bottom() > avail.bottom():
                rect.moveTop(max(avail.y(), avail.bottom() - rect.height() + 1))
            box = MultiAreaSelectorBox(idx + 1, rect)
            box.show()
            box.raise_()
            created.append(box)

        self.multi_selectors = created
        selector = getattr(self, 'fixed_selector', None)
        if selector:
            selector.set_multi_selector_state([box.box_index for box in created], [box.box_index for box in created])
            selector.show()
            selector.raise_()
            selector.activateWindow()

    def _multi_all_numbers(self) -> List[int]:
        return sorted(int(getattr(box, 'box_index', 0)) for box in getattr(self, 'multi_selectors', []) if int(getattr(box, 'box_index', 0)) > 0)

    def _multi_visible_numbers(self) -> List[int]:
        nums = []
        for box in getattr(self, 'multi_selectors', []):
            try:
                if box.isVisible():
                    nums.append(int(getattr(box, 'box_index', 0)))
            except Exception:
                pass
        return sorted(nums)

    def _sync_fixed_multi_controller_state(self, preferred_number: Optional[int] = None):
        selector = getattr(self, 'fixed_selector', None)
        if selector:
            try:
                selector.set_multi_selector_state(self._multi_all_numbers(), self._multi_visible_numbers(), preferred_number=preferred_number)
            except Exception as e:
                log_error(f'sync multi controller state failed: {e}')


    def _fixed_multi_toggle_requested(self, box_number: int):
        box_number = int(box_number)
        target = None
        for box in list(getattr(self, 'multi_selectors', [])):
            try:
                if int(getattr(box, 'box_index', 0)) == box_number:
                    target = box
                    break
            except Exception:
                pass

        if target is None:
            QMessageBox.information(self, APP_DISPLAY_NAME, f'{box_number}번 다중 영역을 찾지 못했습니다.')
            self._sync_fixed_multi_controller_state(preferred_number=box_number)
            return

        try:
            if target.isVisible():
                target.hide()
            else:
                target.show()
                target.raise_()
        except Exception as e:
            log_error(f'multi toggle failed: {e}')

        self._sync_fixed_multi_controller_state(preferred_number=box_number)

    def _parse_multi_target_numbers(self, text_value: str) -> List[int]:
        raw = str(text_value or '').strip().lower()
        all_numbers = self._multi_all_numbers()
        if not all_numbers:
            return []
        if raw in ('전체', 'all', '*', '모두'):
            return all_numbers

        selected = []
        for part in re.split(r'[ ,;/]+', raw):
            part = part.strip()
            if not part:
                continue
            if '-' in part or '~' in part:
                sep = '-' if '-' in part else '~'
                a, b = part.split(sep, 1)
                try:
                    start_n, end_n = int(a), int(b)
                except Exception:
                    continue
                if start_n > end_n:
                    start_n, end_n = end_n, start_n
                for n in range(start_n, end_n + 1):
                    if n in all_numbers and n not in selected:
                        selected.append(n)
            else:
                try:
                    n = int(part)
                except Exception:
                    continue
                if n in all_numbers and n not in selected:
                    selected.append(n)
        return sorted(selected)

__all__ = ["MultiTemplateMixin"]
