from __future__ import annotations

import re
from pathlib import Path
from typing import Tuple

from PySide6.QtWidgets import QApplication, QMessageBox

from .._shared import APP_DISPLAY_NAME, APP_VERSION
from ..core import app_data_dir, log_error


class UpdateCommonMixin:
    def _version_tuple(self, version_text: str) -> Tuple[int, ...]:
        found = re.findall(r"\d+", str(version_text or ""))
        values = [int(v) for v in found[:4]]
        while len(values) < 3:
            values.append(0)
        return tuple(values)

    def _current_version_tuple(self) -> Tuple[int, ...]:
        return self._version_tuple(APP_VERSION)

    def _version_display_text(self, version_text: str) -> str:
        values = list(self._version_tuple(version_text))
        if len(values) < 3:
            values += [0] * (3 - len(values))
        return ".".join(str(v) for v in values[:3])

    def _current_version_display_text(self) -> str:
        return self._version_display_text(APP_VERSION)

    def _is_allowed_update_url(self, url: str) -> bool:
        """Return True only for safe update URLs.

        Do not accept bare domains such as ``www.github.com/...`` or
        ``github.com/...``. Windows ShellExecute can interpret those values as
        file/network paths and show the phantom "www network path" error.
        Production update URLs must be full HTTPS URLs. Local HTTP is allowed
        only for controlled update testing on localhost/127.0.0.1.
        """
        text = str(url or "").strip()
        if not text:
            return False
        if re.match(r"^(www\.|github\.com/|peter-msk\.github\.io/)", text, re.IGNORECASE):
            return False
        try:
            from urllib.parse import urlparse
            parsed = urlparse(text)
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

    def _safe_update_url_error_text(self, label: str, url: str) -> str:
        url = str(url or "").strip()
        if re.match(r"^(www\.|github\.com/|peter-msk\.github\.io/)", url, re.IGNORECASE):
            return f"{label} 값이 https:// 없이 시작합니다. 전체 HTTPS 주소로 작성해야 합니다: {url}"
        return f"{label}은 전체 HTTPS 주소여야 합니다. 테스트용 localhost/127.0.0.1만 HTTP를 허용합니다: {url}"

    def _copy_text_to_clipboard(self, text: str) -> bool:
        try:
            QApplication.clipboard().setText(str(text or ""))
            return True
        except Exception as e:
            log_error(f"clipboard copy failed: {e}")
            return False

    def _show_update_url_copy_result(self, url: str):
        if self._copy_text_to_clipboard(url):
            QMessageBox.information(
                self,
                APP_DISPLAY_NAME,
                "다운로드 주소를 클립보드에 복사했습니다.\n\n"
                "브라우저 주소창에 붙여넣어 열 수 있습니다.\n\n"
                f"{url}"
            )
        else:
            QMessageBox.information(
                self,
                APP_DISPLAY_NAME,
                "자동으로 브라우저를 열지 않았습니다. 아래 주소를 직접 복사해 사용하세요.\n\n"
                f"{url}"
            )

    def _updates_dir(self) -> Path:
        path = app_data_dir() / "Updates"
        path.mkdir(parents=True, exist_ok=True)
        return path

    def _format_bytes(self, value: float) -> str:
        try:
            value = float(value)
        except Exception:
            value = 0.0
        units = ["B", "KB", "MB", "GB"]
        idx = 0
        while value >= 1024 and idx < len(units) - 1:
            value /= 1024.0
            idx += 1
        if idx == 0:
            return f"{int(value)} {units[idx]}"
        return f"{value:.1f} {units[idx]}"


__all__ = ["UpdateCommonMixin"]
