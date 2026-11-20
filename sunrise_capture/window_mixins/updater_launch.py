from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional

from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QApplication

from .._shared import APP_VERSION
from ..modules.core.atomic_io import atomic_write_text
from ..core import log_error, resource_path


class UpdaterLaunchMixin:
    def _find_signed_updater_exe(self) -> Optional[Path]:
        """Return packaged SunriseCaptureUpdater.exe when it is available.

        The runtime updater is EXE-only. It does not generate PowerShell helper
        scripts and it does not use registry-based update state.
        """
        candidates: List[Path] = []
        try:
            if getattr(sys, "frozen", False):
                candidates.append(Path(sys.executable).resolve().with_name("SunriseCaptureUpdater.exe"))
                candidates.append(Path(sys.executable).resolve().parent / "SunriseCaptureUpdater.exe")
        except Exception as exc:
            log_error(f"nonfatal main_window_update.py:751: {exc}")
        try:
            candidates.append(resource_path("SunriseCaptureUpdater.exe"))
        except Exception as exc:
            log_error(f"nonfatal main_window_update.py:755: {exc}")
        # A frozen release must never fall back to the process working directory:
        # that directory can be user-controlled and is not part of the trusted app bundle.
        # Keep the CWD fallback only for source/development runs.
        if not getattr(sys, "frozen", False):
            try:
                candidates.append(Path.cwd() / "SunriseCaptureUpdater.exe")
            except Exception as exc:
                log_error(f"nonfatal main_window_update.py updater cwd lookup: {exc}")
        seen = set()
        for candidate in candidates:
            try:
                resolved = candidate.resolve()
            except Exception:
                resolved = candidate
            key = str(resolved).lower()
            if key in seen:
                continue
            seen.add(key)
            if resolved.exists() and resolved.is_file():
                return resolved
        return None

    def _launch_signed_updater_exe(self, installer_path: Path, log_path: Path, latest_info_path: Path, app_pid: int) -> bool:
        updater_exe = self._find_signed_updater_exe()
        if not updater_exe:
            raise FileNotFoundError(
                "SunriseCaptureUpdater.exe를 찾을 수 없어 자동 업데이트를 중단했습니다.\n\n"
                "회사 보안 정책에 따라 PowerShell fallback을 사용하지 않습니다.\n"
                "설치본을 다시 설치하거나 GitHub Release에서 설치파일을 수동으로 받아 설치해 주세요."
            )

        cmd = [
            str(updater_exe),
            "--installer", str(installer_path),
            "--app-pid", str(int(app_pid)),
            "--app-exe-name", "SunriseCapture.exe",
            "--log", str(log_path),
            "--info", str(latest_info_path),
            "--wait-timeout", "25",
        ]
        try:
            startupinfo = None
            creationflags = 0
            if os.name == "nt":
                startupinfo = subprocess.STARTUPINFO()
                startupinfo.dwFlags |= subprocess.STARTF_USESHOWWINDOW
                startupinfo.wShowWindow = 6  # SW_MINIMIZE: updater is visible/minimized, not hidden.
                creationflags = getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0)
            subprocess.Popen(
                cmd,
                cwd=str(updater_exe.parent),
                shell=False,
                startupinfo=startupinfo,
                creationflags=creationflags,
                close_fds=True,
            )
            log_error(f"signed updater launched: {updater_exe}")
            return True
        except Exception as e:
            raise RuntimeError(
                "SunriseCaptureUpdater.exe 실행에 실패해 자동 업데이트를 중단했습니다.\n\n"
                "PowerShell fallback은 사용하지 않습니다.\n"
                f"원인: {e}"
            ) from e

    def _run_update_installer_and_exit(self, installer_path: Path, info: Optional[Dict[str, Any]] = None):
        """Run verified installer through SunriseCaptureUpdater.exe only.

        Runtime update policy:
        - no PowerShell helper generation
        - no PowerShell process invocation
        - no registry-based update state
        """
        if not installer_path.exists():
            raise FileNotFoundError(str(installer_path))

        try:
            if self.screen_recorder and self.screen_recorder.is_recording():
                self.screen_recorder.stop()
        except Exception as exc:
            log_error(f"nonfatal main_window_update.py:835: {exc}")
        try:
            self.unregister_hotkeys()
        except Exception as exc:
            log_error(f"nonfatal main_window_update.py:840: {exc}")
        try:
            if getattr(self, "tray", None):
                self.tray.hide()
        except Exception as exc:
            log_error(f"nonfatal main_window_update.py:846: {exc}")
        installer_path = installer_path.resolve()
        updates_dir = self._updates_dir()
        log_path = updates_dir / "update_launcher.log"
        app_pid = os.getpid()
        latest_info_path = updates_dir / "last_update_info.json"

        try:
            diagnostic_info = {
                "app_version": APP_VERSION,
                "target_version": str((info or {}).get("version") or ""),
                # URLs are intentionally not persisted in user-visible update
                # diagnostics; the updater receives only the verified installer.
                "download_url_present": bool((info or {}).get("download_url")),
                "release_url_present": bool((info or {}).get("release_url")),
                "sha256": str((info or {}).get("sha256") or ""),
                "installer_path": str(installer_path),
                "app_pid": app_pid,
                "updater_engine": f"signed-exe-only-v{APP_VERSION}",
                "updater_visibility": "signed-updater-exe-windowed-or-minimized",
                "policy_note": "Company-security policy: runtime update uses SunriseCaptureUpdater.exe only. PowerShell fallback and registry state are not used.",
            }
            atomic_write_text(
                latest_info_path,
                json.dumps(diagnostic_info, ensure_ascii=False, indent=2),
                encoding="utf-8-sig",
            )
        except Exception as e:
            log_error(f"update diagnostic info write failed: {e}")

        self._launch_signed_updater_exe(installer_path, log_path, latest_info_path, app_pid)

        # Do not show a blocking QMessageBox here. The updater waits for this
        # GUI process to exit before running the verified installer.
        try:
            QApplication.quit()
        except Exception as exc:
            log_error(f"nonfatal main_window_update.py:878: {exc}")
        QTimer.singleShot(300, lambda: os._exit(0))


__all__ = ["UpdaterLaunchMixin"]
