from __future__ import annotations

"""Nonblocking before/after evidence capture using fixed global coordinates."""

from PySide6.QtCore import QRect, QTimer, Qt
from PySide6.QtWidgets import QDialog, QLabel, QPushButton, QVBoxLayout, QHBoxLayout

from ..core import grab_virtual_screen, crop_global_rect, log_error, log_info
from ..overlays import ImmediateAreaCaptureOverlay
from ..modules.capture.before_after_compare import compare_images


class BeforeAfterMixin:
    def open_before_after_capture(self):
        if getattr(self, "_before_after_pending", None) is not None:
            dialog = getattr(self, "_before_after_dialog", None)
            if dialog is not None and dialog.isVisible():
                dialog.raise_()
                dialog.activateWindow()
            return
        self.hide()
        QTimer.singleShot(260, self._open_before_after_selector)

    def _open_before_after_selector(self):
        try:
            screen, monitor = grab_virtual_screen()
            overlay = ImmediateAreaCaptureOverlay(screen, monitor)
            self._before_after_overlay = overlay
            overlay.captured.connect(self._before_after_first_captured)
            overlay.cancelled.connect(self._before_after_cancel)
            overlay.show()
            overlay.raise_()
            overlay.activateWindow()
        except Exception as exc:
            self._before_after_failed(exc)

    def _before_after_first_captured(self, image, rect):
        if image.width < 4 or image.height < 4:
            self._before_after_cancel()
            return
        self._before_after_pending = (image.copy(), QRect(rect))
        control = QDialog(None)
        control.setObjectName("BeforeAfterControl")
        control.setWindowTitle("Sunrise Capture - 전후 화면 비교")
        control.setWindowFlags(Qt.Tool | Qt.WindowStaysOnTopHint)
        control.setAttribute(Qt.WA_DeleteOnClose, True)
        control.setWindowModality(Qt.NonModal)
        control.setModal(False)
        control.setMinimumWidth(345)
        control.setStyleSheet("QDialog#BeforeAfterControl { background: white; } QPushButton { min-height: 30px; padding: 4px 9px; }")
        layout = QVBoxLayout(control)
        hint = QLabel("변경 전 화면을 확보했습니다. 대상 화면을 변경한 뒤\n'변경 후 캡처'를 누르세요. 같은 영역을 자동 비교합니다.")
        hint.setWordWrap(True)
        layout.addWidget(hint)
        row = QHBoxLayout()
        take = QPushButton("변경 후 캡처")
        cancel = QPushButton("취소")
        row.addWidget(take)
        row.addWidget(cancel)
        layout.addLayout(row)
        take.clicked.connect(control.accept)
        cancel.clicked.connect(control.reject)
        control.accepted.connect(self._before_after_take_after)
        control.rejected.connect(self._before_after_cancel)
        control.destroyed.connect(lambda *_: setattr(self, "_before_after_dialog", None))
        self._before_after_dialog = control
        control.show()

    def _before_after_take_after(self):
        # The picker has already closed; wait for DWM to remove it from the screen.
        self.hide()
        QTimer.singleShot(360, self._before_after_finish)

    def _before_after_finish(self):
        state = getattr(self, "_before_after_pending", None)
        if state is None:
            return
        before, rect = state
        self._before_after_pending = None
        try:
            current, monitor = grab_virtual_screen()
            after = crop_global_rect(current, monitor, rect)
            if after.size != before.size:
                raise ValueError("display geometry changed; identical-area comparison is not possible")
            result, metadata = compare_images(before, after)
            # The combined comparison image is evidence, not a physical screen
            # location. No pin-to-screen placement and no raw screenshots retained.
            combined_rect = QRect(rect.x(), rect.y(), result.width, result.height)
            self.process_capture(result, combined_rect, "Before-After Comparison", pin_to_screen=False)
            log_info(f"comparison audit: change={metadata['changed_percent']}% regions={metadata['change_regions']}")
        except Exception as exc:
            self._before_after_failed(exc)
        finally:
            before.close()

    def _before_after_cancel(self):
        state = getattr(self, "_before_after_pending", None)
        self._before_after_pending = None
        if state is not None:
            try:
                state[0].close()
            except Exception:
                pass
        self.showNormal()

    def _before_after_failed(self, error):
        log_error(f"before/after capture failed: {error}")
        self._before_after_cancel()
        self._show_topmost_notice("화면 비교를 완료하지 못했습니다. 화면 배치와 대상 영역을 확인해 주세요.", timeout_ms=3500)


__all__ = ["BeforeAfterMixin"]
