from __future__ import annotations

import os
import shutil
import tempfile
import time
import traceback
import uuid
from pathlib import Path
from typing import Optional

from PySide6.QtCore import QObject, QRect, Signal

from ...core import log_error, log_info, next_filename
from ..core.settings_model import Settings
from .quality import fit_recording_size, get_recording_quality_preset
from .worker import RecordingCaptureThread, RecordingEncoderThread

class ScreenRecorder(QObject):
    """GUI-thread facade over the threaded recording pipeline.

    The facade owns no MSS/OpenCV frame loop. Capture/resize and VideoWriter
    encoding run in dedicated QThreads connected through a bounded queue.
    """

    started = Signal(str)
    finished = Signal(Path)
    failed = Signal(str)

    def __init__(self, settings: Settings, parent=None):
        super().__init__(parent)
        self.settings = settings
        self.rect = QRect()
        self.output_size = (1920, 1080)
        self.output_path: Optional[Path] = None
        self.temporary_output_path: Optional[Path] = None
        self.fps = 30
        self.frame_count = 0
        self.started_at = 0.0
        self.quality_preset_key = "standard"
        self.quality_preset = get_recording_quality_preset("standard")
        self.paused = False
        self.dropped_frames = 0
        self.duplicated_frames = 0
        self._active = False
        self._stopping = False
        self._terminal_failure: Optional[str] = None
        self._frame_queue = None
        self._capture_thread: Optional[RecordingCaptureThread] = None
        self._encoder_thread: Optional[RecordingEncoderThread] = None


    def is_recording(self) -> bool:
        return bool(self._active)

    def is_paused(self) -> bool:
        return bool(self.paused and self.is_recording())

    def pause(self) -> bool:
        if not self.is_recording() or self.paused or self._stopping:
            return False
        self.paused = True
        if self._capture_thread is not None:
            self._capture_thread.set_paused(True)
        return True

    def resume(self) -> bool:
        if not self.is_recording() or not self.paused or self._stopping:
            return False
        self.paused = False
        if self._capture_thread is not None:
            self._capture_thread.set_paused(False)
        return True

    def start(self, rect: QRect, preset_key: Optional[str] = None, fps: Optional[int] = None) -> bool:
        if self.is_recording():
            return False
        if rect.width() < 8 or rect.height() < 8:
            self.failed.emit("녹화 영역이 너무 작습니다.")
            return False

        selected_key = preset_key or getattr(self.settings, "recording_quality_preset", "standard")
        self.quality_preset = get_recording_quality_preset(selected_key)
        self.quality_preset_key = self.quality_preset["key"]
        self.rect = QRect(rect)
        target_fps = self.quality_preset["fps"] if fps is None else fps
        self.fps = max(5, min(60, int(target_fps)))
        self.output_size = fit_recording_size(
            self.rect.width(),
            self.rect.height(),
            self.quality_preset["max_w"],
            self.quality_preset["max_h"],
        )
        self.output_path = next_filename(self.settings, "mp4")
        self._cleanup_stale_temporary_outputs(self.output_path.parent)
        self.temporary_output_path = self.output_path.with_name(
            f".sunrise_recording_{uuid.uuid4().hex}.mp4"
        )

        try:
            usage = shutil.disk_usage(self.output_path.parent)
            min_free = int(self.quality_preset["min_free_mb"]) * 1024 * 1024
            if usage.free < min_free:
                self.failed.emit(
                    f"녹화 저장 공간이 부족합니다.\n"
                    f"선택 품질: {self.quality_preset['name']}\n"
                    f"최소 {self.quality_preset['min_free_mb']}MB 이상의 여유 공간이 필요합니다."
                )
                return False
            with tempfile.NamedTemporaryFile(
                mode="wb",
                prefix=".sunrise_record_write_test_",
                suffix=".tmp",
                dir=self.output_path.parent,
                delete=False,
            ) as test_file:
                test_file.write(b"ok")
                test_file.flush()
                try:
                    os.fsync(test_file.fileno())
                except OSError:
                    pass
            Path(test_file.name).unlink(missing_ok=True)
        except Exception as exc:
            log_error(f"recording save path validation failed: {exc}")
            self.failed.emit(f"녹화 저장 폴더를 사용할 수 없습니다.\n{exc}")
            return False

        try:
            import queue

            self._frame_queue = queue.Queue(maxsize=4)
            self._terminal_failure = None
            self._stopping = False
            self.paused = False
            self.frame_count = 0
            self.dropped_frames = 0
            self.duplicated_frames = 0

            self._encoder_thread = RecordingEncoderThread(
                output_path=self.output_path,
                temporary_output_path=self.temporary_output_path,
                output_size=self.output_size,
                fps=self.fps,
                quality=int(self.quality_preset["quality"]),
                frame_queue=self._frame_queue,
                parent=self,
            )
            self._capture_thread = RecordingCaptureThread(
                rect=(self.rect.x(), self.rect.y(), self.rect.width(), self.rect.height()),
                output_size=self.output_size,
                fps=self.fps,
                show_clicks=bool(getattr(self.settings, "recording_show_clicks", True)),
                frame_queue=self._frame_queue,
                parent=self,
            )
            self._encoder_thread.ready.connect(self._on_encoder_ready)
            self._encoder_thread.completed.connect(self._on_encoder_completed)
            self._encoder_thread.failed.connect(self._on_encoder_failed)
            self._capture_thread.failed.connect(self._on_capture_failed)
            self._capture_thread.frame_dropped.connect(self._on_frame_dropped)
            self._capture_thread.finished.connect(
                lambda thread=self._capture_thread: self._recording_qthread_finished("_capture_thread", thread)
            )
            self._encoder_thread.finished.connect(
                lambda thread=self._encoder_thread: self._recording_qthread_finished("_encoder_thread", thread)
            )
            self._active = True
            self._encoder_thread.start()
            return True
        except Exception as exc:
            log_error(f"recording threaded setup failed: {exc}\n{traceback.format_exc()}")
            self._active = False
            self._cleanup_partial_output()
            self.failed.emit(str(exc))
            return False

    def _on_encoder_ready(self, codec_label: str) -> None:
        if not self._active:
            return
        if self._stopping:
            if self._encoder_thread is not None:
                self._encoder_thread.abort()
            return
        try:
            log_info(
                "recording writer opened on worker thread: "
                f"preset={self.quality_preset_key}, codec={codec_label}, fps={self.fps}, "
                f"quality={self.quality_preset['quality']}, output_size={self.output_size}"
            )
            capture_thread = self._capture_thread
            if capture_thread is None:
                raise RuntimeError("녹화 캡처 worker가 준비되지 않았습니다.")
            capture_thread.start()
            self.started.emit(str(codec_label))
        except Exception as exc:
            self._terminal_failure = str(exc)
            if self._encoder_thread is not None:
                self._encoder_thread.abort()

    def _on_frame_dropped(self, total: int) -> None:
        self.dropped_frames = max(self.dropped_frames, int(total))

    def _on_capture_failed(self, message: str) -> None:
        if not self._terminal_failure:
            self._terminal_failure = str(message)
        self._stopping = True
        if self._capture_thread is not None:
            self._capture_thread.request_stop()
        if self._encoder_thread is not None:
            # A capture failure must never be published as a playable-looking
            # partial MP4 while the queued failure callback is pending.
            self._encoder_thread.abort()

    def _on_encoder_failed(self, message: str) -> None:
        if not self._terminal_failure:
            self._terminal_failure = str(message)
        if self._capture_thread is not None and self._capture_thread.isRunning():
            self._capture_thread.request_stop()
        self._finish_failure(self._terminal_failure or str(message))

    def _on_encoder_completed(self, path: Path, written_frames: int, duplicated_frames: int) -> None:
        self.frame_count = max(0, int(written_frames))
        self.duplicated_frames = max(0, int(duplicated_frames))
        if self._terminal_failure:
            self._cleanup_partial_output()
            self._finish_failure(self._terminal_failure)
            return
        self._active = False
        self._stopping = False
        self.paused = False
        log_info(
            "recording worker completed: "
            f"frames={self.frame_count}, duplicated={self.duplicated_frames}, "
            f"dropped={self.dropped_frames}, path={path}"
        )
        self.finished.emit(Path(path))
        self._frame_queue = None

    def stop(self):
        if not self.is_recording() or self._stopping:
            return
        self._stopping = True
        self.paused = False
        capture_thread = self._capture_thread
        if capture_thread is not None and capture_thread.isRunning():
            capture_thread.set_paused(False)
            capture_thread.request_stop()
        # A normal stop is graceful: the capture worker places its sentinel
        # after the last frame, allowing the encoder to drain the queue and
        # publish a complete MP4.  Emergency paths use abort() below.

    def abort(self, message: str) -> None:
        """Fail-closed emergency stop used when recording UI setup fails.

        The encoder may already be open when the GUI receives ``started``.
        Mark the session as a terminal failure before requesting worker stop so
        any partially written output is deleted instead of being reported as a
        successful recording.
        """
        if not self.is_recording() and not self._stopping:
            return
        if not self._terminal_failure:
            self._terminal_failure = str(message)
        self._stopping = True
        self.paused = False
        capture_thread = self._capture_thread
        if capture_thread is not None and capture_thread.isRunning():
            capture_thread.set_paused(False)
            capture_thread.request_stop()
        if self._encoder_thread is not None:
            # Abort is intentionally distinct from the normal stop path: a
            # failed recording-control UI must never be published as a valid
            # recording while the capture worker is unwinding.
            self._encoder_thread.abort()

    def shutdown(self, timeout_ms: int = 10000) -> bool:
        """Stop and join worker threads during application shutdown."""
        if self.is_recording():
            self.stop()
        deadline = time.monotonic() + max(0, int(timeout_ms)) / 1000.0
        capture = self._capture_thread
        encoder = self._encoder_thread
        if capture is not None and capture.isRunning():
            remaining = max(0, int((deadline - time.monotonic()) * 1000))
            capture.wait(min(remaining, 2500))
        if encoder is not None and encoder.isRunning():
            remaining = max(0, int((deadline - time.monotonic()) * 1000))
            encoder.wait(remaining)
        still_running = bool(
            (capture is not None and capture.isRunning())
            or (encoder is not None and encoder.isRunning())
        )
        if still_running:
            log_error("recording workers did not finish before shutdown timeout")
        return not still_running

    def _finish_failure(self, message: str) -> None:
        if not self._active and not self._stopping:
            return
        self._active = False
        self._stopping = False
        self.paused = False
        self._cleanup_partial_output()
        self.failed.emit(str(message))
        self._frame_queue = None

    def _cleanup_partial_output(self) -> None:
        for path in (self.temporary_output_path,):
            if path and Path(path).exists():
                try:
                    Path(path).unlink()
                except Exception as exc:
                    log_error(f"recording temporary cleanup failed: {exc}")
        path = self.output_path
        if self._terminal_failure and path and Path(path).exists():
            try:
                Path(path).unlink()
            except Exception as exc:
                log_error(f"recording partial cleanup failed: {exc}")

    @staticmethod
    def _cleanup_stale_temporary_outputs(directory: Path) -> None:
        """Remove only our hidden MP4 staging files before a new recording."""
        try:
            for temporary in Path(directory).glob(".sunrise_recording_*.mp4"):
                try:
                    temporary.unlink(missing_ok=True)
                except OSError as exc:
                    log_error(f"stale recording temporary cleanup failed: {exc}")
        except OSError as exc:
            log_error(f"recording temporary scan failed: {exc}")

    def _recording_qthread_finished(self, attr_name: str, thread) -> None:
        """Release one finished QThread without leaving a dangling wrapper reference."""
        if getattr(self, attr_name, None) is thread:
            setattr(self, attr_name, None)
        try:
            thread.deleteLater()
        except RuntimeError:
            # Qt may already have deleted the wrapper during application teardown.
            return
        except Exception as exc:
            log_error(f"recording thread cleanup failed: {exc}")



__all__ = ["ScreenRecorder"]
