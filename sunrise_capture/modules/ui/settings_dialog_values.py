from __future__ import annotations

import json
import os
from dataclasses import asdict
from datetime import datetime
from pathlib import Path

from PySide6.QtGui import QKeySequence
from PySide6.QtWidgets import QFileDialog, QMessageBox

from ..._shared import APP_DISPLAY_NAME, NOTICE_INFO_URL_DEFAULT, UPDATE_INFO_URL_DEFAULT
from ...core import Settings, log_error, sanitize_settings_payload, settings_file
from ..core.atomic_io import atomic_write_text
from ..core.capture_profiles import get_capture_profile
from .settings_patterns import FILENAME_PATTERN_CUSTOM_VALUE


class SettingsDialogValuesMixin:
    def _set_filename_pattern_fields(self, pattern: str):
        pattern = str(pattern or "").strip()
        matched_index = -1
        for i in range(self.filename_pattern_combo.count()):
            if self.filename_pattern_combo.itemData(i) == pattern:
                matched_index = i
                break
        if matched_index >= 0:
            self.filename_pattern_combo.blockSignals(True)
            self.filename_pattern_combo.setCurrentIndex(matched_index)
            self.filename_pattern_combo.blockSignals(False)
            self.filename_pattern_custom.setText("")
            self.filename_pattern_custom.setEnabled(False)
        else:
            custom_index = self.filename_pattern_combo.findData(FILENAME_PATTERN_CUSTOM_VALUE)
            self.filename_pattern_combo.blockSignals(True)
            self.filename_pattern_combo.setCurrentIndex(custom_index if custom_index >= 0 else 0)
            self.filename_pattern_combo.blockSignals(False)
            self.filename_pattern_custom.setText(pattern)
            self.filename_pattern_custom.setEnabled(True)

    def _on_filename_pattern_preset_changed(self, *_):
        value = self.filename_pattern_combo.currentData()
        is_custom = value == FILENAME_PATTERN_CUSTOM_VALUE
        self.filename_pattern_custom.setEnabled(is_custom)
        if not is_custom:
            self.filename_pattern_custom.setText("")

    def _current_filename_pattern(self) -> str:
        value = self.filename_pattern_combo.currentData()
        if value == FILENAME_PATTERN_CUSTOM_VALUE:
            return self.filename_pattern_custom.text().strip()
        return str(value or "").strip()

    def _load_settings_into_fields(self, loaded: Settings):
        self.save_dir.setText(loaded.save_dir)
        self.format_combo.setCurrentText(loaded.image_format)
        self.quality.setValue(loaded.jpeg_quality)
        self.prefix.setText(loaded.file_prefix)
        self._set_filename_pattern_fields(getattr(loaded, "filename_pattern", "") or "")
        self.auto_copy.setChecked(loaded.auto_copy)
        self.auto_save.setChecked(loaded.auto_save)
        self.auto_float.setChecked(loaded.auto_float)
        self.startup.setChecked(bool(getattr(loaded, "start_with_windows", False)))
        self.show_notifications.setChecked(loaded.show_notifications)
        self.quick_actions_enabled.setChecked(getattr(loaded, "quick_actions_enabled", True))
        self.hotkeys.setChecked(loaded.hotkeys_enabled)
        self.area_hotkey.setKeySequence(QKeySequence(loaded.area_hotkey))
        self.pin_hotkey.setKeySequence(QKeySequence(loaded.pin_hotkey))
        self.full_hotkey.setKeySequence(QKeySequence(loaded.full_hotkey))
        self.active_hotkey.setKeySequence(QKeySequence(loaded.active_hotkey))
        self.float_recent_hotkey.setKeySequence(QKeySequence(loaded.float_recent_hotkey))
        self.notice_check_interval.setValue(int(loaded.notice_check_interval_minutes))
        self.check_updates_on_startup.setChecked(loaded.check_updates_on_startup)
        self.add_border.setChecked(loaded.add_border)
        self.border_width.setValue(loaded.border_width)
        self.multi_capture_resolution.setValue(int(getattr(loaded, "multi_capture_resolution_percent", 100) or 100))
        self.scroll_capture_resolution.setValue(int(getattr(loaded, "scroll_capture_resolution_percent", 100) or 100))
        self._update_info_url_value = loaded.update_info_url
        self._notice_info_url_value = loaded.notice_info_url
        self._auto_update_enabled_value = bool(loaded.auto_update_enabled)

    def export_settings_file(self):
        suggested = str(Path.home() / f"SunriseCapture_settings_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json")
        path, _ = QFileDialog.getSaveFileName(self, "설정 내보내기", suggested, "JSON Settings (*.json)")
        if not path:
            return
        try:
            current = self.result_settings()
            atomic_write_text(path, json.dumps(asdict(current), ensure_ascii=False, indent=2))
            QMessageBox.information(self, APP_DISPLAY_NAME, f"설정을 내보냈습니다.\n\n{path}")
        except Exception as e:
            log_error(f"export settings failed: {e}")
            QMessageBox.warning(self, APP_DISPLAY_NAME, f"설정 내보내기에 실패했습니다.\n{e}")

    def import_settings_file(self):
        path, _ = QFileDialog.getOpenFileName(self, "설정 가져오기", str(Path.home()), "JSON Settings (*.json)")
        if not path:
            return
        try:
            payload = json.loads(Path(path).read_text(encoding="utf-8"))
            loaded, _changed, notes = sanitize_settings_payload(payload)
            self._load_settings_into_fields(loaded)
            msg = "설정을 불러왔습니다. 저장 버튼을 누르면 현재 설정으로 적용됩니다."
            if notes:
                msg += "\n\n정규화 내용:\n- " + "\n- ".join(notes[:8])
            QMessageBox.information(self, APP_DISPLAY_NAME, msg)
        except Exception as e:
            log_error(f"import settings failed: {e}")
            QMessageBox.warning(self, APP_DISPLAY_NAME, f"설정 가져오기에 실패했습니다.\n{e}")

    def open_settings_file_location(self):
        try:
            path = settings_file()
            path.parent.mkdir(parents=True, exist_ok=True)
            os.startfile(str(path.parent))
        except Exception as e:
            log_error(f"open settings file location failed: {e}")
            QMessageBox.warning(self, APP_DISPLAY_NAME, f"설정 파일 위치를 열지 못했습니다.\n{e}")

    def reset_hotkeys(self):
        self.area_hotkey.setKeySequence(QKeySequence("Ctrl+Shift+F6"))
        self.pin_hotkey.setKeySequence(QKeySequence("Ctrl+Shift+F5"))
        self.full_hotkey.setKeySequence(QKeySequence("Ctrl+Shift+F7"))
        self.active_hotkey.setKeySequence(QKeySequence("Ctrl+Shift+F8"))
        self.float_recent_hotkey.setKeySequence(QKeySequence("Ctrl+Shift+F9"))

    def reset_all_fields(self):
        reply = QMessageBox.question(
            self,
            APP_DISPLAY_NAME,
            "모든 설정을 기본값으로 초기화하시겠습니까?",
            QMessageBox.Yes | QMessageBox.No,
            QMessageBox.No
        )
        if reply != QMessageBox.Yes:
            return

        d = Settings()
        self.save_dir.setText(d.save_dir)
        self.format_combo.setCurrentText(d.image_format)
        self.quality.setValue(d.jpeg_quality)
        self.prefix.setText(d.file_prefix)
        self._set_filename_pattern_fields(getattr(d, "filename_pattern", "") or "")
        self.auto_copy.setChecked(d.auto_copy)
        self.auto_save.setChecked(d.auto_save)
        self.auto_float.setChecked(d.auto_float)
        self.startup.setChecked(bool(getattr(d, "start_with_windows", False)))
        self.show_notifications.setChecked(d.show_notifications)
        self.quick_actions_enabled.setChecked(getattr(d, "quick_actions_enabled", True))
        self.hotkeys.setChecked(d.hotkeys_enabled)
        self.area_hotkey.setKeySequence(QKeySequence(d.area_hotkey))
        self.pin_hotkey.setKeySequence(QKeySequence(d.pin_hotkey))
        self.full_hotkey.setKeySequence(QKeySequence(d.full_hotkey))
        self.active_hotkey.setKeySequence(QKeySequence(d.active_hotkey))
        self.float_recent_hotkey.setKeySequence(QKeySequence(d.float_recent_hotkey))
        self.notice_check_interval.setValue(d.notice_check_interval_minutes)
        self.check_updates_on_startup.setChecked(d.check_updates_on_startup)
        self._update_info_url_value = d.update_info_url
        self._notice_info_url_value = d.notice_info_url
        self._auto_update_enabled_value = d.auto_update_enabled
        self.add_border.setChecked(d.add_border)
        self.border_width.setValue(d.border_width)
        self.multi_capture_resolution.setValue(d.multi_capture_resolution_percent)
        self.scroll_capture_resolution.setValue(d.scroll_capture_resolution_percent)

    def _apply_selected_capture_profile(self):
        profile = get_capture_profile(self.capture_profile_combo.currentText())
        values = profile.values
        self.format_combo.setCurrentText(str(values.get("image_format", self.format_combo.currentText())))
        self.quality.setValue(int(values.get("jpeg_quality", self.quality.value())))
        self.auto_copy.setChecked(bool(values.get("auto_copy", self.auto_copy.isChecked())))
        self.auto_save.setChecked(bool(values.get("auto_save", self.auto_save.isChecked())))
        self.auto_float.setChecked(bool(values.get("auto_float", self.auto_float.isChecked())))
        self.quick_actions_enabled.setChecked(bool(values.get("quick_actions_enabled", self.quick_actions_enabled.isChecked())))
        self.add_border.setChecked(bool(values.get("add_border", self.add_border.isChecked())))
        self.multi_capture_resolution.setValue(int(values.get("multi_capture_resolution_percent", self.multi_capture_resolution.value())))
        self.scroll_capture_resolution.setValue(int(values.get("scroll_capture_resolution_percent", self.scroll_capture_resolution.value())))
        self.capture_profile_hint.setText(profile.description + "  저장 버튼을 눌러 확정합니다.")

    def browse_dir(self):
        d = QFileDialog.getExistingDirectory(self, "저장 폴더 선택", self.save_dir.text())
        if d:
            self.save_dir.setText(d)

    def result_settings(self) -> Settings:
        s = self.settings
        s.save_dir = self.save_dir.text()
        s.image_format = self.format_combo.currentText()
        s.jpeg_quality = self.quality.value()
        s.file_prefix = self.prefix.text().strip() or "Sunrise"
        s.filename_pattern = self._current_filename_pattern()
        s.auto_copy = self.auto_copy.isChecked()
        s.auto_save = self.auto_save.isChecked()
        s.auto_float = self.auto_float.isChecked()
        s.start_with_windows = self.startup.isChecked()
        s.show_notifications = self.show_notifications.isChecked()
        s.quick_actions_enabled = self.quick_actions_enabled.isChecked()
        s.hotkeys_enabled = self.hotkeys.isChecked()
        s.area_hotkey = self.area_hotkey.value() or "Ctrl+Shift+F6"
        s.pin_hotkey = self.pin_hotkey.value() or "Ctrl+Shift+F5"
        s.full_hotkey = self.full_hotkey.value() or "Ctrl+Shift+F7"
        s.active_hotkey = self.active_hotkey.value() or "Ctrl+Shift+F8"
        s.float_recent_hotkey = self.float_recent_hotkey.value() or "Ctrl+Shift+F9"
        # Preserve internal URLs without exposing them in the settings dialog.
        s.update_info_url = self._update_info_url_value or UPDATE_INFO_URL_DEFAULT
        s.notice_info_url = self._notice_info_url_value or NOTICE_INFO_URL_DEFAULT
        s.notice_check_interval_minutes = int(self.notice_check_interval.value())
        s.check_updates_on_startup = self.check_updates_on_startup.isChecked()
        s.auto_update_enabled = bool(self._auto_update_enabled_value)
        s.add_border = self.add_border.isChecked()
        s.border_width = self.border_width.value()
        s.multi_capture_resolution_percent = int(self.multi_capture_resolution.value())
        s.scroll_capture_resolution_percent = int(self.scroll_capture_resolution.value())
        s.active_capture_profile = self.capture_profile_combo.currentText() or "기본"
        return s

__all__ = ["SettingsDialogValuesMixin"]
