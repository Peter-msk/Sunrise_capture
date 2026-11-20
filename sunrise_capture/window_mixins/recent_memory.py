from __future__ import annotations

from pathlib import Path
from typing import Optional

from PIL import Image

from .._shared import RECENT_ITEMS_LIMIT
from ..core import log_error, pil_to_pixmap
from ..modules.capture.cache_worker import CaptureCacheTask, submit_capture_cache
from ..modules.capture.memory_policy import (
    RememberedCapture, cleanup_capture_cache, is_large_capture, load_capture_cache, make_recent_preview,
    remove_capture_cache, store_capture_cache,
)


class RecentMemoryMixin:
    def add_recent_path(self, path: Path):
        path = Path(path)
        self.recent_paths = [p for p in self.recent_paths if str(p) != str(path)]
        self.recent_paths.insert(0, path)
        self.recent_paths = self.recent_paths[:RECENT_ITEMS_LIMIT]
        self._checkpoint_session()
        self._refresh_recent_views()
        try:
            self._refresh_storage_status()
        except Exception:
            pass

    def add_recent_paths(self, paths) -> None:
        """Insert multiple recent files with one checkpoint/UI refresh."""
        incoming = [Path(path) for path in paths if path is not None]
        if not incoming:
            return
        incoming_keys = {str(path) for path in incoming}
        retained = [path for path in self.recent_paths if str(path) not in incoming_keys]
        self.recent_paths = list(reversed(incoming)) + retained
        self.recent_paths = self.recent_paths[:RECENT_ITEMS_LIMIT]
        self._checkpoint_session()
        self._refresh_recent_views()
        try:
            self._refresh_storage_status()
        except Exception:
            pass

    def remember_capture(
            self,
            img: Image.Image,
            *,
            require_full_pixmap: bool = True,
            return_details: bool = False,
            existing_cache_path: Optional[Path] = None,
            async_cache: bool = False,
            take_image_ownership: bool = False,
        ):
        """Insert a capture with bounded RAM and optional background PNG caching."""
        large_capture = is_large_capture(img)
        cache_path: Optional[Path] = None
        cache_task: Optional[CaptureCacheTask] = None
        retained_image: Optional[Image.Image]
        cache_owned = False

        if large_capture:
            # Build all GUI-thread derivatives before transferring ownership to
            # the background worker; the worker is allowed to close the source.
            preview = make_recent_preview(img)
            try:
                recent_pixmap = pil_to_pixmap(preview)
            finally:
                preview.close()
            clipboard_pixmap = pil_to_pixmap(img) if require_full_pixmap else None

            candidate = Path(existing_cache_path) if existing_cache_path else None
            if candidate is not None and candidate.is_file() and candidate.suffix.lower() == ".png":
                cache_path = candidate
            elif async_cache:
                worker_image = img if take_image_ownership else img.copy()
                cache_task = submit_capture_cache(
                    worker_image,
                    self._recent_capture_cache_dir,
                    writer=store_capture_cache,
                    close_source=True,
                )
                cache_owned = True
            else:
                cache_path = store_capture_cache(img, self._recent_capture_cache_dir)
                cache_owned = True

            retained_image = None
        else:
            recent_pixmap = pil_to_pixmap(img)
            retained_image = img.convert("RGBA")
            clipboard_pixmap = recent_pixmap if require_full_pixmap else None

        self.recent_pixmaps.insert(0, recent_pixmap)
        self.recent_images.insert(0, retained_image)
        self.recent_image_cache_paths.insert(0, cache_path)
        self.recent_image_cache_tasks.insert(0, cache_task)
        self.recent_image_cache_owned.insert(0, cache_owned)

        while len(self.recent_pixmaps) > RECENT_ITEMS_LIMIT:
            self._remove_recent_memory(len(self.recent_pixmaps) - 1, refresh=False)

        cached_indices = [
            index
            for index, (path, task, owned) in enumerate(
                zip(
                    self.recent_image_cache_paths,
                    self.recent_image_cache_tasks,
                    self.recent_image_cache_owned,
                )
            )
            if owned and (path is not None or task is not None)
        ]
        for index in reversed(cached_indices[6:]):
            self._remove_recent_memory(index, refresh=False)

        keep_paths = {path for path in self.recent_image_cache_paths if path is not None}
        cleanup_capture_cache(self._recent_capture_cache_dir, keep_paths=keep_paths)
        try:
            self._refresh_recent_views()
        except Exception as exc:
            log_error(f"recent view refresh failed after capture: {exc}")

        details = RememberedCapture(
            clipboard_pixmap=clipboard_pixmap,
            recent_pixmap=recent_pixmap,
            cache_path=cache_path,
            cache_task=cache_task,
            large_capture=large_capture,
        )
        return details if return_details else (clipboard_pixmap or recent_pixmap)

    def _recent_image_at(self, index: int) -> Optional[Image.Image]:
        index = int(index)
        if not (0 <= index < len(self.recent_images)):
            return None
        image = self.recent_images[index]
        if image is not None:
            return image

        cache_path = self.recent_image_cache_paths[index] if index < len(self.recent_image_cache_paths) else None
        task = self.recent_image_cache_tasks[index] if index < len(self.recent_image_cache_tasks) else None
        if cache_path is None and task is not None:
            try:
                cache_path = task.result(timeout=60.0)
                self.recent_image_cache_paths[index] = cache_path
                self.recent_image_cache_tasks[index] = None
            except Exception as exc:
                log_error(f"recent capture async cache failed: {exc}")
                self.recent_image_cache_tasks[index] = None
                return None

        if cache_path is None or not Path(cache_path).is_file():
            return None
        try:
            return load_capture_cache(cache_path)
        except Exception as exc:
            log_error(f"recent capture cache load failed: {exc}")
            return None

    def _release_recent_image(self, index: int, image: Optional[Image.Image]) -> None:
        """Close a transient disk-backed image while retaining in-memory entries."""
        if image is None:
            return
        retained = self.recent_images[int(index)] if 0 <= int(index) < len(self.recent_images) else None
        if retained is image:
            return
        try:
            image.close()
        except Exception:
            pass

    def _remove_recent_memory(self, index: int, *, refresh: bool = True) -> None:
        index = int(index)
        if not (0 <= index < len(self.recent_pixmaps)):
            return
        image = self.recent_images.pop(index) if index < len(self.recent_images) else None
        cache_path = (
            self.recent_image_cache_paths.pop(index)
            if index < len(self.recent_image_cache_paths)
            else None
        )
        cache_task = (
            self.recent_image_cache_tasks.pop(index)
            if index < len(self.recent_image_cache_tasks)
            else None
        )
        cache_owned = (
            self.recent_image_cache_owned.pop(index)
            if index < len(self.recent_image_cache_owned)
            else False
        )
        self.recent_pixmaps.pop(index)
        if image is not None:
            try:
                image.close()
            except Exception:
                pass
        if cache_owned:
            if cache_task is not None:
                cache_task.cleanup_when_done(remove_capture_cache)
            else:
                remove_capture_cache(cache_path)
        if refresh:
            self._refresh_recent_views()

    def _clear_recent_memory(self, *, refresh: bool = True) -> None:
        while self.recent_pixmaps:
            self._remove_recent_memory(len(self.recent_pixmaps) - 1, refresh=False)
        self.recent_images.clear()
        self.recent_image_cache_paths.clear()
        self.recent_image_cache_tasks.clear()
        self.recent_image_cache_owned.clear()
        cleanup_capture_cache(self._recent_capture_cache_dir, max_files=0)
        if refresh:
            self._refresh_recent_views()

__all__ = ["RecentMemoryMixin"]
