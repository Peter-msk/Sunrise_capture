from __future__ import annotations

"""Bounded network reads used by the non-blocking notice/update check flow."""

import json
import urllib.error
import urllib.request
from typing import Any

from PySide6.QtCore import QThread, Signal

from ..._shared import APP_NAME, APP_VERSION, PRODUCT_ID
from .manifest import normalize_update_manifest
from .url_policy import is_allowed_final_update_url, is_allowed_update_url

LATEST_JSON_MAX_BYTES = 1024 * 1024
NOTICE_MAX_BYTES = 256 * 1024
NETWORK_TIMEOUT_SECONDS = 10


def _is_allowed_final_url(source_url: str, final_url: str) -> bool:
    # Never allow an HTTPS endpoint to downgrade to HTTP, or a public endpoint
    # to redirect into localhost. HTTP localhost remains available only for the
    # explicitly supported local development flow.
    return is_allowed_final_update_url(source_url, final_url)


def _read_bounded(url: str, *, max_bytes: int, timeout: int = NETWORK_TIMEOUT_SECONDS) -> bytes:
    url = str(url or "").strip()
    if not is_allowed_update_url(url):
        raise ValueError("보안을 위해 네트워크 주소는 전체 HTTPS 주소여야 합니다.")
    request = urllib.request.Request(
        url,
        headers={"User-Agent": f"{APP_NAME}/{APP_VERSION}"},
    )
    with urllib.request.urlopen(request, timeout=timeout) as response:
        headers = getattr(response, "headers", None)
        try:
            declared_length = int((headers or {}).get("Content-Length") or 0)
        except (TypeError, ValueError):
            declared_length = 0
        if declared_length > max_bytes:
            raise ValueError("네트워크 응답이 허용된 크기 제한을 초과합니다.")

        # urllib follows redirects by default. Validate the final URL as well
        # so a trusted manifest endpoint cannot silently hand off to an unsafe
        # scheme or a bare Windows/network-path value.
        final_url = str(getattr(response, "geturl", lambda: url)() or url)
        if not _is_allowed_final_url(url, final_url):
            raise ValueError("리디렉션된 네트워크 주소가 허용 정책과 일치하지 않습니다.")
        raw = response.read(max_bytes + 1)
    if len(raw) > max_bytes:
        raise ValueError("네트워크 응답이 허용된 크기 제한을 초과합니다.")
    return raw


def fetch_json_document(url: str) -> dict[str, Any]:
    raw = _read_bounded(url, max_bytes=LATEST_JSON_MAX_BYTES)
    data = json.loads(raw.decode("utf-8-sig"))
    if not isinstance(data, dict):
        raise ValueError("latest.json root must be object")
    return data


def parse_notice_payload(raw: bytes, source_url: str) -> dict[str, str]:
    text = bytes(raw).decode("utf-8-sig", errors="replace").strip()
    if not text:
        return {}
    if text.startswith("{"):
        try:
            data = json.loads(text)
            if isinstance(data, dict):
                body = ""
                for key in ("notice", "message", "body", "content", "release_notes", "notes"):
                    value = str(data.get(key) or "").strip()
                    if value:
                        body = value
                        break
                if body:
                    return {
                        "text": body,
                        "notice_id": str(
                            data.get("notice_id")
                            or data.get("id")
                            or data.get("notice_version")
                            or ""
                        ).strip(),
                        "title": str(data.get("title") or "").strip(),
                        "source_url": str(source_url),
                        "source_type": "json",
                    }
        except (TypeError, ValueError):
            # A text notice beginning with a brace is still valid plain text.
            pass
    return {
        "text": text,
        "notice_id": "",
        "title": "",
        "source_url": str(source_url),
        "source_type": "text",
    }


def fetch_notice_payload(url: str) -> dict[str, str]:
    try:
        raw = _read_bounded(url, max_bytes=NOTICE_MAX_BYTES, timeout=8)
    except urllib.error.HTTPError as exc:
        if getattr(exc, "code", None) == 404:
            return {}
        raise
    return parse_notice_payload(raw, str(url).strip())


class UpdateNoticeFetchThread(QThread):
    """Fetch latest.json and/or notice content away from the GUI thread."""

    completed = Signal(object)
    failed = Signal(str)

    def __init__(
        self,
        *,
        latest_url: str = "",
        notice_url: str = "",
        mode: str = "update",
        parent=None,
    ) -> None:
        super().__init__(parent)
        self.latest_url = str(latest_url or "").strip()
        self.notice_url = str(notice_url or "").strip()
        self.mode = str(mode or "update").strip().lower()

    def cancel(self) -> None:
        self.requestInterruption()

    def run(self) -> None:  # noqa: D401 - QThread entry point.
        try:
            if self.mode == "notice":
                notice = fetch_notice_payload(self.notice_url)
                if not self.isInterruptionRequested():
                    self.completed.emit({"notice": notice})
                return

            latest = fetch_json_document(self.latest_url)
            if self.isInterruptionRequested():
                return

            # Reject an invalid installer manifest before touching an optional
            # notice endpoint.  This keeps malformed update metadata fail-closed
            # and prevents an unnecessary second network request.
            manifest = normalize_update_manifest(
                latest,
                expected_product_id=PRODUCT_ID,
            )
            notice_url = str(
                manifest.get("notice_url")
                or self.notice_url
                or ""
            ).strip()
            notice: dict[str, str] = {}
            if notice_url and is_allowed_update_url(notice_url):
                try:
                    notice = fetch_notice_payload(notice_url)
                except Exception:
                    # Notice content is optional; update manifest validation is
                    # handled by the GUI callback and remains authoritative.
                    notice = {}
            if not self.isInterruptionRequested():
                self.completed.emit({"latest": latest, "notice": notice})
        except Exception as exc:
            if not self.isInterruptionRequested():
                self.failed.emit(str(exc))


__all__ = [
    "LATEST_JSON_MAX_BYTES",
    "NOTICE_MAX_BYTES",
    "NETWORK_TIMEOUT_SECONDS",
    "UpdateNoticeFetchThread",
    "fetch_json_document",
    "fetch_notice_payload",
    "parse_notice_payload",
]
