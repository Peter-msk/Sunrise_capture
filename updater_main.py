from __future__ import annotations

import argparse
import ctypes
import datetime as _dt
import json
import os
import re
import subprocess
import sys
import time
from pathlib import Path
from typing import Iterable, List, Optional

from sunrise_capture.version import APP_VERSION

APP_NAME = "SunriseCapture"
UPDATER_NAME = "SunriseCaptureUpdater"
UPDATER_VERSION = APP_VERSION


_PUBLIC_REDACTED_ENDPOINT = "[비공개 업데이트 엔드포인트]"
_SENSITIVE_URL_PATTERNS = (
    re.compile(r"https?://github\.com/[^\s\"'<>]+", re.IGNORECASE),
    re.compile(r"https?://[A-Za-z0-9.-]*github\.io/[^\s\"'<>]+", re.IGNORECASE),
    re.compile(r"(?:www\.)?github\.com/[^\s\"'<>]+", re.IGNORECASE),
    re.compile(r"[A-Za-z0-9.-]*github\.io/[^\s\"'<>]+", re.IGNORECASE),
    re.compile(r"\bPeter-msk/Sunrise_capture\b", re.IGNORECASE),
    re.compile(r"https?://[^\s\"'<>]+", re.IGNORECASE),
)


def _redact_sensitive_public_text(value: object) -> str:
    try:
        text = str(value)
    except Exception:
        text = "<unprintable>"
    for pattern in _SENSITIVE_URL_PATTERNS:
        text = pattern.sub(_PUBLIC_REDACTED_ENDPOINT, text)
    return text


def _now() -> str:
    return _dt.datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def _append_log(log_path: Optional[Path], message: str) -> None:
    safe_message = _redact_sensitive_public_text(message)
    line = f"[{_now()}] {safe_message}"
    try:
        print(line)
    except Exception:
        pass
    if not log_path:
        return
    try:
        log_path.parent.mkdir(parents=True, exist_ok=True)
        with log_path.open("a", encoding="utf-8") as f:
            f.write(line + "\n")
    except Exception:
        pass


def _wait_for_pid_windows(pid: int, timeout_seconds: int, log_path: Optional[Path]) -> bool:
    """Wait for a process ID to exit using Win32 APIs.

    Returns True when the process is already gone or exits within the timeout.
    Returns False when it is still alive after the timeout.
    """
    if pid <= 0 or os.name != "nt":
        time.sleep(min(max(timeout_seconds, 0), 3))
        return True

    SYNCHRONIZE = 0x00100000
    WAIT_OBJECT_0 = 0x00000000
    WAIT_TIMEOUT = 0x00000102
    WAIT_FAILED = 0xFFFFFFFF

    kernel32 = ctypes.windll.kernel32
    handle = kernel32.OpenProcess(SYNCHRONIZE, False, int(pid))
    if not handle:
        _append_log(log_path, f"Parent PID {pid} is not running or cannot be opened.")
        return True
    try:
        _append_log(log_path, f"Waiting for parent PID {pid} to exit, timeout={timeout_seconds}s.")
        result = kernel32.WaitForSingleObject(handle, int(max(timeout_seconds, 0) * 1000))
        if result == WAIT_OBJECT_0:
            _append_log(log_path, f"Parent PID {pid} exited normally.")
            return True
        if result == WAIT_TIMEOUT:
            _append_log(log_path, f"Parent PID {pid} is still alive after timeout.")
            return False
        if result == WAIT_FAILED:
            _append_log(log_path, f"WaitForSingleObject failed for PID {pid}.")
            return False
        _append_log(log_path, f"Unexpected wait result for PID {pid}: {result}")
        return False
    finally:
        try:
            kernel32.CloseHandle(handle)
        except Exception:
            pass


