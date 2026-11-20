from __future__ import annotations

"""Sunrise Group install/data directory contract, migration and portability helpers.

Installer: %ProgramFiles%/Sunrise Group/Sunrise Capture
Managed portable: %LOCALAPPDATA%/Programs/Sunrise Group/Sunrise Capture
User data: %LOCALAPPDATA%/Sunrise Group/Sunrise Capture

Legacy source directories are copied rather than moved/deleted. Existing new
files always win. Unknown/executable files are never migrated or executed.
"""

import json
import os
import shutil
from pathlib import Path

GROUP_FOLDER = "Sunrise Group"
PRODUCT_FOLDER = "Sunrise Capture"
LEGACY_ORGANIZATION = "SunriseTools"
LEGACY_PRODUCT = "SunriseCapture"
_SAFE_ROOT_FILES = {
    "settings.json", "multi_area_templates.json", "SunriseCapture_UserManual.html",
}
_SAFE_EXTENSIONS = {".json", ".log", ".txt", ".png", ".jpg", ".jpeg", ".webp"}
_SAFE_SUBDIRS = ("control", "session", "cache/recent_captures", "logs")


def _data_base() -> Path:
    """Prefer local AppData on Windows; avoid creating data in Program Files."""
    if os.name == "nt" or os.environ.get("LOCALAPPDATA"):
        local = os.environ.get("LOCALAPPDATA")
        if local:
            return Path(local).expanduser()
        roaming = os.environ.get("APPDATA")
        if roaming:
            return Path(roaming).expanduser().parent / "Local"
        return Path.home() / "AppData" / "Local"
    return Path(os.environ.get("XDG_DATA_HOME", Path.home() / ".local" / "share")).expanduser()


def app_data_path() -> Path:
    return _data_base() / GROUP_FOLDER / PRODUCT_FOLDER


def managed_portable_path() -> Path:
    return _data_base() / "Programs" / GROUP_FOLDER / PRODUCT_FOLDER


def legacy_appdata_paths() -> tuple[Path, ...]:
    """Exact known 4.2.1 roots; no broad user-directory scan."""
    roots = [_data_base()]
    roaming = os.environ.get("APPDATA")
    if roaming:
        roots.append(Path(roaming).expanduser())
    unique: list[Path] = []
    for base in roots:
        candidate = base / LEGACY_ORGANIZATION / LEGACY_PRODUCT
        if candidate not in unique and candidate != app_data_path():
            unique.append(candidate)
    return tuple(unique)


def _copy_missing_file(source: Path, target: Path) -> bool:
    if not source.is_file() or source.is_symlink() or target.is_symlink():
        return False
    target.parent.mkdir(parents=True, exist_ok=True)
    if any(part.is_symlink() for part in target.parents if part != target.anchor):
        return False
    try:
        # xb prevents overwrite if another instance creates the same file.
        with target.open("xb") as output, source.open("rb") as inp:
            shutil.copyfileobj(inp, output, 1024 * 1024)
        shutil.copystat(source, target, follow_symlinks=False)
        return True
    except FileExistsError:
        return False
    except OSError:
        # No stale partial backup is allowed to masquerade as a complete file.
        try:
            if target.exists() and target.stat().st_size < source.stat().st_size:
                target.unlink(missing_ok=True)
        except OSError:
            pass
        return False


def migrate_legacy_appdata(destination: Path | None = None, sources: tuple[Path, ...] | None = None) -> int:
    """Idempotent allowlist copy. Never remove source or overwrite target.

    Called before settings and Control cache are loaded. Existing files in the
    new group directory are authoritative. Old locations remain for rollback.
    """
    dst = Path(destination) if destination is not None else app_data_path()
    if dst.is_symlink():
        raise OSError("Sunrise Group AppData root must not be a symlink")
    dst.mkdir(parents=True, exist_ok=True)
    count = 0
    for old in sources if sources is not None else legacy_appdata_paths():
        old = Path(old)
        if not old.is_dir() or old.is_symlink() or old.resolve() == dst.resolve():
            continue
        for name in sorted(_SAFE_ROOT_FILES):
            count += _copy_missing_file(old / name, dst / name)
        for name in _SAFE_SUBDIRS:
            origin = old / name
            if not origin.is_dir() or origin.is_symlink():
                continue
            for item in origin.rglob("*"):
                if not item.is_file() or item.is_symlink() or item.suffix.lower() not in _SAFE_EXTENSIONS:
                    continue
                relative = item.relative_to(old)
                if any((old / Path(*relative.parts[:i])).is_symlink() for i in range(1, len(relative.parts))):
                    continue
                count += _copy_missing_file(item, dst / relative)
    return count


__all__ = ["GROUP_FOLDER", "PRODUCT_FOLDER", "app_data_path", "managed_portable_path", "legacy_appdata_paths", "migrate_legacy_appdata"]
