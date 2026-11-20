from __future__ import annotations

import os
import re
import threading
from datetime import datetime
from pathlib import Path
from typing import Any

from .app_resources import app_data_dir, ensure_dirs

_PUBLIC_REDACTED_ENDPOINT = "[비공개 업데이트 엔드포인트]"

_SENSITIVE_URL_PATTERNS = (
    re.compile(r"https?://github\.com/[^\s\"'<>]+", re.IGNORECASE),
    re.compile(r"https?://[A-Za-z0-9.-]*github\.io/[^\s\"'<>]+", re.IGNORECASE),
    re.compile(r"(?:www\.)?github\.com/[^\s\"'<>]+", re.IGNORECASE),
    re.compile(r"[A-Za-z0-9.-]*github\.io/[^\s\"'<>]+", re.IGNORECASE),
    re.compile(r"\bPeter-msk/Sunrise_capture\b", re.IGNORECASE),
    # User-configured endpoints may contain access tokens or private paths.
    re.compile(r"https?://[^\s\"'<>]+", re.IGNORECASE),
)

_MAX_LOG_BYTES = 2 * 1024 * 1024
_LOG_BACKUP_COUNT = 3
_LOG_LOCK = threading.Lock()

def logs_dir() -> Path:
    ensure_dirs()
    p = app_data_dir() / "logs"
    p.mkdir(parents=True, exist_ok=True)
    return p

def log_path() -> Path:
    return logs_dir() / "app.log"

def error_log_path() -> Path:
    return logs_dir() / "error.log"

def diagnostics_path() -> Path:
    return logs_dir() / "diagnostics.json"

def redact_sensitive_public_text(value: Any) -> str:
    """Hide internal GitHub/GitHub Pages endpoints before writing user-visible logs.

    The actual updater still uses the internal endpoints from protected constants/settings,
    but diagnostics, error popups, contact text, and log files must not disclose them.
    """
    try:
        text = str(value)
    except Exception:
        text = "<unprintable>"
    for pattern in _SENSITIVE_URL_PATTERNS:
        text = pattern.sub(_PUBLIC_REDACTED_ENDPOINT, text)
    return text

def _append_log_line(target: Path, line: str) -> None:
    target.parent.mkdir(parents=True, exist_ok=True)
    encoded = str(line).encode("utf-8", errors="replace")
    if len(encoded) > _MAX_LOG_BYTES:
        # Bound one pathological exception/response as well as the aggregate
        # file size. Decode after truncation so UTF-8 is never left malformed.
        encoded = encoded[: max(1, _MAX_LOG_BYTES - 1)]
        encoded = encoded.decode("utf-8", errors="ignore").encode("utf-8") + b"\n"
        encoded = encoded[:_MAX_LOG_BYTES]
    encoded_length = len(encoded)
    try:
        if target.exists() and target.stat().st_size + encoded_length > _MAX_LOG_BYTES:
            for index in range(_LOG_BACKUP_COUNT - 1, 0, -1):
                source = Path(f"{target}.{index}")
                destination = Path(f"{target}.{index + 1}")
                if source.exists():
                    os.replace(source, destination)
            os.replace(target, Path(f"{target}.1"))
    except OSError:
        # Logging must never break the capture workflow.
        pass
    with target.open("ab") as stream:
        stream.write(encoded)


def log_error(message: str):
    try:
        safe_message = redact_sensitive_public_text(message)
        line = f"[{datetime.now().isoformat(timespec='seconds')}] {safe_message}\n"
        with _LOG_LOCK:
            for target in (log_path(), error_log_path()):
                try:
                    _append_log_line(target, line)
                except Exception:
                    continue
    except Exception:
        pass

def log_info(message: str):
    try:
        safe_message = redact_sensitive_public_text(message)
        line = f"[{datetime.now().isoformat(timespec='seconds')}] {safe_message}\n"
        with _LOG_LOCK:
            _append_log_line(log_path(), line)
    except Exception:
        pass

__all__ = ["logs_dir", "log_path", "error_log_path", "diagnostics_path", "redact_sensitive_public_text", "log_error", "log_info"]
