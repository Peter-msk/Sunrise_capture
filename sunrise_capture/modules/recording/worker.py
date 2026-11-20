from __future__ import annotations

"""Bounded-queue QThread workers for screen recording.

Design goals:
- MSS capture / numpy conversion / resize never runs on the GUI thread.
- VideoWriter.open/write/release stays on one encoder thread.
- A small bounded queue prevents unlimited RAM growth when encoding is slower
  than capture.  The capture side drops the oldest queued frame first so the
  recording remains close to real time instead of accumulating seconds of lag.
- Active timestamps exclude pause duration.  The encoder duplicates a small
  number of prior frames when necessary to keep normal short stalls from
  shortening the produced video.
"""

import ctypes
import logging
import ctypes.wintypes
import os
import queue
import time
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from threading import Event, Lock
from typing import Any, Optional, Tuple

from PySide6.QtCore import QThread, Signal


_LOGGER = logging.getLogger(__name__)


@lru_cache(maxsize=1)
def load_recording_dependencies():
    try:
        import cv2
        import mss
        import numpy as np
    except ImportError as exc:  # pragma: no cover - exercised on Windows runtime validation.
        raise RuntimeError(
            "화면 녹화 구성요소를 불러오지 못했습니다. "
            "requirements-lock-py312-win64.txt 기준으로 다시 설치하세요."
        ) from exc
    return cv2, mss, np


def open_video_writer(
    output_path: Path,
    fps: int,
    output_size: Tuple[int, int],
    quality: int = 100,
):
    """Open the best available MP4 writer, preserving the existing codec order."""
    cv2, _mss, _np = load_recording_dependencies()
    codec_candidates = [
        ("avc1", "H.264/AVC"),
        ("H264", "H.264"),
        ("X264", "H.264/x264"),
        ("mp4v", "MPEG-4/mp4v fallback"),
    ]
    quality = max(1, min(100, int(quality)))
    quality_prop = getattr(cv2, "VIDEOWRITER_PROP_QUALITY", None)
    params = [int(quality_prop), quality] if quality_prop is not None else []
    errors: list[str] = []

    for fourcc_text, label in codec_candidates:
        fourcc = cv2.VideoWriter_fourcc(*fourcc_text)
        writer = None
        try:
            if params:
                try:
                    writer = cv2.VideoWriter(
                        str(output_path), fourcc, float(fps), output_size, params
                    )
                except Exception:
                    writer = None
            if writer is None or not writer.isOpened():
                if writer is not None:
                    writer.release()
                writer = cv2.VideoWriter(str(output_path), fourcc, float(fps), output_size)
            if writer is not None and writer.isOpened():
                if quality_prop is not None:
                    try:
                        writer.set(int(quality_prop), quality)
                    except Exception as exc:
                        _LOGGER.debug("VideoWriter quality property is unsupported: %s", exc)
                return writer, label
        except Exception as exc:
            errors.append(f"{fourcc_text}: {exc}")
        finally:
            if writer is not None and not writer.isOpened():
                try:
                    writer.release()
                except Exception as exc:
                    _LOGGER.debug("VideoWriter cleanup failed for rejected codec: %s", exc)

    detail = "; ".join(errors[-3:]) if errors else "usable MP4 codec was not found"
    raise RuntimeError(f"MP4 저장 코덱을 열지 못했습니다. {detail}")


@dataclass(slots=True)
class RecordingFrame:
    active_elapsed: float
    image: Any


