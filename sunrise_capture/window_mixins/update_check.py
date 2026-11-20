from __future__ import annotations

import re
import traceback
from typing import Any, Dict, Optional

from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QApplication, QMessageBox

from .._shared import APP_DISPLAY_NAME, APP_VERSION, PRODUCT_ID
from ..core import log_error
from ..modules.update.manifest import MAX_UPDATE_DOWNLOAD_BYTES, normalize_update_manifest
from ..modules.update.network_worker import UpdateNoticeFetchThread, fetch_json_document


class UpdateCheckMixin:
    def _fetch_latest_json_document(self) -> Dict[str, Any]:
        """Fetch latest.json once without applying update-only schema rules."""
        url = str(getattr(self.settings, "update_info_url", "") or "").strip()
        if not url:
            raise ValueError(
                "업데이트 정보 URL이 설정되어 있지 않습니다. 설정 화면의 '업데이트 정보 URL'에 latest.json 주소를 입력하세요."
            )
        if not self._is_allowed_update_url(url):
            raise ValueError("보안을 위해 업데이트 정보 URL은 HTTPS 주소만 허용합니다. 테스트용 localhost는 예외입니다.")

        return fetch_json_document(url)

    def _fetch_update_info(self) -> Dict[str, Any]:
        """Fetch and strictly validate an installer update manifest."""
        data = self._fetch_latest_json_document()
        # Validate the installer manifest before following any optional notice
        # endpoint.  Invalid update metadata must fail closed without causing
        # a second network request.
        info = self._build_update_info(data)
        external_notice_payload = self._fetch_external_notice_payload(
            str(info.get("notice_url") or "").strip() or None
        )
        if not external_notice_payload:
            return info
        return self._build_update_info(data, external_notice_payload)

    def _build_update_info(
        self,
        data: Dict[str, Any],
        external_notice_payload: Optional[Dict[str, str]] = None,
    ) -> Dict[str, Any]:
        """Normalize one fetched manifest on the GUI thread without I/O."""
        manifest = normalize_update_manifest(
            data,
            expected_product_id=PRODUCT_ID,
            expected_package_kind="installer",
            max_download_bytes=MAX_UPDATE_DOWNLOAD_BYTES,
        )
        latest_version = manifest["version"]
        manifest_product_id = manifest["product_id"]
        package_kind = manifest["package_kind"]
        download_url = manifest["download_url"]
        download_file_name = manifest["download_file_name"]
        file_size_bytes = manifest["file_size_bytes"]
        release_url = manifest["release_url"]
        sha256 = manifest["sha256"]
        notes = manifest["release_notes"]
        notice_url = manifest["notice_url"]
        external_notice_payload = dict(external_notice_payload or {})
        external_notice = str(external_notice_payload.get("text") or "").strip()

        if download_url and not self._is_allowed_update_url(download_url):
            raise ValueError(self._safe_update_url_error_text("download_url", download_url))
        if release_url and not self._is_allowed_update_url(release_url):
            log_error(self._safe_update_url_error_text("release_url", release_url))
            release_url = ""

        return {
            "version": latest_version,
            "product_id": manifest_product_id or PRODUCT_ID,
            "package_kind": package_kind,
            "download_url": download_url,
            "download_file_name": download_file_name,
            "file_size_bytes": file_size_bytes,
            "release_url": release_url,
            "sha256": sha256,
            "release_notes": notes,
            "notice_text": external_notice,
            "notice_id": str(external_notice_payload.get("notice_id") or "").strip(),
            "notice_title": str(external_notice_payload.get("title") or "").strip(),
            "notice_url": str(external_notice_payload.get("source_url") or notice_url or getattr(self.settings, "notice_info_url", "") or "").strip(),
            "notice_source": "notice_info_url" if external_notice else "latest_json",
            "raw": data,
        }

    def _present_update_info(self, info: Dict[str, Any], *, silent: bool, auto_install: bool) -> None:
        latest_version = info["version"]
        is_newer = self._version_tuple(latest_version) > self._current_version_tuple()
        try:
            self._apply_notice_info(info)
        except Exception as exc:
            log_error(f"nonfatal update notice application failed: {exc}")

        if not is_newer:
            if getattr(self, "_control_requires_update_now", False):
                QMessageBox.warning(
                    self,
                    APP_DISPLAY_NAME,
                    "현재 버전은 Sunrise Control의 최소 지원 버전보다 낮지만 "
                    "업데이트 서버에서 설치 가능한 신규 버전을 확인하지 못했습니다.\n\n"
                    "프로그램을 종료합니다. 잠시 후 다시 실행해 주세요.",
                )
                self._exit_for_mandatory_update_gate()
                return
            if not silent:
                QMessageBox.information(
                    self,
                    APP_DISPLAY_NAME,
                    f"현재 최신 버전을 사용 중입니다.\n\n현재 버전: {self._current_version_display_text()}\n최신 버전: {self._version_display_text(latest_version)}",
                )
            return
        # A discovered new version always enters the same mandatory two-outcome
        # gate: update now, or close the dialog and exit the application.
        self._show_update_available_mandatory(info)

    def _update_check_completed(self, worker, payload: object, *, silent: bool, auto_install: bool) -> None:
        if worker is not getattr(self, "_update_check_worker", None):
            return
        try:
            data = payload if isinstance(payload, dict) else {}
            latest = data.get("latest")
            if not isinstance(latest, dict):
                raise ValueError("latest.json 응답이 올바른 객체가 아닙니다.")
            info = self._build_update_info(latest, dict(data.get("notice") or {}))
            self._present_update_info(info, silent=silent, auto_install=auto_install)
        except Exception as exc:
            self._update_check_failed(worker, str(exc), silent=silent)

    def _update_check_failed(self, worker, message: str, *, silent: bool) -> None:
        if worker is not getattr(self, "_update_check_worker", None):
            return
        # Keep user-configured endpoints and worker internals out of the
        # user-visible log; the logging layer also redacts URL-like text.
        log_error(f"update check failed: {message}")
        if getattr(self, "_control_requires_update_now", False):
            QMessageBox.warning(
                self,
                APP_DISPLAY_NAME,
                "이 버전은 Sunrise Control 정책상 업데이트가 필요하지만 "
                "업데이트 정보를 확인하지 못했습니다.\n\n"
                "프로그램을 종료합니다. 네트워크 연결 후 다시 실행해 주세요.",
            )
            self._exit_for_mandatory_update_gate()
            return
        if not silent:
            QMessageBox.warning(
                self,
                APP_DISPLAY_NAME,
                f"업데이트 확인 중 오류가 발생했습니다.\n\n{message}\n\n"
                "URL, 인터넷 연결, latest.json 형식을 확인해 주세요.",
            )

    def _update_check_finished(self, worker) -> None:
        if getattr(self, "_update_check_worker", None) is worker:
            self._update_check_worker = None
        try:
            worker.deleteLater()
        except Exception as exc:
            log_error(f"update check worker cleanup failed: {exc}")

    def check_for_updates(self, silent: bool = False, auto_install: Optional[bool] = None):
        """Check latest.json asynchronously so a slow endpoint cannot freeze the UI."""
        if str(getattr(self, "_control_update_policy", "allow") or "allow") == "block":
            if not silent:
                QMessageBox.information(
                    self,
                    APP_DISPLAY_NAME,
                    "현재 Sunrise Control 정책에 따라 업데이트 기능이 일시적으로 비활성화되어 있습니다.",
                )
            return
        if getattr(self, "_update_in_progress", False):
            if not silent:
                QMessageBox.information(self, APP_DISPLAY_NAME, "이미 업데이트가 진행 중입니다.")
            return
        active = getattr(self, "_update_check_worker", None)
        if active is not None and active.isRunning():
            if not silent:
                QMessageBox.information(self, APP_DISPLAY_NAME, "업데이트 정보를 이미 확인하고 있습니다.")
            return

        if auto_install is None:
            # Explicit user actions keep the check -> download -> verify ->
            # installer flow. Startup checks remain notice-only.
            auto_install = True if not silent else False

        update_url = str(getattr(self.settings, "update_info_url", "") or "").strip()
        if not update_url:
            if getattr(self, "_control_requires_update_now", False):
                QMessageBox.warning(
                    self, APP_DISPLAY_NAME,
                    "Sunrise Control 정책상 업데이트가 필요하지만 업데이트 정보 URL이 없습니다.\n\n"
                    "프로그램을 종료합니다.",
                )
                self._exit_for_mandatory_update_gate()
                return
            if silent:
                return
            QMessageBox.information(
                self,
                APP_DISPLAY_NAME,
                "업데이트 정보 URL이 설정되어 있지 않습니다.\n\n"
                "GitHub Pages의 latest.json 주소를 설정 화면의 '업데이트 정보 URL'에 입력하세요.",
            )
            self.open_settings()
            return
        if not self._is_allowed_update_url(update_url):
            message = self._safe_update_url_error_text("update_info_url", update_url)
            log_error(message)
            if getattr(self, "_control_requires_update_now", False):
                QMessageBox.warning(
                    self, APP_DISPLAY_NAME,
                    "Sunrise Control 정책상 업데이트가 필요하지만 업데이트 주소가 안전정책을 통과하지 못했습니다.\n\n"
                    "프로그램을 종료합니다.",
                )
                self._exit_for_mandatory_update_gate()
                return
            if not silent:
                QMessageBox.warning(self, APP_DISPLAY_NAME, message)
            return

        notice_url = str(getattr(self.settings, "notice_info_url", "") or "").strip()
        worker = UpdateNoticeFetchThread(
            latest_url=update_url,
            notice_url=notice_url,
            mode="update",
            parent=self,
        )
        self._update_check_worker = worker
        try:
            worker.completed.connect(
                lambda payload, w=worker, sl=bool(silent), ai=bool(auto_install): self._update_check_completed(
                    w, payload, silent=sl, auto_install=ai
                )
            )
            worker.failed.connect(
                lambda message, w=worker, sl=bool(silent): self._update_check_failed(w, str(message), silent=sl)
            )
            worker.finished.connect(lambda w=worker: self._update_check_finished(w))
            worker.start()
        except Exception as exc:
            self._update_check_failed(worker, str(exc), silent=silent)
            self._update_check_finished(worker)

    def _exit_for_mandatory_update_gate(self) -> None:
        """Hide all normal entry points and terminate through the existing safe quit path."""
        try:
            self.setEnabled(False)
            self.hide()
        except Exception:
            pass
        try:
            if getattr(self, "tray", None):
                self.tray.hide()
        except Exception:
            pass
        # quit_app performs worker/recording cleanup. Retry briefly if a worker
        # was still completing when the modal update dialog closed.
        QTimer.singleShot(0, self.quit_app)
        QTimer.singleShot(900, self.quit_app)
        QTimer.singleShot(2200, QApplication.quit)

    def _show_update_available_mandatory(self, info: Dict[str, Any]):
        latest_version = info.get("version", "")
        sha256 = info.get("sha256", "")
        notes = str(info.get("notice_text") or info.get("release_notes") or "").strip()

        msg = (
            f"새 버전이 있습니다.\n\n"
            f"현재 버전: {APP_VERSION}\n"
            f"최신 버전: {latest_version}\n\n"
        )
        if notes:
            msg += f"변경 내용:\n{notes[:900]}\n\n"
        if sha256:
            msg += f"SHA256:\n{sha256}\n\n"
        msg += (
            "업데이트를 진행하면 설치파일을 다운로드하고 SHA256 검증 후 "
            "현재 프로그램을 자동 종료한 다음 설치를 시작합니다.\n\n"
            "이 창을 닫으면 Sunrise Capture가 종료됩니다."
        )

        box = QMessageBox(self)
        box.setWindowTitle(f"{APP_DISPLAY_NAME} 업데이트")
        box.setIcon(QMessageBox.Information)
        box.setText(msg)
        update_btn = box.addButton("업데이트 진행", QMessageBox.AcceptRole)
        box.addButton("닫기", QMessageBox.RejectRole)
        box.setDefaultButton(update_btn)
        box.exec()

        if box.clickedButton() == update_btn:
            self._confirm_and_run_auto_update(info, silent=False, confirmed=True)
            return
        self._exit_for_mandatory_update_gate()

    def _confirm_and_run_auto_update(self, info: Dict[str, Any], silent: bool = False, confirmed: bool = False):
        download_url = str(info.get("download_url") or "").strip()
        latest_version = str(info.get("version") or "").strip()
        sha256 = str(info.get("sha256") or "").strip().lower()
        notes = str(info.get("notice_text") or info.get("release_notes") or "").strip()

        if not download_url:
            if silent:
                log_error("auto update blocked: missing download_url")
                if getattr(self, "_control_requires_update_now", False):
                    self._exit_for_mandatory_update_gate()
                return
            QMessageBox.warning(self, APP_DISPLAY_NAME, "download_url이 없어 자동 업데이트를 진행할 수 없습니다.")
            if getattr(self, "_control_requires_update_now", False):
                self._exit_for_mandatory_update_gate()
            return

        if not re.fullmatch(r"[0-9a-fA-F]{64}", sha256 or ""):
            if silent:
                log_error("auto update blocked: missing or invalid sha256")
                if getattr(self, "_control_requires_update_now", False):
                    self._exit_for_mandatory_update_gate()
                return
            QMessageBox.warning(
                self,
                APP_DISPLAY_NAME,
                "자동 업데이트를 진행할 수 없습니다.\n\n"
                "latest.json의 sha256 값이 없거나 올바르지 않습니다.\n"
                "자동 업데이트는 다운로드 파일의 SHA256 검증이 반드시 필요합니다."
            )
            if getattr(self, "_control_requires_update_now", False):
                self._exit_for_mandatory_update_gate()
            return

        if not silent and not confirmed:
            # Compatibility path for direct internal callers. User-facing new
            # version discovery goes through _show_update_available_mandatory().
            self._show_update_available_mandatory(info)
            return

        try:
            self._update_in_progress = True
            self._start_update_download(info, silent=silent, allow_cancel=not confirmed)
        except Exception as e:
            self._update_in_progress = False
            log_error(f"auto update setup failed: {e}\n{traceback.format_exc()}")
            if not silent:
                QMessageBox.warning(self, APP_DISPLAY_NAME, f"자동 업데이트를 시작하지 못했습니다.\n\n{e}")
            if getattr(self, "_control_requires_update_now", False):
                self._exit_for_mandatory_update_gate()


__all__ = ["UpdateCheckMixin"]
