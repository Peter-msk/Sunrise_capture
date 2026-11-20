from __future__ import annotations

"""Settings safety policy for security review.

Persistent AppData settings are non-executable user preferences only.
The runtime validates schema, URL fields, save directories, hotkey text, and
known setting keys before applying values after updates.
"""

from ..._shared import SETTINGS_SCHEMA_VERSION, UPDATE_INFO_URL_DEFAULT, NOTICE_INFO_URL_DEFAULT

PERSISTED_SETTINGS_POLICY = {
    "schema_version": SETTINGS_SCHEMA_VERSION,
    "storage": "settings.json under the user AppData directory",
    "execution_policy": "settings values are never executed as commands, scripts, DLLs, or EXE paths",
    "unknown_keys": "ignored and removed on the next sanitized save",
    "url_policy": "full HTTPS URLs required; HTTP is allowed only for localhost/127.0.0.1 development checks",
    "save_dir_policy": "system roots such as Windows and Program Files are rejected for capture output",
    "startup_policy": "user-selected start-with-Windows uses a current-user Startup folder shortcut only; Registry/PowerShell startup registration remains disabled",
    "runtime_powershell_policy": "runtime update never invokes PowerShell; verified installers are launched only through SunriseCaptureUpdater.exe",
    "runtime_registry_policy": "runtime settings are file-based and the app does not read/write HKCU Run registry values",
    "scroll_capture_preference_policy": "fixed-region ON/OFF and ratio are non-executable preferences saved only after the user confirms capture",
    "product_identity_policy": "stable Product ID and Security Profile are used to identify the Sunrise Capture product family across changing SHA256 builds",
}

SETTINGS_SECURITY_SUMMARY = (
    "Sunrise Capture preserves user preferences after updates, but treats them as non-executable data. "
    "Only allowlisted keys are loaded, unsafe URLs are reset, system save paths are rejected, "
    "runtime update does not invoke PowerShell, startup registration uses only a user-selected Startup folder shortcut and does not write registry, "
    "and damaged settings files are backed up before defaults are restored."
)

DEFAULT_SETTING_URLS = (UPDATE_INFO_URL_DEFAULT, NOTICE_INFO_URL_DEFAULT)

__all__ = [
    "PERSISTED_SETTINGS_POLICY",
    "SETTINGS_SECURITY_SUMMARY",
    "DEFAULT_SETTING_URLS",
]
