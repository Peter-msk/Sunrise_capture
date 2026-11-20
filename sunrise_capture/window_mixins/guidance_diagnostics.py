from __future__ import annotations

import os
import traceback

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QMessageBox

from .._shared import APP_DISPLAY_NAME
from ..core import (
    log_error, logs_dir, redact_existing_user_visible_records, save_diagnostics_file, save_settings, show_user_manual_dialog,
)
from ..modules.ui.first_run_dialog import FirstRunGuideDialog


class GuidanceDiagnosticsMixin:
    def show_first_run_guide_if_needed(self):
        if getattr(self.settings, "first_run_help_shown", False):
            return
        try:
            dlg = FirstRunGuideDialog(None)
            dlg.setWindowFlag(Qt.WindowStaysOnTopHint, True)
            dlg.exec()
            self.settings.first_run_help_shown = True
            save_settings(self.settings)
            # 최초 안내 확인 후 메인 화면을 반드시 표시해 실행 여부를 명확하게 합니다.
            self.show()
            self.raise_()
            self.activateWindow()
        except Exception as e:
            log_error(f"first run guide failed: {e}")
            try:
                self.show()
                self.raise_()
                self.activateWindow()
            except Exception:
                pass

    def open_logs_folder(self):
        try:
            redact_existing_user_visible_records()
            path = logs_dir()
            os.startfile(str(path))
        except Exception as e:
            log_error(f"open logs folder failed: {e}")
            QMessageBox.warning(self, APP_DISPLAY_NAME, f"로그 폴더를 열지 못했습니다.\n{e}")

    def save_diagnostics(self):
        try:
            path = save_diagnostics_file(self.settings)
            redact_existing_user_visible_records()
            QMessageBox.information(self, APP_DISPLAY_NAME, f"진단 정보를 저장했습니다.\n\n{path}")
            try:
                os.startfile(str(path.parent))
            except Exception:
                pass
        except Exception as e:
            log_error(f"save diagnostics failed: {e}\n{traceback.format_exc()}")
            QMessageBox.warning(self, APP_DISPLAY_NAME, f"진단 정보 저장 중 오류가 발생했습니다.\n{e}")

    def reset_runtime_state(self):
        try:
            if self.screen_recorder and self.screen_recorder.is_recording():
                self.stop_recording()

            for attr in ("overlay", "_multi_template_overlay"):
                obj = getattr(self, attr, None)
                if obj:
                    try:
                        obj.close()
                    except Exception:
                        pass
                    setattr(self, attr, None)

            for box in list(getattr(self, "multi_selectors", [])):
                try:
                    box.close()
                except Exception:
                    pass
            self.multi_selectors = []

            for fw in list(getattr(self, "floating_windows", [])):
                try:
                    fw.close()
                except Exception:
                    pass
            self.floating_windows = []

            selector = getattr(self, "fixed_selector", None)
            if selector:
                try:
                    selector.close()
                except Exception:
                    pass
                self.fixed_selector = None

            if self.record_control:
                try:
                    self.record_control.close()
                except Exception:
                    pass
                self.record_control = None

            sessions = getattr(self, "capture_sessions", None)
            if sessions is not None:
                sessions.reset("manual runtime reset")
            self._temporarily_hidden_flows = []
            self._recording_selector = None
            self._clear_recent_memory(refresh=True)
            QMessageBox.information(self, APP_DISPLAY_NAME, "임시 캡처 상태를 초기화했습니다.")
        except Exception as e:
            log_error(f"reset runtime state failed: {e}\n{traceback.format_exc()}")
            QMessageBox.warning(self, APP_DISPLAY_NAME, f"상태 초기화 중 오류가 발생했습니다.\n{e}")

    def open_manual(self):
        """Show the user manual only through the internal Qt viewer."""
        try:
            show_user_manual_dialog(self)
            return
        except Exception as e:
            log_error(f"internal manual dialog failed: {e}")
            try:
                msg = QMessageBox(self)
                msg.setWindowTitle(APP_DISPLAY_NAME)
                msg.setIcon(QMessageBox.Warning)
                msg.setText(f"설명서 창을 열지 못했습니다.\n\n{e}")
                msg.setWindowFlag(Qt.WindowStaysOnTopHint, True)
                msg.exec()
            except Exception:
                pass

__all__ = ["GuidanceDiagnosticsMixin"]
