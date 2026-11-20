from __future__ import annotations

from configparser import ConfigParser
from dataclasses import dataclass
from typing import Mapping

CONTROL_SCHEMA_VERSION = 1
CONTROL_ID = "sunrise_capture"
_ALLOWED_OPERATION = {"allow", "maintenance", "block"}
_ALLOWED_UPDATE = {"allow", "block", "required"}


class ControlPolicyError(ValueError):
    pass


@dataclass(frozen=True)
class ControlDecision:
    source: str
    operation: str
    update: str
    minimum_version: str
    update_required_now: bool
    message: str
    control_revision: int
    schema_version: int = CONTROL_SCHEMA_VERSION
    cache_ttl_seconds: int = 21600
    fallback_operation: str = "allow"
    fallback_update: str = "allow"
    error_message: str = ""


def _semver_tuple(value: str, *, allow_empty: bool = False) -> tuple[int, int, int] | None:
    text = str(value or "").strip()
    if not text and allow_empty:
        return None
    if text[:1].lower() == "v":
        text = text[1:]
    parts = text.split(".")
    if len(parts) != 3 or any(not part.isdigit() for part in parts):
        raise ControlPolicyError(f"올바르지 않은 버전 형식입니다: {value}")
    return tuple(int(part) for part in parts)  # type: ignore[return-value]


def is_version_below(current_version: str, minimum_version: str) -> bool:
    minimum = _semver_tuple(minimum_version, allow_empty=True)
    if minimum is None:
        return False
    current = _semver_tuple(current_version)
    assert current is not None
    return current < minimum


def _validated_choice(value: str, allowed: set[str], label: str) -> str:
    normalized = str(value or "").strip().lower()
    if normalized not in allowed:
        raise ControlPolicyError(f"지원하지 않는 {label} 값입니다: {value}")
    return normalized


def _positive_int(value: str, *, default: int, label: str) -> int:
    text = str(value or "").strip()
    if not text:
        return default
    try:
        result = int(text)
    except ValueError as exc:
        raise ControlPolicyError(f"{label} 값이 정수가 아닙니다.") from exc
    if result <= 0:
        raise ControlPolicyError(f"{label} 값은 1 이상이어야 합니다.")
    return result


def parse_control_text(text: str, current_version: str, *, source: str = "remote") -> ControlDecision:
    parser = ConfigParser(interpolation=None, strict=True)
    parser.optionxform = str.lower
    try:
        parser.read_string(str(text or ""))
    except Exception as exc:
        raise ControlPolicyError("control.txt를 파싱할 수 없습니다.") from exc

    if not parser.has_section("global"):
        raise ControlPolicyError("control.txt에 [global] 섹션이 없습니다.")

    global_section: Mapping[str, str] = parser["global"]
    schema_version = _positive_int(
        global_section.get("schema_version", ""),
        default=0,
        label="schema_version",
    )
    if schema_version != CONTROL_SCHEMA_VERSION:
        raise ControlPolicyError(f"지원하지 않는 Control schema입니다: {schema_version}")

    control_revision = _positive_int(
        global_section.get("control_revision", "1"),
        default=1,
        label="control_revision",
    )
    ttl = _positive_int(
        global_section.get("cache_ttl_seconds", "21600"),
        default=21600,
        label="cache_ttl_seconds",
    )
    default_operation = _validated_choice(
        global_section.get("default_operation", "allow"), _ALLOWED_OPERATION, "default_operation"
    )
    default_update = _validated_choice(
        global_section.get("default_update", "allow"), _ALLOWED_UPDATE, "default_update"
    )
    fallback_operation = _validated_choice(
        global_section.get("fallback_operation", "allow"), _ALLOWED_OPERATION, "fallback_operation"
    )
    fallback_update = _validated_choice(
        global_section.get("fallback_update", "allow"), _ALLOWED_UPDATE, "fallback_update"
    )

    product_name = f"product.{CONTROL_ID}"
    product = parser[product_name] if parser.has_section(product_name) else None
    operation = _validated_choice(
        product.get("operation", default_operation) if product is not None else default_operation,
        _ALLOWED_OPERATION,
        "operation",
    )
    update = _validated_choice(
        product.get("update", default_update) if product is not None else default_update,
        _ALLOWED_UPDATE,
        "update",
    )
    minimum_version = str(product.get("minimum_version", "") if product is not None else "").strip()
    if minimum_version:
        _semver_tuple(minimum_version)
    message = str(product.get("message", "") if product is not None else "").strip()

    return ControlDecision(
        source=source,
        operation=operation,
        update=update,
        minimum_version=minimum_version,
        update_required_now=bool(update == "required" and is_version_below(current_version, minimum_version)),
        message=message,
        control_revision=control_revision,
        schema_version=schema_version,
        cache_ttl_seconds=ttl,
        fallback_operation=fallback_operation,
        fallback_update=fallback_update,
    )


def decision_from_cache_payload(payload: Mapping[str, object], current_version: str, *, source: str = "cache") -> ControlDecision:
    try:
        schema_version = int(payload.get("schema_version", 0))
        control_revision = int(payload.get("control_revision", 0))
        ttl = int(payload.get("cache_ttl_seconds", 21600))
    except (TypeError, ValueError) as exc:
        raise ControlPolicyError("Control cache 숫자 필드가 올바르지 않습니다.") from exc
    if schema_version != CONTROL_SCHEMA_VERSION or control_revision <= 0 or ttl <= 0:
        raise ControlPolicyError("Control cache identity가 올바르지 않습니다.")
    if str(payload.get("control_id") or "") != CONTROL_ID:
        raise ControlPolicyError("Control cache 제품 식별자가 일치하지 않습니다.")

    operation = _validated_choice(str(payload.get("operation") or ""), _ALLOWED_OPERATION, "operation")
    update = _validated_choice(str(payload.get("update") or ""), _ALLOWED_UPDATE, "update")
    fallback_operation = _validated_choice(
        str(payload.get("fallback_operation") or "allow"), _ALLOWED_OPERATION, "fallback_operation"
    )
    fallback_update = _validated_choice(
        str(payload.get("fallback_update") or "allow"), _ALLOWED_UPDATE, "fallback_update"
    )
    minimum_version = str(payload.get("minimum_version") or "").strip()
    if minimum_version:
        _semver_tuple(minimum_version)

    return ControlDecision(
        source=source,
        operation=operation,
        update=update,
        minimum_version=minimum_version,
        update_required_now=bool(update == "required" and is_version_below(current_version, minimum_version)),
        message=str(payload.get("message") or "").strip(),
        control_revision=control_revision,
        schema_version=schema_version,
        cache_ttl_seconds=ttl,
        fallback_operation=fallback_operation,
        fallback_update=fallback_update,
    )


__all__ = [
    "CONTROL_ID",
    "CONTROL_SCHEMA_VERSION",
    "ControlDecision",
    "ControlPolicyError",
    "decision_from_cache_payload",
    "is_version_below",
    "parse_control_text",
]