class RecordingCaptureThread(QThread):
    failed = Signal(str)
    capture_stopped = Signal()
    frame_dropped = Signal(int)

    def __init__(
        self,
        *,
        rect: Tuple[int, int, int, int],
        output_size: Tuple[int, int],
        fps: int,
        show_clicks: bool,
        frame_queue: "queue.Queue[RecordingFrame | None]",
        parent=None,
    ):
        super().__init__(parent)
        self.rect = tuple(int(v) for v in rect)
        self.output_size = tuple(int(v) for v in output_size)
        self.fps = max(5, min(60, int(fps)))
        self.show_clicks = bool(show_clicks)
        self.frame_queue = frame_queue
        self._stop_event = Event()
        self._pause_event = Event()
        self._state_lock = Lock()
        self._pause_started: Optional[float] = None
        self._paused_total = 0.0
        self._started_monotonic = 0.0
        self.dropped_frames = 0

    def request_stop(self) -> None:
        self._stop_event.set()
        self._pause_event.clear()

    def set_paused(self, paused: bool) -> None:
        now = time.perf_counter()
        with self._state_lock:
            if paused:
                if not self._pause_event.is_set():
                    self._pause_started = now
                    self._pause_event.set()
            else:
                if self._pause_event.is_set():
                    if self._pause_started is not None:
                        self._paused_total += max(0.0, now - self._pause_started)
                    self._pause_started = None
                    self._pause_event.clear()

    def _active_elapsed(self, now: float) -> float:
        with self._state_lock:
            paused_total = self._paused_total
            if self._pause_event.is_set() and self._pause_started is not None:
                paused_total += max(0.0, now - self._pause_started)
        return max(0.0, now - self._started_monotonic - paused_total)

    def _draw_click_indicator(self, frame, cv2) -> None:
        if not self.show_clicks or os.name != "nt":
            return
        try:
            if not (int(ctypes.windll.user32.GetAsyncKeyState(0x01)) & 0x8000):
                return
            point = ctypes.wintypes.POINT()
            if not ctypes.windll.user32.GetCursorPos(ctypes.byref(point)):
                return
            left, top, width, height = self.rect
            local_x = int(point.x) - left
            local_y = int(point.y) - top
            if not (0 <= local_x < width and 0 <= local_y < height):
                return
            scale_x = self.output_size[0] / max(1, width)
            scale_y = self.output_size[1] / max(1, height)
            center = (int(local_x * scale_x), int(local_y * scale_y))
            radius = max(8, round(min(self.output_size) / 90))
            cv2.circle(frame, center, radius, (0, 40, 255), 3, lineType=cv2.LINE_AA)
        except Exception:
            # Click decoration is best effort and must never terminate recording.
            return

    def _put_latest(self, packet: RecordingFrame) -> None:
        try:
            self.frame_queue.put_nowait(packet)
            return
        except queue.Full:
            pass

        # Bounded latency policy: discard one stale frame and keep the newest.
        try:
            stale = self.frame_queue.get_nowait()
            self.frame_queue.task_done()
            if stale is not None:
                self.dropped_frames += 1
                self.frame_dropped.emit(self.dropped_frames)
        except queue.Empty:
            pass
        try:
            self.frame_queue.put_nowait(packet)
        except queue.Full:
            self.dropped_frames += 1
            self.frame_dropped.emit(self.dropped_frames)

    def run(self) -> None:  # noqa: D401 - QThread entry point.
        sct = None
        try:
            cv2, mss_module, np = load_recording_dependencies()
            sct = mss_module.MSS()
            left, top, width, height = self.rect
            mon = {"left": left, "top": top, "width": width, "height": height}
            period = 1.0 / float(self.fps)
            self._started_monotonic = time.perf_counter()
            next_deadline = self._started_monotonic

            while not self._stop_event.is_set():
                if self._pause_event.is_set():
                    self._stop_event.wait(0.02)
                    next_deadline = time.perf_counter()
                    continue

                now = time.perf_counter()
                if now < next_deadline:
                    self._stop_event.wait(min(next_deadline - now, 0.02))
                    continue

                # If capture falls behind, jump to the current cadence instead of
                # running a tight catch-up loop that would make the UI/CPU worse.
                if now - next_deadline > period:
                    missed = int((now - next_deadline) / period)
                    self.dropped_frames += max(0, missed)
                    if missed:
                        self.frame_dropped.emit(self.dropped_frames)
                    next_deadline += missed * period

                raw = np.asarray(sct.grab(mon))
                frame = cv2.cvtColor(raw, cv2.COLOR_BGRA2BGR)
                if (frame.shape[1], frame.shape[0]) != self.output_size:
                    interp = cv2.INTER_AREA if (
                        frame.shape[1] > self.output_size[0]
                        or frame.shape[0] > self.output_size[1]
                    ) else cv2.INTER_LANCZOS4
                    frame = cv2.resize(frame, self.output_size, interpolation=interp)
                self._draw_click_indicator(frame, cv2)
                self._put_latest(RecordingFrame(self._active_elapsed(time.perf_counter()), frame))
                next_deadline += period
        except Exception as exc:
            self.failed.emit(str(exc))
        finally:
            if sct is not None:
                try:
                    sct.close()
                except Exception as exc:
                    _LOGGER.debug("MSS cleanup failed during recording shutdown: %s", exc)
            # Encoder termination marker. Make room for it even when queue is full.
            while True:
                try:
                    self.frame_queue.put_nowait(None)
                    break
                except queue.Full:
                    try:
                        self.frame_queue.get_nowait()
                        self.frame_queue.task_done()
                    except queue.Empty:
                        break
            self.capture_stopped.emit()


