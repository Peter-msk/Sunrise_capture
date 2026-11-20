from __future__ import annotations

import math
import os
import re
import urllib.parse
from dataclasses import asdict, fields
from pathlib import Path
from typing import Any, Dict, List, Tuple

from .constants import (
    NOTICE_INFO_URL_DEFAULT, RECORDING_QUALITY_PRESET_KEYS,
    SETTINGS_SCHEMA_VERSION, UPDATE_INFO_URL_DEFAULT,
)
from .settings_model import Settings, default_capture_dir_value

def _coerce_bool(value: Any, default: bool) -> bool:
    if isinstance(value, bool):
        return value
    if isinstance(value, str):
        lowered = value.strip().lower()
        if lowered in {"1", "true", "yes", "y", "on"}:
            return True
        if lowered in {"0", "false", "no", "n", "off"}:
            return False
    if isinstance(value, (int, float)):
        return bool(value)
    return default


def _coerce_int(value: Any, default: int, min_value: int, max_value: int) -> int:
    try:
        ivalue = int(value)
    except Exception:
        return default
    return max(min_value, min(max_value, ivalue))


def _coerce_float(value: Any, default: float, minimum: float, maximum: float) -> float:
    try:
        result = float(value)
    except (TypeError, ValueError):
        return float(default)
    if not math.isfinite(result):
        return float(default)
    return max(float(minimum), min(float(maximum), result))


def _coerce_str(value: Any, default: str = "", max_len: int = 512) -> str:
    if value is None:
        return default
    text = str(value).strip()
    if len(text) > max_len:
        text = text[:max_len]
    return text


def _is_allowed_https_or_localhost_url(url: str) -> bool:
    text = str(url or "").strip()
    if not text:
        return False
    if re.match(r"^(www\.|github\.com/|peter-msk\.github\.io/)", text, re.IGNORECASE):
        return False
    try:
        parsed = urllib.parse.urlparse(text)
        scheme = (parsed.scheme or "").lower()
        host = (parsed.hostname or "").lower()
    except Exception:
        return False
    if parsed.username is not None or parsed.password is not None or parsed.fragment:
        return False
    if scheme == "https" and bool(host):
        return True
    if scheme == "http" and host in {"localhost", "127.0.0.1"}:
        return True
    return False


def _is_dangerous_save_dir(path: Path) -> bool:
    """Return True for system locations that should not be used as user capture output."""
    try:
        resolved = path.expanduser().resolve(strict=False)
    except Exception:
        return True
    if not resolved.is_absolute():
        return True
    if os.name != "nt":
        return False
    danger_roots = []
    for env_name in ("WINDIR", "SystemRoot", "ProgramFiles", "ProgramFiles(x86)"):
        value = os.environ.get(env_name)
        if value:
            try:
                danger_roots.append(Path(value).resolve(strict=False))
            except Exception:
                pass
    for root_path in danger_roots:
        try:
            if resolved == root_path or root_path in resolved.parents:
                return True
        except Exception:
            pass
    return False


def _sanitize_file_prefix(text: Any, default: str) -> str:
    prefix = _coerce_str(text, default, 64)
    prefix = re.sub(r'[\\/:*?"<>|]+', "_", prefix).strip(" ._")
    return prefix or default


def _sanitize_hotkey(text: Any, default: str) -> str:
    hotkey = _coerce_str(text, default, 80)
    # Store text only; never execute values from settings. Allow normal shortcut tokens only.
    if not hotkey or not re.fullmatch(r"[A-Za-z0-9가-힣+\- _]+", hotkey):
        return default
    return hotkey


def _sanitize_hex_color(text: Any, default: str) -> str:
    color = _coerce_str(text, default, 16)
    if re.fullmatch(r"#[0-9a-fA-F]{6}", color):
        return color
    return default


