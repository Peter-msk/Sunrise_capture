from __future__ import annotations

from pathlib import Path
from typing import Any, List, Optional

from PIL import Image
from PySide6.QtCore import QTimer
from PySide6.QtGui import QPixmap
from PySide6.QtWidgets import QApplication, QMainWindow

from ._shared import APP_DISPLAY_NAME, APP_VERSION, RECENT_ITEMS_LIMIT
from .core import app_data_dir, app_icon, ensure_dirs, load_settings, log_error
from .modules.capture.cache_worker import CaptureCacheTask
from .modules.capture.memory_policy import cleanup_capture_cache
from .modules.capture.session_state import CaptureSessionManager
from .modules.core.session_recovery import SessionJournal
from .modules.capture.multi_selector import MultiAreaSelectorBox
from .window_mixins.base_session import SessionLifecycleMixin
from .window_mixins.base_window import WindowRuntimeMixin
from .window_mixins.recent_memory import RecentMemoryMixin


class MainWindowBase(SessionLifecycleMixin, WindowRuntimeMixin, RecentMemoryMixin, QMainWindow):
    def __init__(self):
        super().__init__()
        ensure_dirs()
        self.settings = load_settings()
        self.capture_sessions = CaptureSessionManager(logger=lambda message: log_error(message) if "failed" in message else None)
        self.floating_windows: List[Any] = []
        self.recent_pixmaps: List[QPixmap] = []
        self.recent_images: List[Optional[Image.Image]] = []
        self.recent_image_cache_paths: List[Optional[Path]] = []
        self.recent_image_cache_tasks: List[Optional[CaptureCacheTask]] = []
        self.recent_image_cache_owned: List[bool] = []
        self.recent_paths: List[Path] = []
        self._recent_capture_cache_dir = app_data_dir() / "cache" / "recent_captures"
        self.session_journal = SessionJournal(app_data_dir() / "session" / "session.json")
        self._previous_session = self.session_journal.begin(APP_VERSION)
        self._recovery_cache_candidates: List[Path] = []
        if self._previous_session is not None:
            self.recent_paths = [Path(item) for item in self._previous_session.recent_paths if Path(item).is_file()][:RECENT_ITEMS_LIMIT]
            try:
                self._recovery_cache_candidates = sorted(
                    self._recent_capture_cache_dir.glob("*.png"),
                    key=lambda path: path.stat().st_mtime,
                    reverse=True,
                )[:6]
            except Exception as exc:
                log_error(f"session recovery cache scan failed: {exc}")
        else:
            cleanup_capture_cache(self._recent_capture_cache_dir, max_files=0)
        try:
            self.session_journal.checkpoint(self.recent_paths)
        except Exception as exc:
            log_error(f"initial session checkpoint failed: {exc}")
        self.hotkey_hwnd = 0
        self._quit_in_progress = False
        self.screen_recorder: Optional[Any] = None
        self.record_control: Optional[Any] = None
        self._recording_selector = None
        self.multi_selectors: List[MultiAreaSelectorBox] = []
        self._multi_jpeg_worker = None
        self._multi_jpeg_progress = None
        self._multi_jpeg_context = None
        self._multi_template_overlay = None
        self._update_in_progress = False
        self._update_check_worker = None
        self._control_worker = None
        self._runtime_activated = False
        self._control_update_policy = "allow"
        self._control_requires_update_now = False
        self._control_message = ""
        self._notice_fetch_worker = None
        self._update_download_worker = None
        self._update_progress_dialog = None
        self._settings_dialog = None
        self._two_zone_scroll_capture_session = None
        self._topmost_notice_boxes = []
        self._quick_action_boxes = []
        self._settings_hidden_for_multi_resize = False
        self.notice_timer: Optional[QTimer] = None

        self.setWindowTitle(f"{APP_DISPLAY_NAME} {APP_VERSION}")
        self.setWindowIcon(app_icon())
        self.resize(560, 540)

        self.setup_ui()
        self.setup_tray()
        # Do not expose tray actions before Sunrise Control grants normal entry.
        try:
            if getattr(self, "tray", None):
                self.tray.hide()
        except Exception as exc:
            log_error(f"control startup tray hide failed: {exc}")
        app = QApplication.instance()
        if app is not None:
            try:
                app.aboutToQuit.connect(self._mark_session_clean)
            except Exception as exc:
                log_error(f"session clean hook failed: {exc}")
        # Hotkeys, tray visibility and user workflows are activated only after
        # the central Sunrise Control decision is resolved.

    def activate_runtime_after_control(self) -> None:
        if self._runtime_activated:
            return
        self._runtime_activated = True
        self.apply_startup_setting()
        self.register_hotkeys()
        try:
            if getattr(self, "_tray_available", True) and getattr(self, "tray", None):
                self.tray.show()
        except Exception as exc:
            log_error(f"control startup tray activation failed: {exc}")
        # Notice polling remains a user preference. The version update check is
        # handled separately by app_entry so a newly discovered version always
        # goes through the mandatory update gate.
        if getattr(self.settings, "check_updates_on_startup", True):
            QTimer.singleShot(1800, self.refresh_notices_on_startup)
            self.start_notice_polling_timer()
        if self._previous_session is not None:
            QTimer.singleShot(1200, self._offer_session_recovery)

__all__ = ["MainWindowBase"]
