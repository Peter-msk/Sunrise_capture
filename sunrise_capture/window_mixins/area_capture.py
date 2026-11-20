from __future__ import annotations

from PIL import Image
from PySide6.QtCore import QRect, QTimer, Qt

from ..core import grab_virtual_screen, log_error
from ..overlays import ImmediateAreaCaptureOverlay


class AreaCaptureMixin:
    def capture_area(self):
        """
        영역 캡처: 드래그 후 마우스를 놓는 순간 즉시 캡처하고,
        캡처 이미지를 같은 위치의 플로우 창으로 맨 앞에 표시합니다.
        """
        old_overlay = getattr(self, "overlay", None)
        if old_overlay:
            try:
                old_overlay.close()
            except Exception as exc:
                log_error(f"nonfatal main_window_capture.py:299: {exc}")
            self.overlay = None

        self.hide()
        # 단축키 입력 직후에는 Ctrl/Shift 키 릴리즈와 창 포커스 전환이 겹칠 수 있으므로
        # 약간 더 기다린 뒤 오버레이를 띄워 마우스 입력이 바로 들어가게 합니다.
        QTimer.singleShot(260, self._capture_area_immediate_after_hide)

    def _capture_area_immediate_after_hide(self):
        img, monitor = grab_virtual_screen()
        overlay = ImmediateAreaCaptureOverlay(img, monitor)
        overlay.captured.connect(self._area_immediate_done)
        overlay.cancelled.connect(lambda: None)
        self.overlay = overlay
        overlay.show()
        overlay.raise_()
        overlay.activateWindow()
        overlay.setFocus(Qt.ActiveWindowFocusReason)
        QTimer.singleShot(30, lambda o=overlay: self._activate_immediate_overlay(o))
        QTimer.singleShot(120, lambda o=overlay: self._activate_immediate_overlay(o))

    def _activate_immediate_overlay(self, overlay):
        try:
            if overlay and overlay.isVisible():
                overlay.raise_()
                overlay.activateWindow()
                overlay.setFocus(Qt.ActiveWindowFocusReason)
                try:
                    overlay.grabMouse(Qt.CrossCursor)
                except Exception as exc:
                    log_error(f"nonfatal main_window_capture.py:331: {exc}")
                try:
                    overlay.grabKeyboard()
                except Exception as exc:
                    log_error(f"nonfatal main_window_capture.py:335: {exc}")
        except Exception as e:
            log_error(f"activate immediate overlay failed: {e}")

    def _area_immediate_done(self, cropped: Image.Image, global_rect: QRect):
        self.process_capture(cropped, global_rect, "Area Capture", pin_to_screen=True)


__all__ = ["AreaCaptureMixin"]
