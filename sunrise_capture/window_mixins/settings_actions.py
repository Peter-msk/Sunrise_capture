from __future__ import annotations

import os

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QMessageBox

from .._shared import APP_DISPLAY_NAME
from ..core import (
    app_icon, create_startup_shortcut, ensure_valid_save_dir, log_error, log_info, remove_startup_shortcuts, save_settings,
)
from ..modules.ui.settings_dialog import SettingsDialog


class SettingsActionsMixin:
    def open_settings(self):
        """
        설정 창을 비모달 창으로 표시합니다.
        기존 exec() 방식은 설정 창이 떠 있는 동안 캡처/녹화/트레이 기능을 막을 수 있고,
        저장 완료 메시지 박스가 뒤로 밀리는 문제가 있어 show() 기반으로 변경했습니다.
        """
        existing = getattr(self, "_settings_dialog", None)
        if existing is not None and existing.isVisible():
            existing.raise_()
            existing.activateWindow()
            return

        dlg = SettingsDialog(self.settings, None)
        dlg.setWindowIcon(app_icon())
        dlg.setWindowModality(Qt.NonModal)
        dlg.setAttribute(Qt.WA_DeleteOnClose, True)
        dlg.accepted.connect(lambda d=dlg: self._apply_settings_dialog(d))
        dlg.destroyed.connect(lambda *_: setattr(self, "_settings_dialog", None))
        self._settings_dialog = dlg
        dlg.show()
        dlg.raise_()
        dlg.activateWindow()

    def _apply_settings_dialog(self, dlg: SettingsDialog):
        self.settings = dlg.result_settings()
        save_settings(self.settings)
        self.apply_startup_setting()
        try:
            self._refresh_storage_status()
        except Exception:
            pass
        failed = self.register_hotkeys()
        if failed:
            box = QMessageBox(QMessageBox.Warning, APP_DISPLAY_NAME, "설정은 저장했지만 일부 단축키를 등록하지 못했습니다.\n"
                              "이미 다른 프로그램이 사용 중이거나 지원되지 않는 조합일 수 있습니다.\n\n"
                              + "\n".join(failed), QMessageBox.Ok, None)
            box.setWindowIcon(app_icon())
            box.setWindowModality(Qt.NonModal)
            box.setWindowFlag(Qt.WindowStaysOnTopHint, True)
            box.show()
        else:
            try:
                self.statusBar().showMessage("설정을 저장했습니다.", 2500)
            except Exception:
                pass
            try:
                self.notify("설정을 저장했습니다.")
            except Exception:
                pass

    def open_save_folder(self):
        path = ensure_valid_save_dir(self.settings)
        os.startfile(str(path))

    def apply_startup_setting(self):
        """Apply user-selected Startup preference without Registry or PowerShell.

        Start-with-Windows is a user-controlled option implemented by
        creating/removing a current-user Startup folder shortcut.  The shortcut
        uses the official SC icon.  No HKCU Run registry value is read/written
        and no PowerShell command is invoked.
        """
        try:
            if getattr(self.settings, "start_with_windows", False):
                try:
                    shortcut = create_startup_shortcut()
                    if shortcut:
                        log_info(f"startup shortcut ensured: {shortcut}")
                except Exception as create_error:
                    log_error(f"startup shortcut creation failed: {create_error}")
                    try:
                        self.settings.start_with_windows = False
                        save_settings(self.settings)
                    except Exception as save_error:
                        log_error(f"startup setting rollback save failed: {save_error}")
                    try:
                        self.notify("Windows 시작 시 자동 실행 등록에 실패했습니다. 설정에서 다시 시도해 주세요.")
                    except Exception:
                        pass
            else:
                remove_startup_shortcuts()
        except Exception as e:
            log_error(f"startup setting policy check failed: {e}")

__all__ = ["SettingsActionsMixin"]
