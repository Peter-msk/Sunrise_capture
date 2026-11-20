from __future__ import annotations

from .window_mixins.guidance_diagnostics import GuidanceDiagnosticsMixin
from .window_mixins.recent_context_menu import RecentContextMenuMixin
from .window_mixins.settings_actions import SettingsActionsMixin
from .window_mixins.support import SupportMixin


class MainWindowMiscMixin(
    GuidanceDiagnosticsMixin, RecentContextMenuMixin, SupportMixin, SettingsActionsMixin
):
    """Composition point for miscellaneous main-window actions."""


__all__ = ["MainWindowMiscMixin"]
