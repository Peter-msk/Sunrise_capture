from __future__ import annotations

from PySide6.QtCore import QRect, QTimer
from PySide6.QtGui import QCursor, QGuiApplication

from ..capture_workflows import normalize_area_workflow_key
from ..core import crop_global_rect, grab_virtual_screen, log_error, save_pil_image_jpg_direct
from ..modules.capture.session_state import CaptureSessionState
from ..selector_widgets import FixedAreaLiveSelector


class FixedAreaWorkflowMixin:
    def open_record_area_selector(self):
        self.capture_fixed_area(mode="record")

    def open_jpg_area_selector(self):
        self.capture_fixed_area(mode="jpg")

    def open_multi_area_selector(self):
        self.capture_fixed_area(mode="multi")

    def capture_fixed_area(self, mode: str = "capture"):
        """Open one independent area workflow.

        Repeated capture, direct JPG saving, recording and multi-area capture are
        separate workflows. Each launcher opens only its relevant action, and
        the action toolbar is detached from the selection rectangle so narrow
        regions never hide the button.
        """
        normalized_mode = normalize_area_workflow_key(mode)

        # Close the previous selector *before* registering the new session.
        # FixedAreaLiveSelector.closeEvent emits ``cancelled`` synchronously;
        # registering first would let the old selector cancel the new session.
        old_selector = getattr(self, "fixed_selector", None)
        if old_selector is not None:
            try:
                old_selector.close()
            except Exception as exc:
                log_error(f"fixed selector replacement close failed: {exc}")
            if getattr(self, "fixed_selector", None) is old_selector:
                self.fixed_selector = None

        sessions = getattr(self, "capture_sessions", None)
        if sessions is not None:
            sessions.begin("area", normalized_mode, CaptureSessionState.SELECTING, replace=True)

        self._fixed_selector_initial_mode = normalized_mode
        self._fixed_selector_launch_token = int(getattr(self, "_fixed_selector_launch_token", 0)) + 1
        launch_token = self._fixed_selector_launch_token
        self.hide()
        QTimer.singleShot(120, lambda token=launch_token: self._show_fixed_area_selector(token))

    def _show_fixed_area_selector(self, launch_token: int | None = None):
        if launch_token is not None and launch_token != getattr(self, "_fixed_selector_launch_token", None):
            return
        mode = normalize_area_workflow_key(getattr(self, "_fixed_selector_initial_mode", "capture"))
        screen = QGuiApplication.screenAt(QCursor.pos()) or QGuiApplication.primaryScreen()
        geo = screen.availableGeometry()

        old_selector = getattr(self, 'fixed_selector', None)
        if old_selector:
            try:
                old_selector.close()
            except Exception as exc:
                log_error(f"nonfatal main_window_capture.py:541: {exc}")
            # Closing a stale selector emits cancelled; restore the new launch
            # registry after that cleanup before presenting the replacement.
            sessions = getattr(self, "capture_sessions", None)
            if sessions is not None:
                sessions.begin("area", mode, CaptureSessionState.SELECTING, replace=True)
        self._fixed_multi_clear_requested()

        selector = FixedAreaLiveSelector(purpose=mode)
        selector.request_capture.connect(self._fixed_live_capture_requested)
        selector.request_record.connect(self.start_recording_from_selector)
        selector.request_multi_prepare.connect(self._fixed_multi_prepare_requested)
        selector.request_multi_capture.connect(self._fixed_multi_capture_requested)
        selector.request_multi_toggle.connect(self._fixed_multi_toggle_requested)
        selector.request_multi_resize.connect(self._fixed_multi_resize_requested)
        selector.request_multi_clear.connect(self._fixed_multi_clear_requested)
        selector.request_multi_template_save.connect(self._fixed_multi_template_save_requested)
        selector.request_multi_template_load.connect(self._fixed_multi_template_load_requested)
        selector.cancelled.connect(lambda current=selector: self._fixed_selector_cancelled_cleanup(current))

        if mode == "multi":
            self.fixed_selector = selector
            selector.enter_multi_mode()
            selector.show()
            selector.raise_()
            selector.activateWindow()
            self.notify("[영역 생성]을 눌러 다중 캡처 영역을 만드세요.")
            return

        w = min(900, max(420, geo.width() - 120))
        h = min(460, max(240, geo.height() - 180))
        x = geo.x() + max(20, (geo.width() - w) // 2)
        y = geo.y() + max(64, (geo.height() - h) // 2)
        selector.setGeometry(x, y, w, h)
        self.fixed_selector = selector
        selector.show()
        selector.raise_()
        selector.activateWindow()

        messages = {
            "capture": "영역을 조정한 뒤 분리된 [캡처] 버튼을 누르세요.",
            "jpg": "영역을 조정한 뒤 분리된 [JPG 저장] 버튼을 누르세요.",
            "record": "영역을 조정한 뒤 분리된 [녹화 시작] 버튼을 누르세요.",
        }
        self.notify(messages.get(mode, messages["capture"]))

    def _fixed_live_capture_requested(self, global_rect: QRect, save_jpg_only: bool):
        """
        영역 지정 후 캡처는 반복 작업용 기능입니다.

        캡처 시에는 선택 플로우 창과 Sunrise Capture가 만든 기존 플로우 이미지를
        잠깐 숨겨서 자기 자신이 캡처되지 않게 하고, 캡처 후에는 선택 플로우 창을
        같은 위치와 같은 크기로 다시 띄웁니다.
        """
        selector = getattr(self, "fixed_selector", None)
        self._fixed_selector_geometry = QRect(selector.geometry()) if selector else QRect(global_rect)
        self._temporarily_hidden_flows = []

        if selector:
            selector.hide()

        # 기존 플로우 캡처 이미지가 같은 영역을 가리고 있으면 다음 캡처에 찍히므로 잠깐 숨깁니다.
        for fw in list(self.floating_windows):
            try:
                if fw.isVisible():
                    fw.hide()
                    self._temporarily_hidden_flows.append(fw)
            except Exception as exc:
                log_error(f"nonfatal main_window_capture.py:604: {exc}")
        QTimer.singleShot(160, lambda: self._fixed_live_capture_after_hide(global_rect, save_jpg_only))

    def _fixed_live_capture_after_hide(self, global_rect: QRect, save_jpg_only: bool):
        img, monitor = grab_virtual_screen()
        cropped = crop_global_rect(img, monitor, global_rect)

        # 숨겼던 기존 플로우 이미지를 복구합니다.
        for fw in getattr(self, "_temporarily_hidden_flows", []):
            try:
                fw.show()
                fw.raise_()
            except Exception as exc:
                log_error(f"nonfatal main_window_capture.py:619: {exc}")
        self._temporarily_hidden_flows = []

        if save_jpg_only:
            self.remember_capture(cropped)
            path = save_pil_image_jpg_direct(cropped, self.settings)
            self.add_recent_path(path)
            self.notify(f"JPG 저장 완료: {path.name}")
        else:
            # 캡처 이미지는 지정 영역과 같은 위치에 플로우 창으로 표시합니다.
            self.process_capture(cropped, global_rect, "Fixed Area Capture", pin_to_screen=True)

        # 핵심: 선택 플로우 창은 닫지 않고 같은 위치/크기로 다시 표시하여
        # 같은 사이즈의 반복 캡처가 가능하도록 유지합니다.
        selector = getattr(self, "fixed_selector", None)
        if selector:
            try:
                selector.setGeometry(getattr(self, "_fixed_selector_geometry", selector.geometry()))
                selector.show()
                # 캡처 결과 플로우가 선택 영역창보다 위에 있어야 삭제/저장이 바로 가능하므로
                # 선택창을 다시 위로 올리는 동작은 호출하지 않습니다.
            except Exception as e:
                log_error(f"restore fixed selector failed: {e}")

        # 새로 생성된 캡처 이미지 플로우를 최상단으로 다시 올립니다.
        if not save_jpg_only and self.floating_windows:
            try:
                fw = self.floating_windows[-1]
                fw.show()
                fw.raise_()
                fw.activateWindow()
            except Exception as e:
                log_error(f"raise fixed capture flow failed: {e}")

    def _fixed_selector_cancelled_cleanup(self, selector=None):
        current = getattr(self, "fixed_selector", None)
        # Ignore a delayed cancellation from a selector that has already been
        # replaced by a newer workflow instance.
        if selector is not None and current is not None and current is not selector:
            return
        sessions = getattr(self, "capture_sessions", None)
        if sessions is not None:
            sessions.finish("area", CaptureSessionState.CANCELLED, "selector cancelled")
        self._fixed_multi_clear_requested()
        if selector is None or current is selector:
            self.fixed_selector = None
        try:
            if not (self.screen_recorder and self.screen_recorder.is_recording()):
                self.showNormal()
        except Exception:
            self.showNormal()


__all__ = ["FixedAreaWorkflowMixin"]
