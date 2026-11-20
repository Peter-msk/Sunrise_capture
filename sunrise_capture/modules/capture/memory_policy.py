from __future__ import annotations

import logging
import os
import time
import uuid
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from .cache_worker import CaptureCacheTask

from PIL import Image

_LOGGER = logging.getLogger("sunrise_capture.capture_cache")

LARGE_CAPTURE_PIXEL_THRESHOLD = 24_000_000
RECENT_PREVIEW_MAX_SIZE = (1600, 1200)
RECENT_CACHE_MAX_FILES = 6
RECENT_CACHE_MAX_AGE_SECONDS = 3 * 24 * 60 * 60


@dataclass(frozen=True)
class RememberedCapture:
    """Result of inserting one capture into the recent-memory store."""

    clipboard_pixmap: Any | None
    recent_pixmap: Any
    cache_path: Path | None
    cache_task: CaptureCacheTask | None
    large_capture: bool


def capture_pixel_count(image: Image.Image) -> int:
    return max(0, int(image.width)) * max(0, int(image.height))


def is_large_capture(image: Image.Image) -> bool:
    return capture_pixel_count(image) >= LARGE_CAPTURE_PIXEL_THRESHOLD


def make_recent_preview(image: Image.Image) -> Image.Image:
    preview = image.convert("RGB")
    preview.thumbnail(RECENT_PREVIEW_MAX_SIZE, Image.Resampling.LANCZOS)
    return preview


def store_capture_cache(image: Image.Image, cache_dir: Path) -> Path:
    """Persist a large capture atomically so the UI need not retain full RGBA copies."""

    cache_dir = Path(cache_dir)
    cache_dir.mkdir(parents=True, exist_ok=True)
    target = cache_dir / f"capture_{time.time_ns()}_{uuid.uuid4().hex[:8]}.png"
    temporary = target.with_suffix(".tmp")
    rgb = image if image.mode == "RGB" else image.convert("RGB")
    try:
        rgb.save(temporary, format="PNG", compress_level=1, optimize=False)
        with temporary.open("r+b") as stream:
            stream.flush()
            try:
                os.fsync(stream.fileno())
            except OSError as exc:
                _LOGGER.debug("cache temp fsync is unsupported: %s", exc)
        os.replace(temporary, target)
    finally:
        if rgb is not image:
            try:
                rgb.close()
            except Exception as exc:
                _LOGGER.warning("nonfatal memory_policy.py:63: %s", exc)
        try:
            temporary.unlink(missing_ok=True)
        except Exception as exc:
            _LOGGER.warning("nonfatal memory_policy.py:67: %s", exc)
    return target


def load_capture_cache(path: Path) -> Image.Image:
    with Image.open(Path(path)) as source:
        return source.convert("RGBA")


def remove_capture_cache(path: Path | None) -> None:
    if path is None:
        return
    try:
        Path(path).unlink(missing_ok=True)
    except Exception as exc:
        _LOGGER.warning("nonfatal memory_policy.py:82: %s", exc)
def cleanup_capture_cache(
    cache_dir: Path,
    *,
    keep_paths: set[Path] | None = None,
    max_files: int = RECENT_CACHE_MAX_FILES,
    max_age_seconds: int = RECENT_CACHE_MAX_AGE_SECONDS,
) -> None:
    cache_dir = Path(cache_dir)
    if not cache_dir.exists():
        return
    keep = {Path(path).resolve() for path in (keep_paths or set())}
    now = time.time()
    # Interrupted daemon writes leave only an atomic .tmp file. Never touch a
    # recent temp file that may still be owned by the live worker; stale files
    # from a prior process are removed on the next startup.
    for temporary in cache_dir.glob("capture_*.tmp"):
        try:
            if now - temporary.stat().st_mtime > 10 * 60:
                temporary.unlink(missing_ok=True)
        except OSError as exc:
            _LOGGER.warning("stale cache temp cleanup failed: %s", exc)
    candidates: list[tuple[float, Path]] = []
    for path in cache_dir.glob("capture_*.png"):
        try:
            resolved = path.resolve()
            stat = path.stat()
        except OSError:
            continue
        if resolved in keep:
            continue
        if now - stat.st_mtime > max_age_seconds:
            remove_capture_cache(path)
            continue
        candidates.append((stat.st_mtime, path))
    candidates.sort(reverse=True)
    for _mtime, path in candidates[max(0, int(max_files)):]:
        remove_capture_cache(path)


__all__ = [
    "LARGE_CAPTURE_PIXEL_THRESHOLD",
    "RECENT_CACHE_MAX_FILES",
    "RECENT_PREVIEW_MAX_SIZE",
    "RememberedCapture",
    "CaptureCacheTask",
    "capture_pixel_count",
    "cleanup_capture_cache",
    "is_large_capture",
    "load_capture_cache",
    "make_recent_preview",
    "remove_capture_cache",
    "store_capture_cache",
]