def _taskkill(args: List[str], log_path: Optional[Path]) -> None:
    if os.name != "nt":
        return
    try:
        completed = subprocess.run(
            ["taskkill", *args],
            stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            timeout=15,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
        out = (completed.stdout or "").strip()
        err = (completed.stderr or "").strip()
        _append_log(log_path, f"taskkill {' '.join(args)} -> {completed.returncode}")
        if out:
            _append_log(log_path, f"taskkill stdout: {out[:1000]}")
        if err:
            _append_log(log_path, f"taskkill stderr: {err[:1000]}")
    except Exception as exc:
        _append_log(log_path, f"taskkill failed: {exc}")


def _installer_args_for(path: Path) -> List[str]:
    if path.suffix.lower() == ".exe":
        return ["/SP-", "/CLOSEAPPLICATIONS", "/FORCECLOSEAPPLICATIONS", "/RESTARTAPPLICATIONS"]
    return []


def _read_info(info_path: Optional[Path], log_path: Optional[Path]) -> None:
    if not info_path:
        return
    try:
        if info_path.exists():
            raw = info_path.read_text(encoding="utf-8-sig", errors="replace")
            try:
                data = json.loads(raw)
                _append_log(log_path, "latest update info: " + json.dumps(data, ensure_ascii=False, sort_keys=True)[:3000])
            except Exception:
                _append_log(log_path, "latest update info text: " + raw[:3000])
        else:
            _append_log(log_path, f"Info file not found: {info_path}")
    except Exception as exc:
        _append_log(log_path, f"Info file read failed: {exc}")


def run_update(installer: Path, app_pid: int, app_exe_name: str, log_path: Optional[Path], info_path: Optional[Path], wait_timeout: int) -> int:
    _append_log(log_path, f"{UPDATER_NAME} v{UPDATER_VERSION} started.")
    _append_log(log_path, f"Installer: {installer}")
    _append_log(log_path, f"Parent PID: {app_pid}")
    _append_log(log_path, f"App process name: {app_exe_name}")
    _read_info(info_path, log_path)

    if not installer.exists():
        _append_log(log_path, f"Installer not found: {installer}")
        return 2

    exited = _wait_for_pid_windows(app_pid, wait_timeout, log_path)
    if not exited and app_pid > 0:
        _append_log(log_path, f"Force closing parent PID {app_pid}.")
        _taskkill(["/PID", str(app_pid), "/T", "/F"], log_path)
        time.sleep(0.8)

    if app_exe_name:
        image_name = app_exe_name if app_exe_name.lower().endswith(".exe") else f"{app_exe_name}.exe"
        _append_log(log_path, f"Closing remaining app image if present: {image_name}")
        _taskkill(["/IM", image_name, "/F"], log_path)
        time.sleep(0.8)

    installer_args = _installer_args_for(installer)
    _append_log(log_path, "Starting installer: " + " ".join([str(installer), *installer_args]))
    try:
        # Do not wait for the installer. The updater executable itself is installed
        # in the application folder, so waiting would keep SunriseCaptureUpdater.exe
        # locked while Inno Setup tries to replace it during the upgrade.
        subprocess.Popen(
            [str(installer), *installer_args],
            cwd=str(installer.parent),
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            close_fds=True,
        )
        _append_log(log_path, "Installer process launched; updater will now exit to release its executable file lock.")
        return 0
    except Exception as exc:
        _append_log(log_path, f"Installer launch failed: {exc}")
        return 3


def parse_args(argv: Iterable[str]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Sunrise Capture signed updater helper")
    parser.add_argument("--self-test", action="store_true", help="run a lightweight updater self-test")
    parser.add_argument("--installer", default="", help="path to SHA256-verified installer")
    parser.add_argument("--app-pid", type=int, default=0, help="parent SunriseCapture.exe process ID")
    parser.add_argument("--app-exe-name", default="SunriseCapture.exe", help="main app process image name")
    parser.add_argument("--log", default="", help="updater log path")
    parser.add_argument("--info", default="", help="last_update_info.json path")
    parser.add_argument("--wait-timeout", type=int, default=25, help="seconds to wait for parent process to exit")
    return parser.parse_args(list(argv))


def main(argv: Optional[Iterable[str]] = None) -> int:
    args = parse_args(sys.argv[1:] if argv is None else argv)
    log_path = Path(args.log).expanduser() if args.log else None

    if args.self_test:
        if not re.fullmatch(r"\d+\.\d+\.\d+", UPDATER_VERSION):
            _append_log(log_path, f"SELFTEST_FAIL: invalid semantic version: {UPDATER_VERSION}")
            return 11
        _append_log(log_path, "SELFTEST_OK: updater parser and shared version are valid.")
        return 0

    if not args.installer:
        _append_log(log_path, "Missing --installer argument.")
        return 10

    installer = Path(args.installer).expanduser().resolve()
    info_path = Path(args.info).expanduser().resolve() if args.info else None
    return run_update(
        installer=installer,
        app_pid=int(args.app_pid or 0),
        app_exe_name=str(args.app_exe_name or "SunriseCapture.exe"),
        log_path=log_path,
        info_path=info_path,
        wait_timeout=max(1, min(int(args.wait_timeout or 25), 120)),
    )


if __name__ == "__main__":
    raise SystemExit(main())
