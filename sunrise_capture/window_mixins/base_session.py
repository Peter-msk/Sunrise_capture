from __future__ import annotations

from PySide6.QtWidgets import QMessageBox

from .._shared import APP_DISPLAY_NAME
from ..core import log_error
from ..modules.capture.memory_policy import load_capture_cache, remove_capture_cache


class SessionLifecycleMixin:
    def _offer_session_recovery(self):
        candidates = list(getattr(self, "_recovery_cache_candidates", []) or [])
        previous = getattr(self, "_previous_session", None)
        if previous is None:
            return
        if not candidates:
            if self.recent_paths:
                self._refresh_recent_views()
            self._previous_session = None
            return
        reply = QMessageBox.question(
            self,
            APP_DISPLAY_NAME,
            f"이전 실행이 정상 종료되지 않았습니다.\n복구 가능한 임시 캡처 {len(candidates)}개를 최근 항목으로 복원할까요?",
            QMessageBox.Yes | QMessageBox.No,
            QMessageBox.Yes,
        )
        if reply == QMessageBox.Yes:
            restored = 0
            for path in reversed(candidates):
                try:
                    image = load_capture_cache(path)
                    try:
                        self.remember_capture(image, require_full_pixmap=False)
                        restored += 1
                    finally:
                        image.close()
                except Exception as exc:
                    log_error(f"session recovery image failed: {exc}")
                finally:
                    remove_capture_cache(path)
            if restored:
                self.notify(f"이전 임시 캡처 {restored}개를 복원했습니다.")
        else:
            for path in candidates:
                remove_capture_cache(path)
        self._recovery_cache_candidates = []
        self._previous_session = None
        self._refresh_recent_views()

    def _checkpoint_session(self):
        try:
            self.session_journal.checkpoint(self.recent_paths)
        except Exception as exc:
            log_error(f"session checkpoint failed: {exc}")

    def _mark_session_clean(self):
        try:
            self.session_journal.mark_clean()
        except Exception as exc:
            log_error(f"session clean marker failed: {exc}")

__all__ = ["SessionLifecycleMixin"]
