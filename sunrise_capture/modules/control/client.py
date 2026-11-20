from __future__ import annotations

import json
import urllib.request
from urllib.parse import urlparse
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Mapping

from ..core.atomic_io import atomic_write_text
from .policy import CONTROL_ID, CONTROL_SCHEMA_VERSION, ControlDecision, ControlPolicyError, decision_from_cache_payload, parse_control_text

CONTROL_URL = "https://raw.githubusercontent.com/Peter-msk/Sunrise_Control/main/control.txt"
CONTROL_MAX_BYTES = 128 * 1024
CONTROL_TIMEOUT_SECONDS = 5
_BUILTIN_FALLBACK_OPERATION = "allow"
_BUILTIN_FALLBACK_UPDATE = "block"
_BUILTIN_CACHE_TTL_SECONDS = 21600


def _is_allowed_control_url(url: str) -> bool:
    """Keep Control endpoint policy inside the Control Local Owner."""
    try:
        parsed = urlparse(str(url or "").strip())
    except Exception:
        return False
    return (
        parsed.scheme.lower() == "https"
        and (parsed.hostname or "").lower() == "raw.githubusercontent.com"
        and parsed.username is None
        and parsed.password is None
        and not parsed.fragment
        and parsed.path == "/Peter-msk/Sunrise_Control/main/control.txt"
    )


def _is_allowed_control_redirect(source_url: str, final_url: str) -> bool:
    return _is_allowed_control_url(source_url) and _is_allowed_control_url(final_url)


def _cache_path() -> Path:
    # Lazy import keeps the pure Control parser/client testable without Qt.
    from ..core.app_resources import app_data_dir
    return app_data_dir() / "control" / "control_cache.json"


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


def _iso_now() -> str:
    return _utc_now().isoformat()


def _parse_iso_timestamp(value: object) -> datetime:
    text = str(value or "").strip()
    if text.endswith("Z"):
        text = text[:-1] + "+00:00"
    result = datetime.fromisoformat(text)
    if result.tzinfo is None:
        result = result.replace(tzinfo=timezone.utc)
    return result.astimezone(timezone.utc)


def fetch_control_text(url: str = CONTROL_URL) -> str:
    source_url = str(url or "").strip()
    if not _is_allowed_control_url(source_url):
        raise ControlPolicyError("Sunrise Control 주소는 HTTPS여야 합니다.")
    request = urllib.request.Request(
        source_url,
        headers={"User-Agent": "SunriseCapture-Control/1"},
        method="GET",
    )
    with urllib.request.urlopen(request, timeout=CONTROL_TIMEOUT_SECONDS) as response:
        final_url = str(getattr(response, "geturl", lambda: source_url)() or source_url)
        if not _is_allowed_control_redirect(source_url, final_url):
            raise ControlPolicyError("Sunrise Control 리디렉션 주소가 허용 정책과 일치하지 않습니다.")
        headers = getattr(response, "headers", None)
        try:
            declared = int((headers or {}).get("Content-Length") or 0)
        except (TypeError, ValueError):
            declared = 0
        if declared > CONTROL_MAX_BYTES:
            raise ControlPolicyError("Sunrise Control 응답이 허용 크기를 초과합니다.")
        raw = response.read(CONTROL_MAX_BYTES + 1)
    if len(raw) > CONTROL_MAX_BYTES:
        raise ControlPolicyError("Sunrise Control 응답이 허용 크기를 초과합니다.")
    return raw.decode("utf-8-sig")


def _cache_payload(decision: ControlDecision) -> dict[str, object]:
    return {
        "fetched_at": _iso_now(),
        "schema_version": decision.schema_version,
        "control_revision": decision.control_revision,
        "control_id": CONTROL_ID,
        "operation": decision.operation,
        "update": decision.update,
        "minimum_version": decision.minimum_version,
        "message": decision.message,
        "cache_ttl_seconds": decision.cache_ttl_seconds,
        "fallback_operation": decision.fallback_operation,
        "fallback_update": decision.fallback_update,
    }


def save_valid_cache(decision: ControlDecision, path: Path | None = None) -> None:
    target = Path(path) if path is not None else _cache_path()
    atomic_write_text(target, json.dumps(_cache_payload(decision), ensure_ascii=False, indent=2), encoding="utf-8")


def _read_cache_payload(path: Path | None = None) -> Mapping[str, Any] | None:
    target = Path(path) if path is not None else _cache_path()
    try:
        payload = json.loads(target.read_text(encoding="utf-8-sig"))
    except (OSError, ValueError, TypeError):
        return None
    if not isinstance(payload, dict):
        return None
    return payload


def load_valid_cache(current_version: str, path: Path | None = None) -> ControlDecision | None:
    payload = _read_cache_payload(path)
    if payload is None:
        return None
    try:
        fetched_at = _parse_iso_timestamp(payload.get("fetched_at"))
        decision = decision_from_cache_payload(payload, current_version, source="cache")
    except Exception:
        return None
    age_seconds = max(0.0, (_utc_now() - fetched_at).total_seconds())
    if age_seconds > decision.cache_ttl_seconds:
        return None
    return decision


def load_fallback(current_version: str, path: Path | None = None, *, error_message: str = "") -> ControlDecision:
    payload = _read_cache_payload(path)
    fallback_operation = _BUILTIN_FALLBACK_OPERATION
    fallback_update = _BUILTIN_FALLBACK_UPDATE
    control_revision = 1
    if payload is not None:
        try:
            cached = decision_from_cache_payload(payload, current_version, source="fallback")
            fallback_operation = cached.fallback_operation
            fallback_update = cached.fallback_update
            control_revision = cached.control_revision
        except Exception:
            pass
    return ControlDecision(
        source="fallback",
        operation=fallback_operation,
        update=fallback_update,
        minimum_version="",
        update_required_now=False,
        message="",
        control_revision=control_revision,
        schema_version=CONTROL_SCHEMA_VERSION,
        cache_ttl_seconds=_BUILTIN_CACHE_TTL_SECONDS,
        fallback_operation=fallback_operation,
        fallback_update=fallback_update,
        error_message=str(error_message or ""),
    )


def resolve_control(current_version: str, *, url: str = CONTROL_URL, cache_path: Path | None = None) -> ControlDecision:
    try:
        text = fetch_control_text(url)
        decision = parse_control_text(text, current_version, source="remote")
        try:
            save_valid_cache(decision, cache_path)
        except Exception:
            # A cache write failure must not turn a valid remote policy into an app failure.
            pass
        return decision
    except Exception as exc:
        cached = load_valid_cache(current_version, cache_path)
        if cached is not None:
            return ControlDecision(**{**cached.__dict__, "error_message": str(exc)})
        return load_fallback(current_version, cache_path, error_message=str(exc))


__all__ = [
    "CONTROL_MAX_BYTES",
    "CONTROL_TIMEOUT_SECONDS",
    "CONTROL_URL",
    "fetch_control_text",
    "load_fallback",
    "load_valid_cache",
    "resolve_control",
    "save_valid_cache",
]
