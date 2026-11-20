from __future__ import annotations

from PySide6.QtWidgets import QMenu, QSystemTrayIcon

from .._shared import APP_DISPLAY_NAME
from ..core import app_icon
from ..core import log_error


class TrayUiMixin:
    def setup_tray(self):
        self._tray_available = bool(QSystemTrayIcon.isSystemTrayAvailable())
        icon = app_icon()
        if icon.isNull():
            icon = self.style().standardIcon(self.style().StandardPixmap.SP_ComputerIcon)
        self.tray = QSystemTrayIcon(icon, self)
        self.tray.setToolTip(APP_DISPLAY_NAME)

        menu = QMenu()
        menu.addAction("영역 캡처", self.capture_area)
        menu.addAction("영역 지정 후 캡처", self.capture_fixed_area)
        menu.addAction("JPG 바로 저장", self.open_jpg_area_selector)
        menu.addAction("다중 영역 캡처", self.open_multi_area_selector)
        menu.addAction("영역 녹화", self.open_record_area_selector)
        menu.addAction("스크롤 캡처", self.open_scroll_capture)
        menu.addAction("전체 화면 캡처", self.capture_fullscreen)
        menu.addAction("활성 창 캡처", self.capture_active_window)
        menu.addAction("전후 화면 비교", self.open_before_after_capture)
        menu.addSeparator()
        self.tray_stop_record_action = menu.addAction("녹화 중지", self.stop_recording)
        self.tray_stop_record_action.setEnabled(False)
        menu.addAction("최근 캡처 플로팅", self.float_recent)
        menu.addAction("설정", self.open_settings)
        menu.addAction("설명서", self.open_manual)
        menu.addAction("업데이트 확인/진행", self.check_for_updates)
        menu.addAction("로그 폴더 열기", self.open_logs_folder)
        menu.addAction("진단 정보 저장", self.save_diagnostics)
        menu.addAction("상태 초기화", self.reset_runtime_state)
        menu.addSeparator()
        menu.addAction("보이기", self.showNormal)
        menu.addAction("종료", self.quit_app)

        self.tray.setContextMenu(menu)
        self.tray.activated.connect(self.on_tray_activated)
        if self._tray_available:
            self.tray.show()
        else:
            # A tray-less shell must remain discoverable through the main window.
            # Keep the menu configured so an external tray can appear later, but
            # do not hide the only user entry point.
            self.tray.hide()
            log_error("system tray is unavailable; starting with the main window visible")

__all__ = ["TrayUiMixin"]
