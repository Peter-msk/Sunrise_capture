from __future__ import annotations

from .window_mixins.dashboard_navigation import DashboardNavigationMixin
from .window_mixins.dashboard_setup import DashboardSetupMixin
from .window_mixins.footer_status import FooterStatusMixin
from .window_mixins.recent_view import RecentViewMixin
from .window_mixins.tray_ui import TrayUiMixin


class MainWindowUiMixin(
    DashboardSetupMixin, FooterStatusMixin, DashboardNavigationMixin, RecentViewMixin, TrayUiMixin
):
    """Composition point for dashboard and recent-item UI behavior."""


__all__ = ["MainWindowUiMixin"]
