from __future__ import annotations

import ctypes
import os
import re
import time

from PIL import Image

from .models import CaptureMetadata, CaptureRegion, ScrollCaptureSettings
from .qt_compat import (
    QT_IMPORT_ERROR, QDialog, QFont, QGuiApplication, QHBoxLayout, QLabel,
    QPoint, QProgressBar, QPushButton, QRect, QThread, QTimer, Qt, QVBoxLayout,
    QWidget, Signal,
)
from .worker import ScrollCaptureWorker

if QT_IMPORT_ERROR is None:
    class ScrollCaptureController(QDialog):
        capture_completed = Signal(object, object)
        capture_failed = Signal(str, str)
        lifecycle_finished = Signal()

        def __init__(
            self,
            region: CaptureRegion,
            settings: ScrollCaptureSettings | None = None,
            parent: QWidget | None = None,
        ) -> None:
            super().__init__(parent)
            self.region = region
            self.settings = settings or ScrollCaptureSettings()
            self._thread: QThread | None = None
            self._worker: ScrollCaptureWorker | None = None
            self._closing_after_finish = False
            self._terminal_emitted = False
            self._started_at = 0.0
            self._minimum_confidence: float | None = None

            self.setWindowTitle("Sunrise Capture · 스크롤 캡처")
            self.setWindowFlags(
                Qt.WindowType.Tool
                | Qt.WindowType.WindowStaysOnTopHint
                | Qt.WindowType.CustomizeWindowHint
                | Qt.WindowType.WindowTitleHint
            )
            self.setModal(False)
            self.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose, True)
            self.setFixedWidth(430)
            self.setProperty("sunrise_click_safe_popup", True)
            self._build_ui()

        def _build_ui(self) -> None:
            layout = QVBoxLayout(self)
            layout.setContentsMargins(18, 16, 18, 16)
            layout.setSpacing(10)

            title = QLabel("웹페이지 스크롤 캡처 중")
            title.setFont(QFont("Malgun Gothic", 11, QFont.Weight.Bold))
            layout.addWidget(title)

            self.status_label = QLabel("캡처를 준비하고 있습니다.")
            self.status_label.setWordWrap(True)
            self.status_label.setMinimumHeight(44)
            layout.addWidget(self.status_label)

            self.progress_bar = QProgressBar()
            self.progress_bar.setRange(0, 0)
            self.progress_bar.setTextVisible(False)
            layout.addWidget(self.progress_bar)

            button_row = QHBoxLayout()
            button_row.addStretch(1)
            self.stop_button = QPushButton("현재까지 저장하고 중지")
            self.stop_button.clicked.connect(self.request_stop)
            button_row.addWidget(self.stop_button)
            layout.addLayout(button_row)

        def start(self) -> None:
            self._started_at = time.monotonic()
            self._position_outside_capture_region()
            self.show()
            self.raise_()
            self.activateWindow()
            QTimer.singleShot(40, self._exclude_window_from_capture)
            QTimer.singleShot(self.settings.initial_hide_delay_ms, self._start_worker)

        def _start_worker(self) -> None:
            if self._thread is not None:
                return
            thread = QThread(self)
            worker = ScrollCaptureWorker(self.region, self.settings)
            worker.moveToThread(thread)
            thread.started.connect(worker.run)
            worker.progress.connect(self._on_progress)
            worker.completed.connect(self._on_completed)
            worker.failed.connect(self._on_failed)
            worker.finished.connect(thread.quit)
            worker.finished.connect(worker.deleteLater)
            thread.finished.connect(thread.deleteLater)
            thread.finished.connect(self._on_thread_finished)
            self._thread = thread
            self._worker = worker
            thread.start()

        def request_stop(self) -> None:
            if self._worker is not None:
                self.status_label.setText("현재까지 캡처한 내용을 정리하고 있습니다.")
                self.stop_button.setEnabled(False)
                self._worker.request_stop()

        def _on_progress(self, frame_no: int, output_height: int, message: str) -> None:
            confidence_match = re.search(r"(?:confidence|신뢰도)\s*[:=]?\s*(\d+(?:\.\d+)?)\s*%?", str(message), re.IGNORECASE)
            if confidence_match:
                try:
                    value = float(confidence_match.group(1))
                    if value <= 1.0:
                        value *= 100.0
                    self._minimum_confidence = value if self._minimum_confidence is None else min(self._minimum_confidence, value)
                except Exception:
                    pass
            elapsed = max(0, int(time.monotonic() - self._started_at)) if self._started_at else 0
            diagnostics = f"경과 {elapsed // 60:02d}:{elapsed % 60:02d}"
            if self._minimum_confidence is not None:
                diagnostics += f" · 최저 정렬 신뢰도 {self._minimum_confidence:.0f}%"
            self.status_label.setText(
                f"{message}\n현재 {frame_no}개 화면 · 본문 높이 {output_height:,}px · {diagnostics}"
            )

        def _on_completed(self, image: Image.Image, metadata: CaptureMetadata) -> None:
            self.status_label.setText("긴 이미지를 완성했습니다.")
            self.stop_button.setEnabled(False)
            # Transfer the PIL image to the GUI-thread session without creating a
            # second full-size QImage. The session converts only when a QImage result
            # is explicitly requested; the integrated MainWindow uses native PIL delivery.
            self.capture_completed.emit(image, metadata)
            self._closing_after_finish = True

        def _on_failed(self, message: str, details: str) -> None:
            self.capture_failed.emit(message, details)
            self.status_label.setText(f"스크롤 캡처 실패: {message}")
            self.stop_button.setEnabled(False)
            self._closing_after_finish = True

        def _on_thread_finished(self) -> None:
            self._worker = None
            self._thread = None
            # Do not depend on QDialog.finished/close semantics for session release.
            # Windows builds previously retained an active session after the dialog
            # disappeared.  This explicit terminal signal is emitted exactly once.
            self._emit_lifecycle_finished_once()
            self.close()

        def _emit_lifecycle_finished_once(self) -> None:
            if self._terminal_emitted:
                return
            self._terminal_emitted = True
            self.lifecycle_finished.emit()

        def closeEvent(self, event) -> None:  # noqa: N802
            if self._thread is not None and self._thread.isRunning():
                self.request_stop()
                event.ignore()
                return
            self._emit_lifecycle_finished_once()
            event.accept()

        def _position_outside_capture_region(self) -> None:
            screens = list(QGuiApplication.screens())
            if not screens:
                return
            screen_index = max(0, min(int(self.region.screen_index), len(screens) - 1))
            screen = screens[screen_index]
            available = screen.availableGeometry()
            target = QRect(
                self.region.x,
                self.region.y,
                self.region.width,
                self.region.height,
            )
            self.adjustSize()
            width = self.width()
            height = self.height()
            candidates = [
                QPoint(target.left(), target.top() - height - 12),
                QPoint(target.left(), target.bottom() + 12),
                QPoint(target.left() - width - 12, target.top()),
                QPoint(target.right() + 12, target.top()),
                QPoint(available.right() - width - 12, available.top() + 12),
            ]
            for point in candidates:
                rect = QRect(point, self.size())
                if available.contains(rect) and not rect.intersects(target):
                    self.move(point)
                    return
            self.move(available.right() - width - 12, available.top() + 12)

        def _exclude_window_from_capture(self) -> None:
            if os.name != "nt":
                return
            try:
                hwnd = int(self.winId())
                # Windows 10 2004+: exclude the progress controller from desktop
                # capture APIs.  If unsupported, positioning outside the region
                # remains the fallback.
                wda_excludefromcapture = 0x00000011
                ctypes.windll.user32.SetWindowDisplayAffinity(
                    ctypes.c_void_p(hwnd), wda_excludefromcapture
                )
            except Exception:
                pass
else:
    class ScrollCaptureController:  # pragma: no cover
        def __init__(self, *_args, **_kwargs) -> None:
            raise RuntimeError(f"PySide6를 불러올 수 없습니다: {QT_IMPORT_ERROR}")

__all__ = ["ScrollCaptureController"]
