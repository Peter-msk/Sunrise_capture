from __future__ import annotations

from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QSizePolicy

from .._shared import APP_DISPLAY_NAME
from ..core import log_error


class DashboardNavigationMixin:
    def _set_nav_checked(self, page_name: str):
        for key, btn in getattr(self, 'nav_buttons', {}).items():
            btn.setChecked(key == page_name)

    def _schedule_workspace_density_update(self):
        try:
            QTimer.singleShot(0, self._apply_workspace_density)
        except Exception:
            pass

    def _apply_workspace_density(self):
        """Pack the capture workspace to real content height.

        The capture page is the only page with a fixed set of action cards plus
        a variable monitor grid.  Its stack height therefore follows the actual
        card/monitor content.  Other pages keep the normal expanding workspace.
        """
        try:
            if not hasattr(self, "page_stack") or not hasattr(self, "workspace_layout"):
                return
            page_name = str(getattr(self, "_current_dashboard_page", ""))
            stack_index = int(getattr(self, "workspace_page_stack_index", 0))
            tail_index = int(getattr(self, "workspace_tail_stretch_index", -1))
            if page_name != "capture" or not hasattr(self, "capture_page_area"):
                self.page_stack.setMinimumHeight(0)
                self.page_stack.setMaximumHeight(16777215)
                self.page_stack.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
                self.workspace_layout.setStretch(stack_index, 1)
                if tail_index >= 0:
                    self.workspace_layout.setStretch(tail_index, 0)
                return

            area = self.capture_page_area
            content = area.widget()
            if content is None:
                return
            layout = content.layout()
            if layout is not None:
                layout.activate()
            content.adjustSize()
            desired = max(1, int(content.sizeHint().height()) + 4)
            parent_height = max(1, int(self.page_stack.parentWidget().height()))
            footer_height = int(self.footer_tip_frame.sizeHint().height()) if hasattr(self, "footer_tip_frame") else 0
            available = max(180, parent_height - footer_height - 8)
            target = min(desired, available)
            self.page_stack.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
            self.page_stack.setMinimumHeight(target)
            self.page_stack.setMaximumHeight(target)
            self.workspace_layout.setStretch(stack_index, 0)
            if tail_index >= 0:
                self.workspace_layout.setStretch(tail_index, 1)
            self.page_stack.updateGeometry()
        except Exception as exc:
            log_error(f"workspace density update failed: {exc}")

    def resizeEvent(self, event):
        try:
            super().resizeEvent(event)
        finally:
            self._schedule_workspace_density_update()

    def switch_dashboard_page(self, page_name: str):
        index_map = {
            'notice': 0,
            'home': 1,
            'capture': 2,
            'recent': 3,
            'settings': 4,
        }
        if hasattr(self, 'page_stack') and page_name in index_map:
            self.page_stack.setCurrentIndex(index_map[page_name])
        self._current_dashboard_page = page_name
        self._set_nav_checked(page_name)
        title, subtitle = getattr(self, '_page_headers', {}).get(
            page_name, (APP_DISPLAY_NAME, "Windows 화면 캡처·녹화 도구")
        )
        if hasattr(self, 'page_title_label'):
            self.page_title_label.setText(title)
        if hasattr(self, 'page_subtitle_label'):
            self.page_subtitle_label.setText(subtitle)
            self._schedule_workspace_density_update()

__all__ = ["DashboardNavigationMixin"]
