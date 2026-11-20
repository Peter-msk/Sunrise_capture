from __future__ import annotations

"""Background installer downloader used by the update UI.

Network reads, disk writes and SHA256 hashing are intentionally kept off the
Qt GUI thread.  The worker performs only the minimum trust checks required by
the product update contract: bounded download size and exact SHA256 equality.
"""

import hashlib
import logging
import os
import shutil
import time
import urllib.request
from pathlib import Path

from PySide6.QtCore import QThread, Signal

from .url_policy import is_allowed_final_update_url, is_allowed_update_url


_LOGGER = logging.getLogger(__name__)


class UpdateDownloadThread(QThread):
    progress = Signal(int, int, float)  # downloaded, total, bytes/sec
    verifying = Signal()
    completed = Signal(object)
    failed = Signal(str)
    cancelled = Signal()

    def __init__(
        self,
        *,
        download_url: str,
        tmp_path: Path,
        output_path: Path,
        expected_sha256: str,
        declared_size: int,
        max_download_bytes: int,
        user_agent: str,
        minimum_free_bytes: int = 700 * 1024 * 1024,
        parent=None,
    ):
        super().__init__(parent)
        self.download_url = str(download_url)
        self.tmp_path = Path(tmp_path)
        self.output_path = Path(output_path)
        self.expected_sha256 = str(expected_sha256).strip().lower()
        self.declared_size = max(0, int(declared_size or 0))
        self.max_download_bytes = max(1, int(max_download_bytes))
        self.user_agent = str(user_agent)
        self.minimum_free_bytes = max(1, int(minimum_free_bytes))

    def cancel(self) -> None:
        self.requestInterruption()

    def _raise_if_cancelled(self) -> None:
        if self.isInterruptionRequested():
            raise InterruptedError("update download cancelled")

    def run(self) -> None:
        success = False
        try:
            self.tmp_path.parent.mkdir(parents=True, exist_ok=True)
            self.output_path.parent.mkdir(parents=True, exist_ok=True)
            # Keep a previously verified installer until the replacement has
            # completed. A failed retry must not remove the user's last good
            # update package.
            for path in (self.tmp_path,):
                try:
                    if path.exists():
                        path.unlink()
                except FileNotFoundError:
                    pass

            if self.declared_size > self.max_download_bytes:
                raise RuntimeError("업데이트 설치파일이 안전 다운로드 상한(1 GiB)을 초과합니다.")
            if not is_allowed_update_url(self.download_url):
                raise RuntimeError("보안을 위해 업데이트 다운로드 주소는 허용된 HTTPS 주소여야 합니다.")

            sha = hashlib.sha256()
            downloaded = 0
            total = 0
            start_time = time.perf_counter()
            req = urllib.request.Request(
                self.download_url,
                headers={"User-Agent": self.user_agent},
            )
            with urllib.request.urlopen(req, timeout=10) as resp:
                try:
                    total = int(resp.headers.get("Content-Length") or 0)
                except Exception:
                    total = 0
                if total > self.max_download_bytes:
                    raise RuntimeError("업데이트 설치파일이 안전 다운로드 상한(1 GiB)을 초과합니다.")
                if self.declared_size and total and total != self.declared_size:
                    raise RuntimeError(
                        "latest.json의 설치파일 크기와 실제 응답 크기가 일치하지 않습니다."
                    )
                final_url = str(
                    getattr(resp, "geturl", lambda: self.download_url)()
                    or self.download_url
                )
                if not is_allowed_final_update_url(self.download_url, final_url):
                    raise RuntimeError("리디렉션된 다운로드 주소가 허용 정책과 일치하지 않습니다.")
                required = max(total * 2 if total else 0, self.minimum_free_bytes)
                free = shutil.disk_usage(str(self.tmp_path.parent)).free
                if free < required:
                    raise RuntimeError(
                        "업데이트 설치파일을 저장할 공간이 부족합니다. "
                        f"사용 가능 {free:,} bytes / 필요 최소 {required:,} bytes"
                    )

                with open(self.tmp_path, "wb") as stream:
                    while True:
                        self._raise_if_cancelled()
                        chunk = resp.read(512 * 1024)
                        if not chunk:
                            break
                        stream.write(chunk)
                        sha.update(chunk)
                        downloaded += len(chunk)
                        if downloaded > self.max_download_bytes:
                            raise RuntimeError("업데이트 다운로드가 안전 상한(1 GiB)을 초과해 중단했습니다.")
                        elapsed = max(time.perf_counter() - start_time, 0.1)
                        self.progress.emit(downloaded, total, downloaded / elapsed)
                    stream.flush()
                    os.fsync(stream.fileno())

            self._raise_if_cancelled()
            self.verifying.emit()
            actual_sha = sha.hexdigest().lower()
            if actual_sha != self.expected_sha256:
                raise ValueError(
                    "다운로드 파일 SHA256 검증 실패\n\n"
                    f"기대값: {self.expected_sha256}\n"
                    f"실제값: {actual_sha}\n\n"
                    "업데이트 파일이 손상되었거나 latest.json 정보가 다릅니다."
                )
            os.replace(self.tmp_path, self.output_path)
            success = True
            self.completed.emit(self.output_path)
        except InterruptedError:
            self.cancelled.emit()
        except Exception as exc:
            self.failed.emit(str(exc))
        finally:
            if not success:
                try:
                    if self.tmp_path.exists():
                        self.tmp_path.unlink()
                except Exception as exc:
                    _LOGGER.debug("update temp cleanup failed: %s", exc)
