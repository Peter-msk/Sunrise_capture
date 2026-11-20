from __future__ import annotations

import traceback
from pathlib import Path

from PySide6.QtCore import QRect, QTimer, Qt
from PySide6.QtGui import QCursor, QGuiApplication
from PySide6.QtWidgets import QDialog, QMessageBox, QSystemTrayIcon

from .._shared import APP_DISPLAY_NAME
from ..core import app_icon, log_error, save_settings
from ..modules.capture.session_state import CaptureSessionState


class RecordingMixin:
    def start_recording_from_selector(self, global_rect: QRect):
        from ..recording import (
            RecordingQualityDialog,
            ScreenRecorder,
        )

        # Check the real recorder before creating/replacing registry state.  A
        # second click while recording must not overwrite RUNNING with PREPARING.
        if self.screen_recorder and self.screen_recorder.is_recording():
            QMessageBox.information(self, APP_DISPLAY_NAME, "이미 녹화 중입니다.")
            return

        sessions = getattr(self, "capture_sessions", None)
        if sessions is not None:
            sessions.begin("recording", "area_recording", CaptureSessionState.PREPARING, replace=True)

        selector = getattr(self, "fixed_selector", None)

        # choose from a detailed quality list before the selector is hidden.
        quality_dialog = RecordingQualityDialog(self.settings, selector or self)
        if quality_dialog.exec() != QDialog.Accepted:
            if sessions is not None:
                sessions.finish("recording", CaptureSessionState.CANCELLED, "quality dialog cancelled")
            return
        preset_key = quality_dialog.selected_preset_key()
        try:
            self.settings.recording_quality_preset = preset_key
            self.settings.recording_show_clicks = quality_dialog.show_clicks_enabled()
            save_settings(self.settings)
        except Exception as exc:
            log_error(f"recording quality preference save failed: {exc}")

        self._recording_selector = selector
        self._fixed_selector_geometry = QRect(selector.geometry()) if selector else QRect(global_rect)
        self._temporarily_hidden_flows = []

        if selector:
            try:
                selector.releaseMouse()
                selector.releaseKeyboard()
            except Exception as exc:
                log_error(f"nonfatal main_window_capture.py:697: {exc}")
            selector.hide()

        for fw in list(self.floating_windows):
            try:
                if fw.isVisible():
                    fw.hide()
                    self._temporarily_hidden_flows.append(fw)
            except Exception as exc:
                log_error(f"nonfatal main_window_capture.py:706: {exc}")
        try:
            self.screen_recorder = ScreenRecorder(self.settings, self)
            self.screen_recorder.started.connect(
                lambda codec, r=QRect(global_rect), p=preset_key: self._recording_started(r, p, codec)
            )
            self.screen_recorder.finished.connect(self._recording_finished)
            self.screen_recorder.failed.connect(self._recording_failed)
            started = self.screen_recorder.start(global_rect, preset_key=preset_key)
        except Exception as exc:
            log_error(f"recording setup failed: {exc}\n{traceback.format_exc()}")
            if sessions is not None:
                sessions.finish("recording", CaptureSessionState.FAILED, "recorder setup failed")
            self.screen_recorder = None
            self._restore_after_recording()
            QMessageBox.warning(self, APP_DISPLAY_NAME, f"녹화를 시작하지 못했습니다.\n{exc}")
            return

        if not started:
            if sessions is not None:
                sessions.finish("recording", CaptureSessionState.FAILED, "recorder start failed")
            self._restore_after_recording()

    def _recording_started(self, global_rect: QRect, preset_key: str, codec_label: str = ""):
        # This callback runs after start_recording_from_selector() returns.
        # Keep the quality formatter in this callback scope instead of relying
        # on the selector method's local import (which is not visible here).
        from ..recording import recording_quality_summary

        recorder = self.screen_recorder
        if recorder is None or not recorder.is_recording():
            return
        sessions = getattr(self, "capture_sessions", None)
        if sessions is not None:
            try:
                sessions.transition("recording", CaptureSessionState.RUNNING)
            except Exception as exc:
                log_error(f"recording session RUNNING transition failed: {exc}")
        try:
            self._show_record_control(global_rect)
        except Exception as exc:
            # The recorder worker is already active when the started signal is
            # delivered.  A control-UI failure must never leave an uncontrolled
            # recording running in the background.  Abort the recording and let
            # the normal failed-signal path clean the partial file and restore UI.
            log_error(f"recording control setup failed: {exc}\n{traceback.format_exc()}")
            try:
                recorder.abort("녹화 제어창을 만들지 못해 녹화를 중단했습니다.")
            except Exception as abort_exc:
                log_error(f"recording emergency abort failed: {abort_exc}\n{traceback.format_exc()}")
                if sessions is not None:
                    try:
                        sessions.finish("recording", CaptureSessionState.FAILED, "record control setup failed")
                    except Exception as session_exc:
                        log_error(f"recording session failure finalization failed: {session_exc}")
                self._restore_after_recording()
            return
        if hasattr(self, "tray_stop_record_action"):
            self.tray_stop_record_action.setEnabled(True)
        codec_text = f" · {codec_label}" if codec_label else ""
        self.notify(f"녹화 시작: {recording_quality_summary(preset_key)}{codec_text}")

    @staticmethod
    def _rect_overlap_area(first: QRect, second: QRect) -> int:
        overlap = first.intersected(second)
        return max(0, overlap.width()) * max(0, overlap.height())

    def _record_control_geometry(self, global_rect: QRect, width: int, height: int) -> QRect:
        """Find a click-safe control position outside the recording area when possible."""
        target = QRect(global_rect).normalized()
        screens = list(QGuiApplication.screens())
        preferred = QGuiApplication.screenAt(target.center()) or QGuiApplication.primaryScreen()
        if preferred in screens:
            screens.remove(preferred)
            screens.insert(0, preferred)

        candidates = []
        fallback = []
        for screen_index, screen in enumerate(screens):
            available = screen.availableGeometry()
            local_w = min(max(150, int(width)), max(150, available.width() - 8))
            local_h = min(max(44, int(height)), max(44, available.height() - 8))
            left = available.left() + 4
            right = available.right() - local_w + 1 - 4
            top = available.top() + 4
            bottom = available.bottom() - local_h + 1 - 4
            near_x = max(left, min(target.left(), right))
            near_y = max(top, min(target.top(), bottom))
            points = [
                (near_x, target.top() - local_h - 8),
                (near_x, target.bottom() + 8),
                (target.left() - local_w - 8, near_y),
                (target.right() + 8, near_y),
                (left, top),
                (right, top),
                (left, bottom),
                (right, bottom),
            ]
            for x, y in points:
                rect = QRect(int(x), int(y), local_w, local_h)
                if not available.contains(rect):
                    continue
                overlap = self._rect_overlap_area(rect, target)
                distance = abs(rect.center().x() - target.center().x()) + abs(rect.center().y() - target.center().y())
                score = screen_index * 1_000_000 + distance
                if overlap == 0:
                    candidates.append((score, rect))
                fallback.append((overlap, score, rect))

        if candidates:
            return min(candidates, key=lambda item: item[0])[1]
        if fallback:
            return min(fallback, key=lambda item: (item[0], item[1]))[2]
        return QRect(target.left(), target.top(), max(150, int(width)), max(44, int(height)))

    def _show_record_control(self, global_rect: QRect):
        from ..recording import RecordingControlWidget

        if self.record_control:
            self.record_control.close()
        ctl = RecordingControlWidget()
        ctl.stop_requested.connect(self.stop_recording)
        ctl.pause_requested.connect(self._toggle_recording_pause)
        ctl.adjustSize()

        chosen = self._record_control_geometry(global_rect, ctl.width(), ctl.height())
        ctl.setGeometry(chosen)
        ctl.show()
        ctl.raise_()
        QTimer.singleShot(0, ctl.raise_)
        QTimer.singleShot(120, ctl.raise_)
        self.record_control = ctl

    def _toggle_recording_pause(self, paused: bool):
        recorder = self.screen_recorder
        if recorder is None or not recorder.is_recording():
            return
        changed = recorder.pause() if paused else recorder.resume()
        if not changed and self.record_control is not None:
            self.record_control.set_paused(recorder.is_paused())
        elif changed:
            self.notify("녹화 일시정지" if paused else "녹화 계속")

    def stop_recording(self):
        if self.screen_recorder and self.screen_recorder.is_recording():
            self.screen_recorder.stop()

    def _recording_finished(self, path: Path):
        sessions = getattr(self, "capture_sessions", None)
        if sessions is not None:
            sessions.finish("recording", CaptureSessionState.COMPLETED, str(path))
        self.add_recent_path(path)
        self._queue_recording_result_message(
            QMessageBox.Information,
            f"녹화를 저장했습니다.\n\n{path}",
        )

    def _recording_failed(self, message: str):
        sessions = getattr(self, "capture_sessions", None)
        if sessions is not None:
            sessions.finish("recording", CaptureSessionState.FAILED, str(message))
        self._queue_recording_result_message(
            QMessageBox.Warning,
            f"녹화 중 오류가 발생했습니다.\n{message}",
        )

    def _queue_recording_result_message(self, icon, text: str):
        """Defer the result alert until the stop-button signal stack has returned."""
        if getattr(self, "_recording_result_popup_pending", False):
            return
        self._recording_result_popup_pending = True
        self._suspend_recording_overlays_for_popup()
        QTimer.singleShot(80, lambda i=icon, t=str(text): self._display_recording_result_message(i, t))

    def _display_recording_result_message(self, icon, text: str):
        try:
            self._show_recording_result_message(icon, text)
        except Exception as exc:
            log_error(f"recording result popup failed: {exc}\n{traceback.format_exc()}")
            try:
                self.tray.showMessage(APP_DISPLAY_NAME, str(text), QSystemTrayIcon.Information, 5000)
            except Exception as exc:
                log_error(f"nonfatal main_window_capture.py:784: {exc}")
        finally:
            self._recording_result_popup_pending = False
            self._restore_after_recording()

    def _suspend_recording_overlays_for_popup(self):
        """Release selector input ownership before showing a modal result alert."""
        if self.record_control:
            try:
                self.record_control.close()
                self.record_control.deleteLater()
            except Exception as exc:
                log_error(f"nonfatal main_window_capture.py:797: {exc}")
            self.record_control = None

        if hasattr(self, "tray_stop_record_action"):
            self.tray_stop_record_action.setEnabled(False)

        selector = getattr(self, "_recording_selector", None) or getattr(self, "fixed_selector", None)
        if selector:
            try:
                selector.releaseMouse()
                selector.releaseKeyboard()
            except Exception as exc:
                log_error(f"nonfatal main_window_capture.py:809: {exc}")
            try:
                selector.setAttribute(Qt.WA_TransparentForMouseEvents, True)
                selector.hide()
            except Exception as exc:
                log_error(f"suspend selector before recording popup failed: {exc}")

    def _show_recording_result_message(self, icon, text: str):
        """Show a guaranteed click-safe result alert after recording stops."""
        box = QMessageBox(None)
        box.setWindowTitle(APP_DISPLAY_NAME)
        box.setWindowIcon(app_icon())
        box.setIcon(icon)
        box.setText(str(text))
        box.setStandardButtons(QMessageBox.Ok)
        box.setDefaultButton(QMessageBox.Ok)
        box.setWindowFlags(Qt.Dialog | Qt.WindowTitleHint | Qt.WindowCloseButtonHint | Qt.WindowStaysOnTopHint)
        box.setWindowModality(Qt.ApplicationModal)
        box.adjustSize()

        try:
            target_rect = getattr(self, "_fixed_selector_geometry", QRect())
            target_point = target_rect.center() if target_rect.isValid() else QCursor.pos()
            screen = QGuiApplication.screenAt(target_point) or QGuiApplication.primaryScreen()
            available = screen.availableGeometry()
            box.move(
                available.center().x() - box.width() // 2,
                available.center().y() - box.height() // 2,
            )
        except Exception as exc:
            log_error(f"nonfatal main_window_capture.py:839: {exc}")
        def bring_to_front():
            try:
                if box.isVisible():
                    box.raise_()
                    box.activateWindow()
                    ok_button = box.button(QMessageBox.Ok)
                    if ok_button is not None:
                        ok_button.setFocus(Qt.OtherFocusReason)
            except RuntimeError:
                pass
            except Exception as exc:
                log_error(f"recording popup activation failed: {exc}")

        # Do not call show() before exec().  On Windows that can race with the
        # global topmost filter and recreate/hide the native message window.
        for delay_ms in (0, 100, 260, 700):
            QTimer.singleShot(delay_ms, bring_to_front)
        return box.exec()

    def _restore_after_recording(self):
        if self.record_control:
            try:
                self.record_control.close()
            except Exception as exc:
                log_error(f"nonfatal main_window_capture.py:866: {exc}")
            self.record_control = None

        if hasattr(self, "tray_stop_record_action"):
            self.tray_stop_record_action.setEnabled(False)

        for fw in getattr(self, "_temporarily_hidden_flows", []):
            try:
                fw.show()
                fw.raise_()
            except Exception as exc:
                log_error(f"nonfatal main_window_capture.py:877: {exc}")
        self._temporarily_hidden_flows = []

        selector = getattr(self, "_recording_selector", None) or getattr(self, "fixed_selector", None)
        if selector:
            try:
                selector.releaseMouse()
                selector.releaseKeyboard()
            except Exception as exc:
                log_error(f"nonfatal main_window_capture.py:886: {exc}")
            try:
                selector.setAttribute(Qt.WA_TransparentForMouseEvents, False)
                selector.setGeometry(getattr(self, "_fixed_selector_geometry", selector.geometry()))
                selector.show()
                selector.raise_()
                selector.activateWindow()
            except Exception as exc:
                log_error(f"restore selector after recording failed: {exc}")
        self._recording_selector = None
        self.screen_recorder = None


__all__ = ["RecordingMixin"]
