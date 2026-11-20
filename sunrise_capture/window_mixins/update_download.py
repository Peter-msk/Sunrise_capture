from __future__ import annotations

import re
import traceback
from pathlib import Path
from typing import Any, Dict

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QMessageBox, QProgressDialog

from .._shared import APP_DISPLAY_NAME, APP_NAME, APP_VERSION
from ..core import log_error
from ..modules.update.manifest import MAX_UPDATE_DOWNLOAD_BYTES
from ..modules.update.download_worker import UpdateDownloadThread


class UpdateDownloadMixin:
    def _start_update_download(self, info: Dict[str, Any], *, silent: bool = False, allow_cancel: bool = True) -> None:
        """Start installer download without blocking the Qt GUI thread."""
        active = getattr(self, "_update_download_worker", None)
        if active is not None and active.isRunning():
            raise RuntimeError("이미 업데이트 설치파일을 다운로드하고 있습니다.")

        download_url = str(info.get("download_url") or "").strip()
        latest_version = re.sub(
            r"[^0-9A-Za-z._-]+", "_", str(info.get("version") or "latest")
        ).strip("_") or "latest"
        expected_sha = str(info.get("sha256") or "").strip().lower()
        declared_name = str(info.get("download_file_name") or "").strip()
        suffix_source = declared_name or download_url.split("?")[0]
        suffix = Path(suffix_source).suffix.lower()
        if suffix not in (".exe", ".msi"):
            suffix = ".exe"

        out_dir = self._updates_dir()
        out_path = out_dir / f"SunriseCapture_Setup_{latest_version}{suffix}"
        tmp_path = out_dir / f"{out_path.name}.download"

        progress = QProgressDialog("업데이트 설치파일을 준비하는 중입니다...", "취소" if allow_cancel else None, 0, 100, self)
        progress.setWindowTitle(f"{APP_DISPLAY_NAME} 업데이트")
        progress.setWindowModality(Qt.ApplicationModal)
        progress.setMinimumDuration(0)
        progress.setAutoClose(False)
        progress.setAutoReset(False)
        progress.setValue(0)
        progress.show()

        worker = UpdateDownloadThread(
            download_url=download_url,
            tmp_path=tmp_path,
            output_path=out_path,
            expected_sha256=expected_sha,
            declared_size=int(info.get("file_size_bytes") or 0),
            max_download_bytes=MAX_UPDATE_DOWNLOAD_BYTES,
            user_agent=f"{APP_NAME}/{APP_VERSION}",
            parent=self,
        )
        self._update_download_worker = worker
        self._update_progress_dialog = progress

        if allow_cancel:
            progress.canceled.connect(worker.cancel)
        worker.progress.connect(
            lambda downloaded, total, speed, p=progress, i=dict(info):
                self._update_download_progress(p, i, downloaded, total, speed)
        )
        worker.verifying.connect(
            lambda p=progress: self._update_download_verifying(p)
        )
        worker.completed.connect(
            lambda path, w=worker, p=progress, i=dict(info), sl=bool(silent):
                self._update_download_completed(w, p, Path(path), i, sl)
        )
        worker.failed.connect(
            lambda message, w=worker, p=progress, sl=bool(silent):
                self._update_download_failed(w, p, str(message), sl)
        )
        worker.cancelled.connect(
            lambda w=worker, p=progress: self._update_download_cancelled(w, p)
        )
        worker.finished.connect(worker.deleteLater)
        worker.start()

    def _update_download_progress(
        self,
        progress: QProgressDialog,
        info: Dict[str, Any],
        downloaded: int,
        total: int,
        speed: float,
    ) -> None:
        if progress is not getattr(self, "_update_progress_dialog", None):
            return
        downloaded = max(0, int(downloaded))
        total = max(0, int(total))
        if total > 0:
            percent = min(99, int(downloaded * 100 / total))
            progress.setValue(percent)
            size_text = f"{self._format_bytes(downloaded)} / {self._format_bytes(total)}"
            percent_text = f"진행률: {percent}%\n"
        else:
            progress.setValue(0)
            size_text = self._format_bytes(downloaded)
            percent_text = ""
        progress.setLabelText(
            "업데이트 설치파일 다운로드 중...\n\n"
            f"버전: {info.get('version')}\n"
            f"{percent_text}"
            f"다운로드: {size_text}\n"
            f"속도: {self._format_bytes(max(0.0, float(speed)))}/s"
        )

    def _update_download_verifying(self, progress: QProgressDialog) -> None:
        if progress is not getattr(self, "_update_progress_dialog", None):
            return
        progress.setValue(100)
        progress.setLabelText("다운로드 완료. SHA256 무결성을 검증하는 중입니다...")

    def _clear_update_download_ui(self, worker, progress) -> None:
        # The worker emits its terminal signal immediately before QThread.run()
        # returns. Join that tiny tail before clearing the last strong reference
        # or launching an installer that will terminate this process.
        try:
            if worker is not None and worker.isRunning() and not worker.wait(2000):
                log_error("update download worker terminal join timed out")
        except Exception as exc:
            log_error(f"update download worker terminal join failed: {exc}")
        try:
            progress.close()
        except Exception as exc:
            log_error(f"update progress close failed: {exc}")
        if getattr(self, "_update_download_worker", None) is worker:
            self._update_download_worker = None
        if getattr(self, "_update_progress_dialog", None) is progress:
            self._update_progress_dialog = None

    def _update_download_completed(
        self,
        worker,
        progress,
        installer_path: Path,
        info: Dict[str, Any],
        silent: bool,
    ) -> None:
        self._clear_update_download_ui(worker, progress)
        try:
            self._run_update_installer_and_exit(Path(installer_path), info)
        except Exception as exc:
            self._update_in_progress = False
            log_error(f"auto update launch failed: {exc}\n{traceback.format_exc()}")
            if not silent:
                QMessageBox.warning(self, APP_DISPLAY_NAME, f"업데이트 설치를 시작하지 못했습니다.\n\n{exc}")
            if getattr(self, "_control_requires_update_now", False):
                self._exit_for_mandatory_update_gate()

    def _update_download_failed(self, worker, progress, message: str, silent: bool) -> None:
        self._clear_update_download_ui(worker, progress)
        self._update_in_progress = False
        log_error(f"auto update download failed: {message}")
        if not silent:
            QMessageBox.warning(self, APP_DISPLAY_NAME, f"자동 업데이트 중 오류가 발생했습니다.\n\n{message}")
        if getattr(self, "_control_requires_update_now", False):
            self._exit_for_mandatory_update_gate()

    def _update_download_cancelled(self, worker, progress) -> None:
        self._clear_update_download_ui(worker, progress)
        self._update_in_progress = False
        notify = getattr(self, "notify", None)
        if callable(notify):
            notify("업데이트 다운로드를 취소했습니다.")
        if getattr(self, "_control_requires_update_now", False):
            self._exit_for_mandatory_update_gate()


__all__ = ["UpdateDownloadMixin"]
