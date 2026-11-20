from __future__ import annotations

import ctypes
import os
import sys
from pathlib import Path
from typing import List, Optional, Tuple

from ..core.app_resources import resource_path
from ..core.logging_service import log_error

def acquire_single_instance():
    """
    중복 실행 방지용 Windows Mutex.
    이미 실행 중이면 False를 반환하여 새 인스턴스를 조용히 종료합니다.
    """
    if os.name != "nt":
        return None
    try:
        kernel32 = ctypes.windll.kernel32
        kernel32.SetLastError(0)
        handle = kernel32.CreateMutexW(None, False, "Local\\SunriseCapture_SingleInstance_Mutex")
        if kernel32.GetLastError() == 183:  # ERROR_ALREADY_EXISTS
            return False
        return handle
    except Exception as e:
        log_error(f"single instance mutex failed: {e}")
        return None

def _safe_env_path(name: str) -> Optional[Path]:
    value = os.environ.get(name, "").strip()
    if not value:
        return None
    try:
        return Path(value)
    except Exception:
        return None

def startup_shortcut_candidates() -> List[Path]:
    """Return known Startup shortcuts used by Sunrise Capture.

    Startup is implemented through the user Startup folder shortcut
    only.  The app still does not read or write HKCU Run registry values and
    never invokes PowerShell for startup registration.
    """
    candidates: List[Path] = []
    appdata = _safe_env_path("APPDATA")
    programdata = _safe_env_path("ProgramData")
    if appdata:
        candidates.append(appdata / "Microsoft" / "Windows" / "Start Menu" / "Programs" / "Startup" / "Sunrise Capture.lnk")
    if programdata:
        candidates.append(programdata / "Microsoft" / "Windows" / "Start Menu" / "Programs" / "Startup" / "Sunrise Capture.lnk")
    return candidates

def user_startup_shortcut_path() -> Optional[Path]:
    appdata = _safe_env_path("APPDATA")
    if not appdata:
        return None
    return appdata / "Microsoft" / "Windows" / "Start Menu" / "Programs" / "Startup" / "Sunrise Capture.lnk"

def startup_target_for_current_process() -> Tuple[Path, str, Path]:
    """Return target executable, arguments, and working directory for Startup.

    In a packaged build this points directly to SunriseCapture.exe.  In a
    source checkout it points to the Python interpreter with the current script
    as an argument, which keeps developer testing possible without changing the
    installed-app behavior.
    """
    if getattr(sys, "frozen", False):
        target = Path(sys.executable).resolve()
        return target, "", target.parent
    try:
        script = Path(sys.argv[0]).resolve()
    except Exception:
        script = Path.cwd() / "main.py"
    return Path(sys.executable).resolve(), f'"{script}"', script.parent

def create_startup_shortcut() -> Optional[Path]:
    """Create a current-user Startup shortcut with the official app icon.

    This uses Windows Shell COM through pywin32.  It does not use PowerShell and
    does not write the Windows Registry.
    """
    if os.name != "nt":
        return None
    shortcut_path = user_startup_shortcut_path()
    if shortcut_path is None:
        raise RuntimeError("APPDATA Startup folder path is not available")
    shortcut_path.parent.mkdir(parents=True, exist_ok=True)
    target, arguments, working_dir = startup_target_for_current_process()
    icon_file = resource_path("assets/sunrise_capture_official_icon.ico")
    try:
        import win32com.client  # type: ignore
        shell = win32com.client.Dispatch("WScript.Shell")
        shortcut = shell.CreateShortcut(str(shortcut_path))
        shortcut.TargetPath = str(target)
        shortcut.Arguments = str(arguments or "")
        shortcut.WorkingDirectory = str(working_dir)
        shortcut.Description = "Sunrise Capture"
        # Use the canonical packaged icon to keep shortcut appearance consistent.
        shortcut.IconLocation = f"{icon_file},0" if icon_file.exists() else f"{target},0"
        shortcut.Save()
        return shortcut_path
    except Exception as exc:
        raise RuntimeError(f"Startup shortcut creation failed: {exc}") from exc

def remove_startup_shortcuts() -> None:
    """Remove Sunrise Capture Startup shortcuts from user/common Startup folders."""
    for shortcut in startup_shortcut_candidates():
        try:
            if shortcut.exists():
                shortcut.unlink()
        except Exception as e:
            log_error(f"startup shortcut cleanup failed: {shortcut}: {e}")

def is_startup_registered() -> bool:
    """Detect current Startup-folder shortcut registration without registry access."""
    for shortcut in startup_shortcut_candidates():
        try:
            if shortcut.exists():
                return True
        except Exception:
            pass
    return False

__all__ = ["acquire_single_instance", "startup_shortcut_candidates", "user_startup_shortcut_path", "startup_target_for_current_process", "create_startup_shortcut", "remove_startup_shortcuts", "is_startup_registered"]
