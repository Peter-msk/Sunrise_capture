from __future__ import annotations

"""Single source of truth for Sunrise Capture release metadata."""

APP_VERSION = "4.2.2"
APP_VERSION_TUPLE = (4, 2, 2)
APP_RELEASE_CODE = "CONTROL_V1_MANDATORY_UPDATE_INTEGRATED"
APP_RELEASE_DATE = "2026-11-02"


def version_four_part() -> str:
    return f"{APP_VERSION}.0"


__all__ = [
    "APP_VERSION",
    "APP_VERSION_TUPLE",
    "APP_RELEASE_CODE",
    "APP_RELEASE_DATE",
    "version_four_part",
]
