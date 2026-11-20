from __future__ import annotations

"""Small shared constant surface for runtime composition.

Keep this module deliberately lightweight. Runtime services, Qt widgets, storage,
networking and editor implementations belong to their owning modules and must
not be re-exported through a global compatibility namespace.
"""

import ctypes
import os

from .modules.core.constants import (
    APP_DISPLAY_NAME,
    APP_NAME,
    NOTICE_CHECK_INTERVAL_MINUTES_DEFAULT,
    NOTICE_INFO_URL_DEFAULT,
    ORG_NAME,
    SETTINGS_SCHEMA_VERSION,
    UPDATE_INFO_URL_DEFAULT,
)
from .version import APP_VERSION

PRODUCT_ID = "SUNRISE-CAPTURE-WIN-DESKTOP"
PRODUCT_FAMILY = "Sunrise Capture"
PUBLISHER_ID = "SUNRISE-SOFTWARE"
PRODUCT_CHANNEL = "stable"
PRODUCT_PLATFORM = "windows-desktop"
SECURITY_PROFILE = "ENTERPRISE_SAFE_UPDATE_POLICY"
UPDATE_POLICY_ID = "NO_POWERSHELL_NO_RUNTIME_REGISTRY"
RUNTIME_POWERSHELL_POLICY = "DISABLED"
RUNTIME_REGISTRY_WRITE_POLICY = "DISABLED"
DISTRIBUTION_REPOSITORY_URL = "https://github.com/Peter-msk/Sunrise_capture"
DISTRIBUTION_RELEASE_BASE_URL = "https://github.com/Peter-msk/Sunrise_capture/releases"
PRODUCT_IDENTITY = {
    "product_name": APP_DISPLAY_NAME,
    "product_id": PRODUCT_ID,
    "product_family": PRODUCT_FAMILY,
    "publisher_id": PUBLISHER_ID,
    "platform": PRODUCT_PLATFORM,
    "channel": PRODUCT_CHANNEL,
    "security_profile": SECURITY_PROFILE,
    "update_policy": UPDATE_POLICY_ID,
    "runtime_powershell_policy": RUNTIME_POWERSHELL_POLICY,
    "runtime_registry_write_policy": RUNTIME_REGISTRY_WRITE_POLICY,
    "distribution": {
        "repository": DISTRIBUTION_REPOSITORY_URL,
        "release_base": DISTRIBUTION_RELEASE_BASE_URL,
        "latest_json": UPDATE_INFO_URL_DEFAULT,
        "notice": NOTICE_INFO_URL_DEFAULT,
    },
}

RECENT_ITEMS_LIMIT = 20
CONTACT_EMAIL_DEFAULT = "ceo.k.sunrise@gmail.com"

HOTKEY_ID_AREA = 1001
HOTKEY_ID_PIN = 1005
HOTKEY_ID_FULL = 1002
HOTKEY_ID_ACTIVE = 1003
HOTKEY_ID_FLOAT_RECENT = 1004

MOD_ALT = 0x0001
MOD_CONTROL = 0x0002
MOD_SHIFT = 0x0004
MOD_WIN = 0x0008
VK_SNAPSHOT = 0x2C
WM_HOTKEY = 0x0312

user32 = ctypes.windll.user32 if os.name == "nt" and hasattr(ctypes, "windll") else None

__all__ = [
    "APP_DISPLAY_NAME",
    "APP_NAME",
    "APP_VERSION",
    "CONTACT_EMAIL_DEFAULT",
    "HOTKEY_ID_ACTIVE",
    "HOTKEY_ID_AREA",
    "HOTKEY_ID_FLOAT_RECENT",
    "HOTKEY_ID_FULL",
    "HOTKEY_ID_PIN",
    "MOD_ALT",
    "MOD_CONTROL",
    "MOD_SHIFT",
    "MOD_WIN",
    "NOTICE_CHECK_INTERVAL_MINUTES_DEFAULT",
    "NOTICE_INFO_URL_DEFAULT",
    "ORG_NAME",
    "PRODUCT_CHANNEL",
    "PRODUCT_FAMILY",
    "PRODUCT_ID",
    "PRODUCT_IDENTITY",
    "PRODUCT_PLATFORM",
    "PUBLISHER_ID",
    "RECENT_ITEMS_LIMIT",
    "RUNTIME_POWERSHELL_POLICY",
    "RUNTIME_REGISTRY_WRITE_POLICY",
    "SECURITY_PROFILE",
    "SETTINGS_SCHEMA_VERSION",
    "UPDATE_INFO_URL_DEFAULT",
    "UPDATE_POLICY_ID",
    "VK_SNAPSHOT",
    "WM_HOTKEY",
    "user32",
]
