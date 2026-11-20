from __future__ import annotations

"""Background batch JPEG encoder for multi-area captures."""

import logging
import os
from pathlib import Path
from typing import Iterable

from PIL import Image
from PySide6.QtCore import QThread, Signal

from .output_resolution import resize_capture_for_output


_LOGGER = logging.getLogger(__name__)


class MultiJpegSaveThread(QThread):
    progress = Signal(int, int, int)  # completed, total, area index
    completed = Signal(object)       # list[Path]
    failed = Signal(str)
    cancelled = Signal()

    def __init__(
        self,
        *,
        base_image: Image.Image,
        monitor: dict,
        areas: Iterable[tuple[int, tuple[int, int, int, int]]],
        output_dir: Path,
        quality: int,
        resolution_percent: int,
        parent=None,
    ):
        super().__init__(parent)
        self.base_image = base_image
        self.monitor = dict(monitor)
        self.areas = [(int(index), tuple(int(v) for v in rect)) for index, rect in areas]
        self.output_dir = Path(output_dir)
        self.quality = max(1, min(100, int(quality)))
        self.resolution_percent = int(resolution_percent)
        self._created: list[Path] = []

    def cancel(self) -> None:
        self.requestInterruption()

    def _crop(self, rect: tuple[int, int, int, int]) -> Image.Image:
        x, y, width, height = rect
        local_x = max(0, x - int(self.monitor["left"]))
        local_y = max(0, y - int(self.monitor["top"]))
        width = min(max(0, width), self.base_image.width - local_x)
        height = min(max(0, height), self.base_image.height - local_y)
        if width <= 0 or height <= 0:
            raise ValueError(f"캡처 영역이 가상 화면 범위를 벗어났습니다: {rect}")
        return self.base_image.crop((local_x, local_y, local_x + width, local_y + height))

    def _cleanup_partial_batch(self) -> None:
        for path in self._created:
            try:
                path.unlink(missing_ok=True)
            except Exception as exc:
                _LOGGER.debug("partial JPEG cleanup failed for %s: %s", path, exc)
        try:
            if self.output_dir.exists() and not any(self.output_dir.iterdir()):
                self.output_dir.rmdir()
        except Exception as exc:
            _LOGGER.debug("empty JPEG output directory cleanup failed: %s", exc)

    def run(self) -> None:
        succeeded = False
        try:
            self.output_dir.mkdir(parents=True, exist_ok=True)
            total = len(self.areas)
            for completed_count, (box_index, rect) in enumerate(self.areas, start=1):
                if self.isInterruptionRequested():
                    self._cleanup_partial_batch()
                    self.cancelled.emit()
                    return
                cropped = self._crop(rect)
                output_image = cropped
                rgb = None
                temporary = self.output_dir / f".{box_index:03d}.jpg.tmp"
                output = self.output_dir / f"{box_index:03d}.jpg"
                try:
                    output_image = resize_capture_for_output(cropped, self.resolution_percent)
                    rgb = output_image if output_image.mode == "RGB" else output_image.convert("RGB")
                    rgb.save(
                        temporary,
                        format="JPEG",
                        quality=self.quality,
                        optimize=True,
                        subsampling=0,
                    )
                    with temporary.open("r+b") as stream:
                        stream.flush()
                        try:
                            os.fsync(stream.fileno())
                        except OSError as exc:
                            _LOGGER.debug("temporary JPEG fsync is unsupported: %s", exc)
                    os.replace(temporary, output)
                    self._created.append(output)
                finally:
                    try:
                        temporary.unlink(missing_ok=True)
                    except Exception as exc:
                        _LOGGER.debug("temporary JPEG cleanup failed: %s", exc)
                    if rgb is not None and rgb is not output_image:
                        rgb.close()
                    if output_image is not cropped:
                        output_image.close()
                    cropped.close()
                self.progress.emit(completed_count, total, box_index)
            succeeded = True
            self.completed.emit(list(self._created))
        except Exception as exc:
            self._cleanup_partial_batch()
            self.failed.emit(str(exc))
        finally:
            try:
                self.base_image.close()
            except Exception as exc:
                _LOGGER.debug("multi JPEG source image cleanup failed: %s", exc)
            if not succeeded and self.isInterruptionRequested():
                self._cleanup_partial_batch()
