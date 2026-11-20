from __future__ import annotations

from PySide6.QtWidgets import QDialog

from ...core import Settings, app_icon
from ..._shared import NOTICE_INFO_URL_DEFAULT, UPDATE_INFO_URL_DEFAULT
from .settings_dialog_layout import SettingsDialogLayoutMixin
from .settings_dialog_values import SettingsDialogValuesMixin
from .settings_patterns import (
    FILENAME_PATTERN_CUSTOM_VALUE, FILENAME_PATTERN_LABEL_BY_VALUE, FILENAME_PATTERN_PRESETS,
)

class SettingsDialog(SettingsDialogLayoutMixin, SettingsDialogValuesMixin, QDialog):
    """Tabbed settings dialog focused on daily capture and editing preferences.

    Update/notice URLs remain stored in Settings and validated by the sanitizer,
    but they are not exposed in the normal settings UI, preventing accidental
    endpoint edits while keeping routine settings concise.
    """
    def __init__(self, settings: Settings, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Sunrise Capture - 설정")
        self.setProperty("sunrise_click_safe_popup", True)
        self.setWindowIcon(app_icon())
        self.resize(720, 560)
        self.setMinimumSize(680, 500)
        self.settings = settings

        # Hidden/internal values. They are preserved on save but not displayed.
        self._update_info_url_value = getattr(settings, "update_info_url", UPDATE_INFO_URL_DEFAULT) or UPDATE_INFO_URL_DEFAULT
        self._notice_info_url_value = getattr(settings, "notice_info_url", NOTICE_INFO_URL_DEFAULT) or NOTICE_INFO_URL_DEFAULT
        self._auto_update_enabled_value = bool(getattr(settings, "auto_update_enabled", False))

        self.setStyleSheet("""
        QDialog { background: #f6f7f9; }
        QTabWidget::pane { border: 1px solid #d8dee5; border-radius: 10px; background: #ffffff; }
        QTabBar::tab { padding: 8px 14px; margin-right: 3px; border: 1px solid #d8dee5; border-bottom: 0; border-top-left-radius: 8px; border-top-right-radius: 8px; background: #eef2f7; font-weight: 700; }
        QTabBar::tab:selected { background: #ffffff; color: #0f172a; }
        QLabel#SettingsHint { color: #64748b; font-size: 8.3pt; }
        QLabel#SettingsSection { color: #0f172a; font-size: 10pt; font-weight: 900; margin-top: 4px; }
        QLineEdit, QComboBox, QSpinBox { min-height: 26px; }
        QCheckBox { min-height: 24px; }
        """)

        self._build_widgets()
        self._build_layout()

__all__ = [
    "SettingsDialog", "FILENAME_PATTERN_CUSTOM_VALUE", "FILENAME_PATTERN_PRESETS", "FILENAME_PATTERN_LABEL_BY_VALUE",
]
