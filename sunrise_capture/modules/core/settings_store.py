from __future__ import annotations

import json
import os
import shutil
import tempfile
from threading import Lock
from dataclasses import asdict
from datetime import datetime
from pathlib import Path
from typing import Optional

from PySide6.QtWidgets import QMessageBox

from ..._shared import APP_DISPLAY_NAME
from ..platform_windows.startup import is_startup_registered
from .app_resources import app_data_dir, default_capture_dir, ensure_dirs
from .atomic_io import atomic_write_text
from .logging_service import log_error, log_info
from .settings_model import Settings
from .settings_safety import sanitize_settings_payload

_SETTINGS_WRITE_LOCK = Lock()

def ensure_valid_save_dir(settings: Settings) -> Path:
    """
    저장 경로가 없거나 권한 문제가 있으면 기본 Pictures\\Sunrise Capture 경로로 복구합니다.
    """
    fallback = default_capture_dir()
    candidates = []

    try:
        if getattr(settings, "save_dir", ""):
            candidates.append(Path(settings.save_dir).expanduser())
    except Exception:
        pass

    candidates.append(fallback)

    for candidate in candidates:
        try:
            candidate.mkdir(parents=True, exist_ok=True)
            with tempfile.NamedTemporaryFile(
                mode="wb",
                prefix=".sunrise_write_test_",
                suffix=".tmp",
                dir=candidate,
                delete=False,
            ) as test_file:
                test_file.write(b"ok")
                test_file.flush()
                try:
                    os.fsync(test_file.fileno())
                except OSError:
                    pass
            Path(test_file.name).unlink(missing_ok=True)
            if str(candidate) != getattr(settings, "save_dir", ""):
                settings.save_dir = str(candidate)
                try:
                    save_settings(settings)
                except Exception:
                    pass
            return candidate
        except Exception as e:
            log_error(f"save dir validation failed for {candidate}: {e}")

    # 마지막 방어선
    fallback.mkdir(parents=True, exist_ok=True)
    settings.save_dir = str(fallback)
    return fallback

def settings_file() -> Path:
    ensure_dirs()
    return app_data_dir() / "settings.json"

def backup_broken_settings(path: Path, reason: str) -> Optional[Path]:
    try:
        if not path.exists():
            return None
        ts = datetime.now().strftime("%Y%m%d_%H%M%S")
        backup = path.with_name(f"{path.stem}.broken_{ts}{path.suffix}")
        shutil.copy2(path, backup)
        log_error(f"settings file backed up: {backup} / reason={reason}")
        return backup
    except Exception as e:
        log_error(f"settings backup failed: {e}")
        return None

def load_settings() -> Settings:
    path = settings_file()
    if not path.exists():
        s = Settings()
        # respect the installer startup-task choice on first run only.
        # Existing settings must win during later updates.
        s.start_with_windows = is_startup_registered()
        save_settings(s)
        return s

    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        settings, changed, notes = sanitize_settings_payload(data)
        if changed:
            log_info("settings migrated/sanitized: " + "; ".join(notes))
            try:
                save_settings(settings)
            except Exception as save_error:
                log_error(f"migrated settings save failed: {save_error}")
        return settings
    except Exception as e:
        backup = backup_broken_settings(path, str(e))
        log_error(f"settings load failed; restored defaults: {e}")
        s = Settings()
        try:
            s.start_with_windows = is_startup_registered()
        except Exception:
            pass
        try:
            save_settings(s)
        except Exception as save_error:
            log_error(f"default settings save failed after recovery: {save_error}")
        try:
            if backup:
                QMessageBox.warning(
                    None,
                    APP_DISPLAY_NAME,
                    f"설정 파일이 손상되어 기본 설정으로 복구했습니다.\n\n백업 파일:\n{backup}"
                )
        except Exception:
            pass
        return s

def save_settings(settings: Settings):
    ensure_dirs()
    path = settings_file()
    payload = json.dumps(asdict(settings), ensure_ascii=False, indent=2)
    with _SETTINGS_WRITE_LOCK:
        atomic_write_text(path, payload)

__all__ = ["ensure_valid_save_dir", "settings_file", "backup_broken_settings", "load_settings", "save_settings"]
