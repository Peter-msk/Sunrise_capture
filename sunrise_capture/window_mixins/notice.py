from __future__ import annotations

import hashlib
import urllib.error
from typing import Any, Dict, Optional

from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QMessageBox, QSystemTrayIcon

from .._shared import APP_DISPLAY_NAME, NOTICE_CHECK_INTERVAL_MINUTES_DEFAULT, PRODUCT_ID
from ..core import log_error, save_settings
from ..modules.update.network_worker import UpdateNoticeFetchThread, fetch_notice_payload


class NoticeMixin:
    def _fetch_external_notice_payload(self, override_url: Optional[str] = None) -> Dict[str, str]:
        """Fetch optional public notice body from notice.txt/notice.md/notice.json.

        운영자가 latest.json을 바꾸지 않고도 GitHub Pages의
        notice.txt 또는 notice.md만 수정해 공지 본문을 갱신할 수 있습니다.
        공지 본문 변경을 감지할 수 있도록 notice_id/title/body
        형태의 JSON도 허용하고, 공지 서명 계산에 필요한 값을 반환합니다.
        """
        url = str(override_url or getattr(self.settings, "notice_info_url", "") or "").strip()
        if not url:
            return {}
        if not self._is_allowed_update_url(url):
            log_error(self._safe_update_url_error_text("notice_info_url", url))
            return {}

        try:
            return fetch_notice_payload(url)
        except urllib.error.HTTPError as e:
            # 404 means the optional notice file has not been published yet.
            if getattr(e, "code", None) != 404:
                log_error(f"external notice fetch failed: HTTP {getattr(e, 'code', '')} {e}")
            return {}
        except Exception as e:
            log_error(f"external notice fetch failed: {e}")
            return {}

    def start_notice_polling_timer(self):
        """Start periodic notice refresh. Default interval: 60 minutes."""
        try:
            if getattr(self, "notice_timer", None):
                self.notice_timer.stop()
                self.notice_timer.deleteLater()
                self.notice_timer = None
        except Exception as exc:
            log_error(f"nonfatal main_window_update.py:212: {exc}")
        if not getattr(self.settings, "check_updates_on_startup", True):
            return

        try:
            minutes = int(getattr(self.settings, "notice_check_interval_minutes", NOTICE_CHECK_INTERVAL_MINUTES_DEFAULT) or NOTICE_CHECK_INTERVAL_MINUTES_DEFAULT)
        except Exception:
            minutes = NOTICE_CHECK_INTERVAL_MINUTES_DEFAULT
        minutes = max(15, min(1440, minutes))

        timer = QTimer(self)
        timer.setInterval(minutes * 60 * 1000)
        timer.timeout.connect(lambda: self.refresh_notices(show_message=False))
        timer.start()
        self.notice_timer = timer
        log_error(f"notice polling timer started: {minutes} minutes")

    def _fetch_notice_info(self) -> Dict[str, Any]:
        """Fetch the public notice directly from the configured notice URL.

        Notice lookup is intentionally independent from ``latest.json`` and
        installer manifest validation. Update checks remain strict in
        :meth:`_fetch_update_info`.
        """
        external_notice_payload = self._fetch_external_notice_payload()
        external_notice = str(external_notice_payload.get("text") or "").strip()
        if not external_notice:
            raise ValueError("notice 파일에서 표시할 공지사항을 불러오지 못했습니다.")

        return {
            "version": "",
            "product_id": PRODUCT_ID,
            "package_kind": "",
            "download_url": "",
            "download_file_name": "",
            "file_size_bytes": 0,
            "release_url": "",
            "sha256": "",
            "release_notes": "",
            "notice_text": external_notice,
            "notice_id": str(external_notice_payload.get("notice_id") or "").strip(),
            "notice_title": str(external_notice_payload.get("title") or "").strip(),
            "notice_url": str(
                external_notice_payload.get("source_url")
                or getattr(self.settings, "notice_info_url", "")
                or ""
            ).strip(),
            "notice_source": "notice_info_url",
            "raw": {},
        }

    def _notice_info_from_payload(self, external_notice_payload: Dict[str, str]) -> Dict[str, Any]:
        external_notice = str(external_notice_payload.get("text") or "").strip()
        if not external_notice:
            raise ValueError("notice 파일에서 표시할 공지사항을 불러오지 못했습니다.")
        return {
            "version": "",
            "product_id": PRODUCT_ID,
            "package_kind": "",
            "download_url": "",
            "download_file_name": "",
            "file_size_bytes": 0,
            "release_url": "",
            "sha256": "",
            "release_notes": "",
            "notice_text": external_notice,
            "notice_id": str(external_notice_payload.get("notice_id") or "").strip(),
            "notice_title": str(external_notice_payload.get("title") or "").strip(),
            "notice_url": str(
                external_notice_payload.get("source_url")
                or getattr(self.settings, "notice_info_url", "")
                or ""
            ).strip(),
            "notice_source": "notice_info_url",
            "raw": {},
        }

    def _format_notice_text(self, info: Dict[str, Any]) -> str:
        latest_version = str(info.get("version") or "").strip()
        notes = str(info.get("notice_text") or info.get("release_notes") or "").strip()
        notice_title = str(info.get("notice_title") or "").strip()
        if not latest_version:
            if notes:
                return (notice_title or "공지사항") + "\n\n" + notes
            return "공지사항 정보를 확인하지 못했습니다."
        title = f"{self._version_display_text(latest_version)} 버전이 업데이트 되었습니다."
        if self._version_tuple(latest_version) <= self._current_version_tuple():
            title = f"현재 최신 버전입니다. 최신 버전: {self._version_display_text(latest_version)}"
        if notice_title and self._version_tuple(latest_version) <= self._current_version_tuple():
            title = notice_title
        if notes:
            return title + "\n\n" + notes
        return title

    def _normalize_notice_text_for_signature(self, text: str) -> str:
        """Normalize text so insignificant newline differences do not create a new notice."""
        lines = [line.rstrip() for line in str(text or "").replace("\r\n", "\n").replace("\r", "\n").split("\n")]
        normalized = "\n".join(lines).strip()
        return normalized

    def _notice_signature(self, info: Dict[str, Any]) -> str:
        """Return a stable signature for one notice body.

        notice.json의 notice_id가 있으면 그것을 우선 사용합니다. notice.txt/md처럼
        별도 ID가 없으면 공지 본문을 정규화한 뒤 SHA256으로 계산합니다.
        """
        notice_id = str(info.get("notice_id") or "").strip()
        if notice_id:
            return "id:" + notice_id
        text = str(info.get("notice_text") or info.get("release_notes") or "").strip()
        text = self._normalize_notice_text_for_signature(text)
        if not text:
            return ""
        source = str(info.get("notice_source") or "").strip()
        version = self._version_display_text(str(info.get("version") or ""))
        digest_src = (source + "\n" + version + "\n" + text).encode("utf-8", errors="replace")
        return "sha256:" + hashlib.sha256(digest_src).hexdigest()

    def _show_notice_changed_tray_message(self, title: str = "공지사항이 업데이트되었습니다.") -> bool:
        try:
            if hasattr(self, "tray") and self.tray:
                self.tray.showMessage(
                    APP_DISPLAY_NAME,
                    title,
                    QSystemTrayIcon.Information,
                    4500,
                )
                return True
        except Exception as e:
            log_error(f"notice changed tray notification failed: {e}")
        return False

    def _apply_notice_info(self, info: Dict[str, Any], from_startup: bool = False, show_message: bool = False):
        latest_version = str(info.get("version") or "").strip()
        text = self._format_notice_text(info)
        is_newer = bool(latest_version) and self._version_tuple(latest_version) > self._current_version_tuple()
        try:
            if hasattr(self, "notice_title_label"):
                self.notice_title_label.setText("새 업데이트 공지" if is_newer else "공지사항")
            if hasattr(self, "notice_message_label"):
                self.notice_message_label.setText(text.split("\n", 1)[0])
            if hasattr(self, "notice_page_title"):
                self.notice_page_title.setText(text.split("\n", 1)[0])
            if hasattr(self, "notice_page_body"):
                self.notice_page_body.setPlainText(text)
        except Exception as e:
            log_error(f"notice ui update failed: {e}")

        settings_changed = False
        version_notification_shown = False

        # 실행 중 새 버전 공지는 버전별 1회만 Windows 트레이 알림으로 표시합니다.
        if is_newer and latest_version and getattr(self.settings, "last_notice_version", "") != latest_version:
            try:
                if hasattr(self, "tray") and self.tray:
                    self.tray.showMessage(
                        APP_DISPLAY_NAME,
                        f"{self._version_display_text(latest_version)} 버전이 업데이트 되었습니다.",
                        QSystemTrayIcon.Information,
                        4500,
                    )
                    version_notification_shown = True
            except Exception as e:
                log_error(f"notice tray notification failed: {e}")
            try:
                self.settings.last_notice_version = latest_version
                settings_changed = True
            except Exception as e:
                log_error(f"notice version save failed: {e}")

        # notice.txt/notice.md/release_notes 내용이 바뀌면 같은 공지에 대해 1회만 알림 표시.
        # 단, 앱을 새로 설치한 직후처럼 이전 서명이 없을 때는 현재 공지를 기준값으로 저장만 하여
        # 첫 실행 알림 폭주를 막습니다. 새 버전 알림이 이미 떴을 때도 일반 공지 알림은 중복 표시하지 않습니다.
        signature = self._notice_signature(info)
        if signature:
            previous_signature = str(getattr(self.settings, "last_notice_signature", "") or "")
            if not previous_signature:
                self.settings.last_notice_signature = signature
                settings_changed = True
            elif previous_signature != signature:
                if not version_notification_shown:
                    self._show_notice_changed_tray_message("공지사항이 업데이트되었습니다.")
                self.settings.last_notice_signature = signature
                settings_changed = True

        if settings_changed:
            try:
                save_settings(self.settings)
            except Exception as e:
                log_error(f"notice state save failed: {e}")

        if show_message:
            try:
                QMessageBox.information(self, APP_DISPLAY_NAME, "공지사항을 갱신했습니다.")
            except Exception as exc:
                log_error(f"nonfatal main_window_update.py:411: {exc}")

    def _set_notice_refresh_busy(self, busy: bool) -> None:
        for name in ("notice_refresh_btn", "notice_refresh"):
            try:
                button = getattr(self, name, None)
                if button is not None:
                    button.setEnabled(not busy)
            except Exception as exc:
                log_error(f"notice refresh button state failed: {exc}")

    def _notice_refresh_failed(self, message: str, show_message: bool = False) -> None:
        safe_message = str(message or "알 수 없는 오류")
        log_error(f"notice refresh failed: {safe_message}")
        try:
            if hasattr(self, "notice_message_label"):
                self.notice_message_label.setText(f"공지사항 확인 실패: {safe_message}")
            if hasattr(self, "notice_page_body"):
                self.notice_page_body.setPlainText(f"공지사항을 확인하지 못했습니다.\n\n{safe_message}")
        except Exception as exc:
            log_error(f"nonfatal notice UI error: {exc}")
        if show_message:
            try:
                QMessageBox.warning(self, APP_DISPLAY_NAME, f"공지사항 확인 중 오류가 발생했습니다.\n\n{safe_message}")
            except Exception as exc:
                log_error(f"notice refresh error dialog failed: {exc}")

    def _notice_fetch_completed(self, worker, payload: object, show_message: bool) -> None:
        if worker is not getattr(self, "_notice_fetch_worker", None):
            return
        try:
            data = payload if isinstance(payload, dict) else {}
            info = self._notice_info_from_payload(dict(data.get("notice") or {}))
            self._apply_notice_info(info, show_message=show_message)
        except Exception as exc:
            self._notice_refresh_failed(str(exc), show_message=show_message)

    def _notice_fetch_failed(self, worker, message: str, show_message: bool) -> None:
        if worker is getattr(self, "_notice_fetch_worker", None):
            self._notice_refresh_failed(message, show_message=show_message)

    def _notice_fetch_finished(self, worker) -> None:
        if getattr(self, "_notice_fetch_worker", None) is worker:
            self._notice_fetch_worker = None
        self._set_notice_refresh_busy(False)
        try:
            worker.deleteLater()
        except Exception as exc:
            log_error(f"notice fetch worker cleanup failed: {exc}")

    def _start_notice_refresh(self, show_message: bool = False) -> None:
        active = getattr(self, "_notice_fetch_worker", None)
        if active is not None and active.isRunning():
            if show_message:
                QMessageBox.information(self, APP_DISPLAY_NAME, "공지사항을 이미 확인하고 있습니다.")
            return

        url = str(getattr(self.settings, "notice_info_url", "") or "").strip()
        if not url:
            self._notice_refresh_failed("공지사항 URL이 설정되어 있지 않습니다.", show_message=show_message)
            return
        if not self._is_allowed_update_url(url):
            self._notice_refresh_failed(
                self._safe_update_url_error_text("notice_info_url", url),
                show_message=show_message,
            )
            return

        worker = UpdateNoticeFetchThread(notice_url=url, mode="notice", parent=self)
        self._notice_fetch_worker = worker
        self._set_notice_refresh_busy(True)
        try:
            worker.completed.connect(
                lambda payload, w=worker, sm=bool(show_message): self._notice_fetch_completed(w, payload, sm)
            )
            worker.failed.connect(
                lambda message, w=worker, sm=bool(show_message): self._notice_fetch_failed(w, str(message), sm)
            )
            worker.finished.connect(lambda w=worker: self._notice_fetch_finished(w))
            worker.start()
        except Exception as exc:
            self._notice_fetch_finished(worker)
            self._notice_refresh_failed(str(exc), show_message=show_message)

    def _refresh_notices_sync(self, show_message: bool = False) -> None:
        """Synchronous compatibility path for diagnostics; UI uses the worker."""
        try:
            info = self._fetch_notice_info()
            self._apply_notice_info(info, show_message=show_message)
        except Exception as exc:
            self._notice_refresh_failed(str(exc), show_message=show_message)

    def refresh_notices(self, show_message: bool = False):
        """notice.txt/notice.md/notice.json을 GUI를 막지 않고 조회합니다."""
        self._start_notice_refresh(show_message=show_message)

    def refresh_notices_on_startup(self):
        """프로그램 시작/재시작/PC 재시작 후 1회 공지사항만 확인합니다."""
        if not str(getattr(self.settings, "notice_info_url", "") or "").strip():
            return
        if not getattr(self.settings, "check_updates_on_startup", True):
            return
        self.refresh_notices(show_message=False)


__all__ = ["NoticeMixin"]
