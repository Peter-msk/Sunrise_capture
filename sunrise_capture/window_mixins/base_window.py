from __future__ import annotations

import ctypes
import ctypes.wintypes

from PySide6.QtCore import QTimer, Qt
from PySide6.QtGui import QCursor, QGuiApplication
from PySide6.QtWidgets import QApplication, QDialog, QHBoxLayout, QLabel, QSystemTrayIcon

from .._shared import (
    APP_DISPLAY_NAME, HOTKEY_ID_ACTIVE, HOTKEY_ID_AREA, HOTKEY_ID_FLOAT_RECENT, HOTKEY_ID_FULL,
    HOTKEY_ID_PIN, WM_HOTKEY, user32,
)
from ..core import log_error, monitors, parse_hotkey
from ..modules.capture.cache_worker import shutdown_capture_cache_worker
from ..ui_dashboard_components import ResponsiveMonitorButton


class WindowRuntimeMixin:
    def nativeEvent(self, eventType, message):
        if user32 is None:
            return super().nativeEvent(eventType, message)
        try:
            msg = ctypes.wintypes.MSG.from_address(int(message))
            if msg.message == WM_HOTKEY:
                self.on_hotkey(int(msg.wParam))
                return True, 0
        except Exception as e:
            log_error(f"MainWindow.nativeEvent failed: {e}")
        return super().nativeEvent(eventType, message)

    def _show_topmost_notice(self, message: str, timeout_ms: int = 2200):
        """
        Non-blocking top-most toast for capture overlays.
        Use a frameless QDialog instead of QMessageBox so there is no OK button,
        no modal event loop, and no chance for the resize overlay to be re-entered after deletion.
        """
        try:
            toast = QDialog(None)
            toast.setWindowFlags(Qt.Tool | Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint)
            toast.setAttribute(Qt.WA_DeleteOnClose, True)
            toast.setModal(False)
            toast.setObjectName("SunriseTopmostToast")
            toast.setStyleSheet("""
                QDialog#SunriseTopmostToast {
                    background: #20242d;
                    border: 1px solid #00bcd4;
                    border-radius: 10px;
                }
                QLabel {
                    color: #ffffff;
                    font-family: '맑은 고딕';
                    font-size: 10pt;
                    font-weight: 600;
                    padding: 12px 18px;
                }
            """)
            layout = QHBoxLayout(toast)
            layout.setContentsMargins(8, 6, 8, 6)
            label = QLabel(str(message), toast)
            label.setWordWrap(True)
            layout.addWidget(label)
            toast.adjustSize()
            toast.resize(max(360, toast.width()), max(72, toast.height()))

            screen = QGuiApplication.screenAt(QCursor.pos()) or QGuiApplication.primaryScreen()
            if screen:
                geo = screen.availableGeometry()
                x = geo.center().x() - toast.width() // 2
                y = geo.top() + max(80, geo.height() // 6)
                toast.move(x, y)

            self._topmost_notice_boxes.append(toast)

            def cleanup_notice(*_):
                try:
                    if toast in self._topmost_notice_boxes:
                        self._topmost_notice_boxes.remove(toast)
                except Exception:
                    pass

            toast.destroyed.connect(cleanup_notice)

            def bring_to_front():
                try:
                    toast.raise_()
                    toast.activateWindow()
                except Exception:
                    pass

            toast.show()
            QTimer.singleShot(0, bring_to_front)
            QTimer.singleShot(120, bring_to_front)
            if timeout_ms and timeout_ms > 0:
                QTimer.singleShot(timeout_ms, lambda t=toast: t.close())
            return toast
        except Exception as e:
            log_error(f"topmost non-blocking notice failed: {e}")
            return None

    def refresh_monitors(self):
        try:
            mons = monitors()
            physical_count = max(0, len(mons) - 1)

            # Build only the buttons that actually exist.  The adaptive grid
            # wraps them according to the available width and owns its exact
            # content height, so no empty monitor rows are reserved.
            if hasattr(self, "monitor_buttons_grid"):
                buttons = []

                def make_monitor_button(
                    idx: int,
                    title: str,
                    detail: str,
                    tooltip: str = "",
                    icon_name: str = "monitor",
                ):
                    btn = ResponsiveMonitorButton(title, detail, icon_name=icon_name)
                    btn.setToolTip(tooltip or f"{title} {detail}")
                    btn.clicked.connect(
                        lambda checked=False, monitor_idx=idx: self._capture_monitor_from_button(monitor_idx)
                    )
                    buttons.append(btn)

                virtual = mons[0] if mons else {"width": 0, "height": 0}
                make_monitor_button(
                    0,
                    "전체 화면",
                    f"{virtual.get('width', 0)} × {virtual.get('height', 0)}",
                    "전체 가상 화면을 캡처합니다.",
                    icon_name="full_screen",
                )
                for i, m in enumerate(mons[1:], start=1):
                    detail = f"{m['width']} × {m['height']}"
                    tooltip = f"디스플레이 {i}: {m['width']}x{m['height']} ({m['left']},{m['top']})"
                    make_monitor_button(i, f"디스플레이 {i}", detail, tooltip)
                self.monitor_buttons_grid.replace_buttons(buttons)
            if hasattr(self, "monitor_count_label"):
                self.monitor_count_label.setText(f"감지된 모니터: {physical_count}개")
            if hasattr(self, "_schedule_workspace_density_update"):
                self._schedule_workspace_density_update()
        except Exception as e:
            log_error(f"refresh monitors failed: {e}")
            if hasattr(self, "monitor_count_label"):
                self.monitor_count_label.setText("감지된 모니터: 확인 실패")

    def _capture_monitor_from_button(self, idx: int):
        self.hide()
        QTimer.singleShot(160, lambda: self._capture_monitor_after_hide(int(idx)))

    def register_hotkeys(self):
        self.unregister_hotkeys()
        self.hotkey_failed = []
        if not self.settings.hotkeys_enabled or user32 is None:
            return []

        self.hotkey_hwnd = int(self.winId())
        pairs = [
            (HOTKEY_ID_AREA, "영역 캡처", self.settings.area_hotkey),
            (HOTKEY_ID_PIN, "영역 지정 후 캡처", self.settings.pin_hotkey),
            (HOTKEY_ID_FULL, "전체 화면 캡처", self.settings.full_hotkey),
            (HOTKEY_ID_ACTIVE, "활성 창 캡처", self.settings.active_hotkey),
            (HOTKEY_ID_FLOAT_RECENT, "최근 플로팅", self.settings.float_recent_hotkey),
        ]
        failed = []
        for hid, label, text_value in pairs:
            mod, key = parse_hotkey(text_value)
            if key is None:
                failed.append(f"{label}: {text_value or '(비어 있음)'}")
                continue
            ok = user32.RegisterHotKey(ctypes.wintypes.HWND(self.hotkey_hwnd), hid, mod, key)
            if not ok:
                failed.append(f"{label}: {text_value}")
        if failed:
            self.hotkey_failed = failed
            log_error(f"Hotkey register failed: {failed}")
        return failed

    def unregister_hotkeys(self):
        if user32 is None:
            self.hotkey_hwnd = 0
            return
        hwnd = getattr(self, "hotkey_hwnd", 0)
        for hid in [HOTKEY_ID_AREA, HOTKEY_ID_PIN, HOTKEY_ID_FULL, HOTKEY_ID_ACTIVE, HOTKEY_ID_FLOAT_RECENT]:
            try:
                if hwnd:
                    user32.UnregisterHotKey(ctypes.wintypes.HWND(hwnd), hid)
                else:
                    user32.UnregisterHotKey(None, hid)
            except Exception:
                pass

    def on_hotkey(self, hid: int):
        if hid == HOTKEY_ID_AREA:
            self.capture_area()
        elif hid == HOTKEY_ID_PIN:
            self.capture_fixed_area()
        elif hid == HOTKEY_ID_FULL:
            self.capture_fullscreen()
        elif hid == HOTKEY_ID_ACTIVE:
            self.capture_active_window()
        elif hid == HOTKEY_ID_FLOAT_RECENT:
            self.float_recent()

    def on_tray_activated(self, reason):
        if reason == QSystemTrayIcon.DoubleClick:
            self.showNormal()
            self.activateWindow()

    def closeEvent(self, event):
        if not getattr(self, "_tray_available", True):
            event.accept()
            QApplication.quit()
            return
        event.ignore()
        self.hide()
        self.notify("트레이에서 계속 실행 중입니다.")

    def quit_app(self):
        if getattr(self, "_quit_in_progress", False):
            return
        self._quit_in_progress = True
        # QThread children must be stopped before the MainWindow is destroyed.
        # Network reads are bounded by the worker timeout; JPEG cancellation is
        # cooperative between images, so allow the current encode to finish.
        background_busy = []
        for attr_name, label, wait_ms in (
            ("_control_worker", "Sunrise Control 확인", 7000),
            ("_update_check_worker", "업데이트 정보 확인", 12000),
            ("_notice_fetch_worker", "공지사항 확인", 10000),
            ("_update_download_worker", "업데이트 다운로드", 12000),
            ("_multi_jpeg_worker", "다중 영역 JPG 저장", 30000),
        ):
            try:
                worker = getattr(self, attr_name, None)
                if worker is None or not worker.isRunning():
                    continue
                cancel = getattr(worker, "cancel", None)
                if callable(cancel):
                    cancel()
                if not worker.wait(wait_ms):
                    background_busy.append(label)
                    log_error(f"{label} worker did not stop within {wait_ms} ms during quit")
            except Exception as exc:
                background_busy.append(label)
                log_error(f"{label} worker shutdown failed during quit: {exc}")

        try:
            if self.screen_recorder:
                shutdown = getattr(self.screen_recorder, "shutdown", None)
                if callable(shutdown):
                    if shutdown(timeout_ms=10000) is False:
                        background_busy.append("영역 녹화")
                elif self.screen_recorder.is_recording():
                    self.screen_recorder.stop()
                    background_busy.append("영역 녹화")
        except Exception as exc:
            log_error(f"recording shutdown failed during quit: {exc}")

        if background_busy:
            self._quit_in_progress = False
            try:
                if getattr(self, "tray", None):
                    self.tray.showMessage(
                        APP_DISPLAY_NAME,
                        "종료 전 백그라운드 작업을 정리하고 있습니다: " + ", ".join(background_busy),
                        QSystemTrayIcon.Warning,
                        2500,
                    )
            except Exception as exc:
                log_error(f"quit deferral notification failed: {exc}")
            return

        self.unregister_hotkeys()
        try:
            self._clear_recent_memory(refresh=False)
        except Exception as exc:
            log_error(f"recent memory cleanup failed during quit: {exc}")
        self._mark_session_clean()
        shutdown_capture_cache_worker(wait=False)
        QApplication.quit()

    def notify(self, message: str):
        """
        일반 기능 실행 알림은 기본적으로 표시하지 않습니다.
        설정에서 '기능 실행 알림 표시'를 켠 경우에만 트레이 알림을 표시합니다.
        """
        try:
            if not getattr(self.settings, "show_notifications", False):
                return
            self.tray.showMessage(APP_DISPLAY_NAME, message, QSystemTrayIcon.Information, 1200)
        except Exception:
            pass

__all__ = ["WindowRuntimeMixin"]