def sanitize_settings_payload(data: Dict[str, Any]) -> Tuple[Settings, bool, List[str]]:
    """
    Safely migrate persisted settings after updates.

    The settings file is treated strictly as non-executable user preferences.
    Unknown keys are ignored, URL fields must be full HTTPS URLs (or localhost for tests),
    system save folders are rejected, and damaged/old schema values are normalized.
    """
    default = Settings()
    base = asdict(default)
    allowed = {f.name for f in fields(Settings)}
    changed = False
    notes: List[str] = []

    if not isinstance(data, dict):
        changed = True
        notes.append("settings root was not an object")
        data = {}

    unknown_keys = sorted(set(data.keys()).difference(allowed))
    if unknown_keys:
        changed = True
        notes.append("ignored unknown settings keys: " + ", ".join(unknown_keys[:12]))

    for key in allowed:
        if key in data:
            base[key] = data[key]

    old_schema_version = base.get("settings_schema_version")
    if old_schema_version != SETTINGS_SCHEMA_VERSION:
        changed = True
        notes.append(f"migrated schema {old_schema_version} -> {SETTINGS_SCHEMA_VERSION}")
    base["settings_schema_version"] = SETTINGS_SCHEMA_VERSION

    # the user-facing default filename rule is intentionally blank.
    # Existing installs that still have the old built-in sample rule are
    # migrated to blank so Korean users start from the preset list rather than
    # an English token string. Custom user patterns are preserved.
    try:
        old_schema_int = int(old_schema_version or 0)
    except Exception:
        old_schema_int = 0
    if old_schema_int < 4 and str(base.get("filename_pattern", "")).strip() == "{prefix}_{date}_{time}":
        base["filename_pattern"] = ""
        changed = True
        notes.append("migrated filename_pattern default to blank preset")

    bool_keys = {
        "auto_copy", "auto_save", "auto_float", "start_with_windows", "show_notifications",
        "first_run_help_shown", "add_border", "hotkeys_enabled", "check_updates_on_startup",
        "auto_update_enabled", "quick_actions_enabled", "scroll_capture_use_fixed_region", "recording_show_clicks",
    }
    for key in bool_keys:
        original = base.get(key)
        base[key] = _coerce_bool(original, getattr(default, key))
        if base[key] != original:
            changed = True
            notes.append(f"normalized bool setting: {key}")

    int_ranges = {
        "jpeg_quality": (1, 100),
        "border_width": (0, 20),
        "editor_last_width": (1, 100),
        "editor_highlighter_transparency": (0, 100),
        "notice_check_interval_minutes": (15, 1440),
        "multi_capture_resolution_percent": (25, 400),
        "scroll_capture_resolution_percent": (25, 400),
    }
    for key, (lo, hi) in int_ranges.items():
        original = base.get(key)
        base[key] = _coerce_int(original, getattr(default, key), lo, hi)
        if base[key] != original:
            changed = True
            notes.append(f"normalized numeric setting: {key}")

    ratio_original = base.get("scroll_capture_fixed_ratio")
    base["scroll_capture_fixed_ratio"] = _coerce_float(
        ratio_original,
        default.scroll_capture_fixed_ratio,
        0.02,
        0.75,
    )
    if base["scroll_capture_fixed_ratio"] != ratio_original:
        changed = True
        notes.append("normalized scroll_capture_fixed_ratio")

    fmt_original = base.get("image_format")
    fmt = _coerce_str(fmt_original, default.image_format, 8).upper()
    if fmt == "JPEG":
        fmt = "JPG"
    if fmt not in {"PNG", "JPG"}:
        fmt = default.image_format
    base["image_format"] = fmt
    if fmt != fmt_original:
        changed = True
        notes.append("normalized image_format")

    base["file_prefix"] = _sanitize_file_prefix(base.get("file_prefix"), default.file_prefix)
    base["filename_pattern"] = _coerce_str(base.get("filename_pattern"), default.filename_pattern, 160).strip()
    # Empty means "no custom filename rule" and is a valid default.
    if base["filename_pattern"] and not re.fullmatch(r"[A-Za-z0-9가-힣 _.,+()\[\]\-{\}]+", base["filename_pattern"]):
        base["filename_pattern"] = default.filename_pattern
        changed = True
        notes.append("reset unsafe filename_pattern")
    base["border_color"] = _sanitize_hex_color(base.get("border_color"), default.border_color)
    editor_color_original = base.get("editor_last_color")
    base["editor_last_color"] = _sanitize_hex_color(editor_color_original, default.editor_last_color).lower()
    if base["editor_last_color"] != editor_color_original:
        changed = True
        notes.append("normalized editor_last_color")

    profile_name = _coerce_str(base.get("active_capture_profile"), default.active_capture_profile, 32).strip()
    try:
        from .capture_profiles import capture_profile_names
        allowed_profiles = set(capture_profile_names())
    except Exception:
        allowed_profiles = {"기본", "보고서", "웹 자료", "빠른 공유"}
    if profile_name not in allowed_profiles:
        profile_name = default.active_capture_profile
        changed = True
        notes.append("reset unknown active_capture_profile")
    base["active_capture_profile"] = profile_name

    preset_original = _coerce_str(base.get("recording_quality_preset"), default.recording_quality_preset, 32).lower()
    if preset_original not in RECORDING_QUALITY_PRESET_KEYS:
        preset_original = default.recording_quality_preset
        changed = True
        notes.append("reset unknown recording_quality_preset")
    base["recording_quality_preset"] = preset_original

    for key in ("area_hotkey", "pin_hotkey", "full_hotkey", "active_hotkey", "float_recent_hotkey"):
        original = base.get(key)
        base[key] = _sanitize_hotkey(original, getattr(default, key))
        if base[key] != original:
            changed = True
            notes.append(f"normalized hotkey: {key}")

    for key, fallback in (("update_info_url", UPDATE_INFO_URL_DEFAULT), ("notice_info_url", NOTICE_INFO_URL_DEFAULT)):
        original = _coerce_str(base.get(key), fallback, 2048)
        if not _is_allowed_https_or_localhost_url(original):
            base[key] = fallback
            changed = True
            notes.append(f"reset unsafe URL setting: {key}")
        else:
            base[key] = original

    sig_original = base.get("last_notice_signature")
    sig = _coerce_str(sig_original, "", 256)
    if sig and not re.fullmatch(r"sha256:[0-9a-fA-F]{64}|[0-9A-Za-z_.:-]{1,128}", sig):
        sig = ""
    base["last_notice_signature"] = sig
    if sig != sig_original:
        changed = True
        notes.append("normalized last_notice_signature")

    for key in ("last_notice_version", "last_update_notice_version"):
        base[key] = _coerce_str(base.get(key), "", 64)

    save_dir_original = base.get("save_dir")
    save_dir_text = _coerce_str(save_dir_original, default_capture_dir_value(), 1024)
    try:
        save_path = Path(save_dir_text).expanduser()
        if _is_dangerous_save_dir(save_path):
            raise ValueError("unsafe or non-absolute save directory")
        # Do not execute anything from settings; only ensure the directory can be created/written.
        save_path.mkdir(parents=True, exist_ok=True)
        base["save_dir"] = str(save_path)
    except Exception as exc:
        base["save_dir"] = default_capture_dir_value()
        changed = True
        notes.append(f"reset unsafe/unwritable save_dir: {exc}")
    if base["save_dir"] != save_dir_original:
        changed = True

    try:
        return Settings(**base), changed, notes
    except TypeError as exc:
        notes.append(f"settings constructor fallback after validation failure: {exc}")
        fallback = Settings()
        return fallback, True, notes


__all__ = ["sanitize_settings_payload"]
