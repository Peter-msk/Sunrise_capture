from __future__ import annotations

APP_DISPLAY_NAME = "Sunrise Capture"
APP_NAME = "Sunrise Capture"
ORG_NAME = "Sunrise Group"
UPDATE_INFO_URL_DEFAULT = "https://peter-msk.github.io/Sunrise_capture/latest.json"
NOTICE_INFO_URL_DEFAULT = "https://peter-msk.github.io/Sunrise_capture/notice.txt"
NOTICE_CHECK_INTERVAL_MINUTES_DEFAULT = 60
SETTINGS_SCHEMA_VERSION = 8
RECORDING_QUALITY_PRESET_KEYS = ("economy", "standard", "high", "original", "ultra")

__all__ = [
    "APP_DISPLAY_NAME", "APP_NAME", "ORG_NAME", "UPDATE_INFO_URL_DEFAULT",
    "NOTICE_INFO_URL_DEFAULT", "NOTICE_CHECK_INTERVAL_MINUTES_DEFAULT",
    "SETTINGS_SCHEMA_VERSION", "RECORDING_QUALITY_PRESET_KEYS",
]