class RecordingEncoderThread(QThread):
    ready = Signal(str)
    completed = Signal(object, int, int)
    failed = Signal(str)

    def __init__(
        self,
        *,
        output_path: Path,
        temporary_output_path: Path,
        output_size: Tuple[int, int],
        fps: int,
        quality: int,
        frame_queue: "queue.Queue[RecordingFrame | None]",
        parent=None,
    ):
        super().__init__(parent)
        self.output_path = Path(output_path)
        self.temporary_output_path = Path(temporary_output_path)
        self.output_size = tuple(int(v) for v in output_size)
        self.fps = max(5, min(60, int(fps)))
        self.quality = max(1, min(100, int(quality)))
        self.frame_queue = frame_queue
        self._abort_event = Event()
        self.written_frames = 0
        self.duplicated_frames = 0

    def abort(self) -> None:
        self._abort_event.set()
        try:
            self.frame_queue.put_nowait(None)
        except queue.Full:
            pass

    def run(self) -> None:  # noqa: D401 - QThread entry point.
        writer = None
        last_frame = None
        terminal_error: Optional[Exception] = None
        published = False
        try:
            writer, codec_label = open_video_writer(
                self.temporary_output_path,
                self.fps,
                self.output_size,
                quality=self.quality,
            )
            self.ready.emit(codec_label)

            while not self._abort_event.is_set():
                try:
                    packet = self.frame_queue.get(timeout=0.20)
                except queue.Empty:
                    continue
                try:
                    if packet is None:
                        break
                    frame = packet.image
                    target_total = max(1, int(round(packet.active_elapsed * self.fps)) + 1)
                    if last_frame is not None and self.written_frames < target_total - 1:
                        duplicates_needed = target_total - 1 - self.written_frames
                        # Prevent a long stall from turning into an expensive
                        # minutes-long catch-up write. Normal short stalls are filled.
                        duplicates = min(duplicates_needed, max(2, self.fps // 3))
                        for _ in range(duplicates):
                            writer.write(last_frame)
                        self.written_frames += duplicates
                        self.duplicated_frames += duplicates
                    writer.write(frame)
                    self.written_frames += 1
                    last_frame = frame
                finally:
                    self.frame_queue.task_done()
        except Exception as exc:
            terminal_error = exc
        finally:
            if writer is not None:
                try:
                    writer.release()
                except Exception as exc:
                    if terminal_error is None:
                        terminal_error = exc

        if terminal_error is not None:
            self.failed.emit(str(terminal_error))
        elif self.written_frames <= 0:
            self.failed.emit("녹화된 프레임이 없어 파일을 저장하지 않았습니다.")
        else:
            try:
                if self._abort_event.is_set():
                    raise InterruptedError("recording aborted")
                if not self.temporary_output_path.is_file() or self.temporary_output_path.stat().st_size <= 0:
                    self.failed.emit("녹화 파일이 생성되지 않아 저장을 완료하지 못했습니다.")
                else:
                    os.replace(self.temporary_output_path, self.output_path)
                    published = True
            except InterruptedError:
                self.failed.emit("녹화가 중단되었습니다.")
            except Exception as exc:
                self.failed.emit(str(exc))
            if published:
                self.completed.emit(self.output_path, self.written_frames, self.duplicated_frames)

        if not published:
            try:
                self.temporary_output_path.unlink(missing_ok=True)
            except OSError as exc:
                _LOGGER.debug("recording temporary cleanup failed: %s", exc)
