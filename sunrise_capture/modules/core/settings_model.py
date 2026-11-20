from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from .constants import (
    APP_DISPLAY_NAME, NOTICE_CHECK_INTERVAL_MINUTES_DEFAULT, NOTICE_INFO_URL_DEFAULT,
    SETTINGS_SCHEMA_VERSION, UPDATE_INFO_URL_DEFAULT,
)


def default_capture_dir_value() -> str:
    return str(Path.home() / "Pictures" / APP_DISPLAY_NAME)


@dataclass
class Settings:
    """Persisted user preferences. Keep this model Qt-free and migration-friendly."""

    settings_schema_version: int = SETTINGS_SCHEMA_VERSION
    save_dir: str = default_capture_dir_value()
    image_format: str = "PNG"
    jpeg_quality: int = 92
    auto_copy: bool = True
    auto_save: bool = False
    auto_float: bool = True
    start_with_windows: bool = False
    show_notifications: bool = False
    first_run_help_shown: bool = False
    file_prefix: str = "Sunrise"
    filename_pattern: str = ""
    quick_actions_enabled: bool = True
    add_border: bool = False
    border_width: int = 2
    border_color: str = "#ff9800"
    recording_quality_preset: str = "standard"
    recording_show_clicks: bool = True
    editor_last_color: str = "#ff0000"
    editor_last_width: int = 4
    # 0% = opaque marker, 100% = fully transparent marker.
    editor_highlighter_transparency: int = 72
    scroll_capture_use_fixed_region: bool = False
    scroll_capture_fixed_ratio: float = 0.18
    multi_capture_resolution_percent: int = 100
    scroll_capture_resolution_percent: int = 100
    active_capture_profile: str = "기본"
    hotkeys_enabled: bool = True
    area_hotkey: str = "Ctrl+Shift+F6"
    pin_hotkey: str = "Ctrl+Shift+F5"
    full_hotkey: str = "Ctrl+Shift+F7"
    active_hotkey: str = "Ctrl+Shift+F8"
    float_recent_hotkey: str = "Ctrl+Shift+F9"
    update_info_url: str = UPDATE_INFO_URL_DEFAULT
    notice_info_url: str = NOTICE_INFO_URL_DEFAULT
    notice_check_interval_minutes: int = NOTICE_CHECK_INTERVAL_MINUTES_DEFAULT
    check_updates_on_startup: bool = True
    auto_update_enabled: bool = False
    last_notice_version: str = ""
    last_update_notice_version: str = ""
    last_notice_signature: str = ""


__all__ = ["Settings", "default_capture_dir_value"]
