from __future__ import annotations

"""Daemon-backed single-worker cache pipeline for large captures.

A daemon worker avoids blocking application shutdown on a long PNG encode. The
atomic writer leaves no final file until encoding succeeds; stale ``.tmp`` files
are removed by the next cache cleanup.
"""

from concurrent.futures import Future
import logging
from dataclasses import dataclass
from pathlib import Path
from queue import Empty, Full, Queue
from threading import Lock, Thread
from typing import Callable

from PIL import Image

CacheWriter = Callable[[Image.Image, Path], Path]
_WorkItem = tuple[Future[Path], Image.Image, Path, CacheWriter, bool]
# A large capture remains referenced by the queued work item.  Keep only a
# small backlog so repeated captures cannot grow process memory without bound
# while the PNG encoder is slower than the user.
_QUEUE_MAXSIZE = 3
_QUEUE: Queue[_WorkItem | None] = Queue(maxsize=_QUEUE_MAXSIZE)
_STATE_LOCK = Lock()
_WORKER: Thread | None = None
_SHUTDOWN = False
_LOGGER = logging.getLogger("sunrise_capture.capture_cache_worker")


@dataclass
class CaptureCacheTask:
    future: Future[Path]

    @property
    def done(self) -> bool:
        return self.future.done()

    def result(self, timeout: float | None = None) -> Path:
        return Path(self.future.result(timeout=timeout))

    def cleanup_when_done(self, remover: Callable[[Path | None], None]) -> None:
        def _cleanup(future: Future[Path]) -> None:
            try:
                remover(Path(future.result()))
            except Exception as exc:
                _LOGGER.warning("deferred cache cleanup failed: %s", exc)
                return

        self.future.add_done_callback(_cleanup)


def _worker_loop() -> None:
    while True:
        item = _QUEUE.get()
        try:
            if item is None:
                return
            future, image, cache_dir, writer, close_source = item
            if not future.set_running_or_notify_cancel():
                if close_source:
                    image.close()
                continue
            try:
                result = Path(writer(image, cache_dir))
            except BaseException as exc:  # Future must preserve worker failures.
                future.set_exception(exc)
            else:
                future.set_result(result)
            finally:
                if close_source:
                    try:
                        image.close()
                    except Exception as exc:
                        _LOGGER.warning("cache worker source close failed: %s", exc)
        finally:
            _QUEUE.task_done()


def _ensure_worker() -> None:
    global _WORKER
    with _STATE_LOCK:
        if _SHUTDOWN:
            raise RuntimeError("capture cache worker is already shut down")
        if _WORKER is None or not _WORKER.is_alive():
            _WORKER = Thread(
                target=_worker_loop,
                name="SunriseCaptureCache",
                daemon=True,
            )
            _WORKER.start()


def submit_capture_cache(
    image: Image.Image,
    cache_dir: Path,
    *,
    writer: CacheWriter,
    close_source: bool = True,
) -> CaptureCacheTask:
    _ensure_worker()
    future: Future[Path] = Future()
    try:
        _QUEUE.put_nowait((future, image, Path(cache_dir), writer, bool(close_source)))
    except Full:
        if close_source:
            try:
                image.close()
            except Exception as exc:
                _LOGGER.warning("rejected cache source close failed: %s", exc)
        future.set_exception(
            RuntimeError("최근 캡처 캐시가 밀려 작업을 예약하지 못했습니다. 잠시 후 다시 시도해 주세요.")
        )
    return CaptureCacheTask(future=future)


def shutdown_capture_cache_worker(*, wait: bool = False) -> None:
    global _SHUTDOWN
    with _STATE_LOCK:
        if _SHUTDOWN:
            return
        _SHUTDOWN = True
    # Pending jobs are marked as failed; a currently running atomic write may
    # finish while the GUI is still closing, but the daemon never delays process exit.
    while True:
        try:
            item = _QUEUE.get_nowait()
        except Empty:
            break
        if item is not None:
            future, image, _cache_dir, _writer, close_source = item
            future.set_exception(RuntimeError("application is shutting down"))
            if close_source:
                try:
                    image.close()
                except Exception as exc:
                    _LOGGER.warning("queued cache source close failed: %s", exc)
        _QUEUE.task_done()
    try:
        _QUEUE.put_nowait(None)
    except Full:
        # The queue was drained above, so this is only a defensive guard for
        # a worker racing with shutdown. A daemon worker may finish naturally.
        pass
    worker = _WORKER
    if wait and worker is not None:
        worker.join(timeout=30.0)


__all__ = [
    "CaptureCacheTask",
    "shutdown_capture_cache_worker",
    "submit_capture_cache",
]
