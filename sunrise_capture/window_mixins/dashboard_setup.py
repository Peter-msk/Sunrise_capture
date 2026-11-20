from __future__ import annotations


class DashboardSetupMixin:
    def setup_ui(self):
        from ..ui_dashboard_setup import build_main_window_ui

        build_main_window_ui(self)

__all__ = ["DashboardSetupMixin"]
