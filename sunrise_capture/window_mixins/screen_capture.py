from __future__ import annotations

from PySide6.QtCore import QRect, QTimer, Qt

from ..core import active_window_rect, crop_global_rect, grab_monitor, grab_virtual_screen, log_error


class ScreenCaptureMixin:
    def capture_fullscreen(self):
        self.hide()
        QTimer.singleShot(160, self._capture_fullscreen_after_hide)

    def _capture_fullscreen_after_hide(self):
        img, monitor = grab_virtual_screen()
        rect = QRect(int(monitor["left"]), int(monitor["top"]), img.width, img.height)
        self.process_capture(img, rect, "Full Screen", pin_to_screen=False)

    def _capture_monitor_after_hide(self, idx: int):
        img, monitor = grab_monitor(idx)
        rect = QRect(int(monitor["left"]), int(monitor["top"]), img.width, img.height)
        self.process_capture(img, rect, f"Monitor {idx}", pin_to_screen=False)

    def open_window_capture_dialog(self):
        """Open the window picker without a nested/modal Qt event loop."""
        from ..window_capture_dialog import WindowCaptureDialog

        previous = getattr(self, "_window_capture_dialog", None)
        if previous is not None:
            try:
                if previous.isVisible():
                    previous.raise_()
                    previous.activateWindow()
                    return
            except RuntimeError:
                pass
        dialog = WindowCaptureDialog(self)
        dialog.setAttribute(Qt.WA_DeleteOnClose, True)
        dialog.setWindowModality(Qt.NonModal)
        self._window_capture_dialog = dialog
        dialog.accepted.connect(lambda d=dialog: self._start_selected_window_capture(d.selection()))
        dialog.destroyed.connect(lambda *_: self._clear_window_capture_dialog(dialog))
        dialog.show()

    def _clear_window_capture_dialog(self, dialog):
        if getattr(self, "_window_capture_dialog", None) is dialog:
            self._window_capture_dialog = None

    def _start_selected_window_capture(self, window_info):
        if window_info is None:
            return
        self.hide()
        QTimer.singleShot(180, lambda info=window_info: self._capture_selected_window(info))

    def _window_capture_error(self, message: str):
        log_error(f"selected window capture failed: {message}")
        # A capture failure must not leave the app hidden or block keyboard/mouse.
        self.showNormal()
        self._show_topmost_notice(str(message), timeout_ms=3500)

    def _capture_selected_window(self, window_info):
        """Capture the current bounds of the selected HWND, never stale bounds."""
        from ..modules.platform_windows.window_capture import prepare_window_for_capture

        try:
            hwnd = int(window_info.hwnd)
            if not prepare_window_for_capture(hwnd):
                self._window_capture_error("선택한 창을 사용할 수 없습니다. 목록을 새로고침해 다시 선택해 주세요.")
                return
            # Give Windows a short frame to promote the target before reading pixels.
            QTimer.singleShot(150, lambda info=window_info: self._grab_selected_window(info))
        except Exception as exc:
            log_error(f"selected window activation exception: {exc}")
            self._window_capture_error("선택한 창을 활성화하지 못했습니다. 다시 선택해 주세요.")

    def _grab_selected_window(self, window_info):
        from ..modules.platform_windows.window_capture import get_window_rect, is_window_in_foreground

        try:
            hwnd = int(window_info.hwnd)
            rect_tuple = get_window_rect(hwnd)
            if not rect_tuple or not is_window_in_foreground(hwnd):
                self._window_capture_error("선택한 창이 닫혔거나 전면으로 표시되지 않았습니다. 다시 시도해 주세요.")
                return
            left, top, right, bottom = (int(value) for value in rect_tuple)
            rect = QRect(left, top, right - left, bottom - top)
            img, monitor = grab_virtual_screen()
            cropped = crop_global_rect(img, monitor, rect)
            if cropped.width < 2 or cropped.height < 2:
                self._window_capture_error("선택한 창의 캡처 영역이 화면 밖에 있습니다.")
                return
            self.process_capture(cropped, rect, f"Selected Window: {window_info.title}", pin_to_screen=False)
        except Exception as exc:
            log_error(f"selected window capture exception: {exc}")
            self._window_capture_error("선택한 창을 캡처하지 못했습니다. 로그 기록을 확인해 주세요.")

    def capture_active_window(self):
        self.hide()
        QTimer.singleShot(250, self._capture_active_after_hide)

    def _capture_active_after_hide(self):
        rect_tuple = active_window_rect()
        if not rect_tuple:
            self._window_capture_error("활성 창을 찾지 못했습니다.")
            return
        img, monitor = grab_virtual_screen()
        left, top, right, bottom = rect_tuple
        rect = QRect(left, top, right - left, bottom - top)
        cropped = crop_global_rect(img, monitor, rect)
        self.process_capture(cropped, rect, "Active Window", pin_to_screen=False)


__all__ = ["ScreenCaptureMixin"]
