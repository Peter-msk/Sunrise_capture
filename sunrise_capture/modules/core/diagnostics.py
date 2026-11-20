from __future__ import annotations

import json
import platform
import shutil
import sys
import traceback
from dataclasses import asdict
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, Optional

from PySide6.QtGui import QGuiApplication
from PySide6.QtWidgets import QApplication, QMessageBox

from ..._shared import APP_DISPLAY_NAME, APP_VERSION, PRODUCT_IDENTITY
from .app_resources import app_data_dir, default_capture_dir
from .atomic_io import atomic_write_text
from .logging_service import _PUBLIC_REDACTED_ENDPOINT, diagnostics_path, error_log_path, log_error, log_path, redact_sensitive_public_text
from .settings_model import Settings

_SENSITIVE_DIAGNOSTIC_KEYS = {
    "distribution",
    "repository",
    "release_base",
    "release_url",
    "download_url",
    "latest_json",
    "notice",
    "notice_url",
    "notice_info_url",
    "update_info_url",
    "app_updates_url",
    "app_publisher_url",
}

def _redact_diagnostics_payload(value: Any, key: str = "") -> Any:
    key_l = str(key or "").lower()
    if key_l in _SENSITIVE_DIAGNOSTIC_KEYS:
        return _PUBLIC_REDACTED_ENDPOINT
    if isinstance(value, dict):
        return {str(k): _redact_diagnostics_payload(v, str(k)) for k, v in value.items()}
    if isinstance(value, list):
        return [_redact_diagnostics_payload(v, key) for v in value]
    if isinstance(value, tuple):
        return [_redact_diagnostics_payload(v, key) for v in value]
    if isinstance(value, str):
        return redact_sensitive_public_text(value)
    return value

def public_product_identity() -> Dict[str, Any]:
    """Return product identity without repository/download endpoint disclosure."""
    return _redact_diagnostics_payload(PRODUCT_IDENTITY)

def collect_diagnostics(settings: Optional[Settings] = None) -> Dict[str, Any]:
    from .settings_store import ensure_valid_save_dir, settings_file
    from ..platform_windows.screen_capture import monitors
    data: Dict[str, Any] = {
        "app": APP_DISPLAY_NAME,
        "version": APP_VERSION,
        "product_identity": public_product_identity(),
        "created_at": datetime.now().isoformat(timespec="seconds"),
        "platform": platform.platform(),
        "python": sys.version.replace("\n", " "),
        "executable": sys.executable,
        "frozen": bool(getattr(sys, "frozen", False)),
        "app_data_dir": str(app_data_dir()),
        "default_capture_dir": str(default_capture_dir()),
        "log_path": str(log_path()),
        "settings_file": str(settings_file()),
    }

    try:
        if settings:
            data["settings"] = _redact_diagnostics_payload(asdict(settings), "settings")
            save_dir = ensure_valid_save_dir(settings)
            usage = shutil.disk_usage(save_dir)
            data["save_dir_check"] = {
                "path": str(save_dir),
                "total": usage.total,
                "used": usage.used,
                "free": usage.free,
            }
    except Exception as e:
        data["save_dir_check_error"] = redact_sensitive_public_text(e)

    try:
        data["mss_monitors"] = monitors()
    except Exception as e:
        data["mss_monitors_error"] = redact_sensitive_public_text(e)

    try:
        screens = []
        app = QApplication.instance()
        if app:
            for screen in QGuiApplication.screens():
                geo = screen.geometry()
                avail = screen.availableGeometry()
                screens.append({
                    "name": screen.name(),
                    "geometry": [geo.x(), geo.y(), geo.width(), geo.height()],
                    "available": [avail.x(), avail.y(), avail.width(), avail.height()],
                    "device_pixel_ratio": float(screen.devicePixelRatio()),
                    "logical_dpi": float(screen.logicalDotsPerInch()),
                    "physical_dpi": float(screen.physicalDotsPerInch()),
                })
        data["qt_screens"] = screens
    except Exception as e:
        data["qt_screens_error"] = redact_sensitive_public_text(e)

    return _redact_diagnostics_payload(data)

def save_diagnostics_file(settings: Optional[Settings] = None) -> Path:
    path = diagnostics_path()
    payload = collect_diagnostics(settings)
    atomic_write_text(path, json.dumps(payload, ensure_ascii=False, indent=2))
    return path

def redact_existing_user_visible_records() -> None:
    """Redact repository/update endpoints from already-created logs and diagnostics.

    This migration prevents URLs written by older builds from remaining visible when
    the user opens the log folder after an update.
    """
    for path_getter in (log_path, error_log_path, diagnostics_path):
        try:
            path = path_getter()
            if not path.exists() or not path.is_file():
                continue
            original = path.read_text(encoding="utf-8", errors="replace")
            redacted = redact_sensitive_public_text(original)
            if redacted != original:
                atomic_write_text(path, redacted)
        except Exception:
            pass

def excepthook(exc_type, exc, tb):
    text = redact_sensitive_public_text("".join(traceback.format_exception(exc_type, exc, tb)))
    log_error(text)
    try:
        QMessageBox.critical(None, APP_DISPLAY_NAME, f"오류가 발생했습니다.\n\n{text[-1800:]}")
    except Exception:
        pass

sys.excepthook = excepthook

__all__ = ["collect_diagnostics", "public_product_identity", "save_diagnostics_file", "redact_existing_user_visible_records", "excepthook"]
