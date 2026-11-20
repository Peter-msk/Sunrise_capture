from __future__ import annotations

import traceback
from dataclasses import replace
from typing import TYPE_CHECKING

from PIL import Image
from PySide6.QtCore import QRect
from PySide6.QtWidgets import QMessageBox

from .._shared import APP_DISPLAY_NAME
from ..core import log_error, log_info, qimage_to_pil, save_settings
from ..modules.capture.output_resolution import native_pixel_budget_for_scale, normalize_output_resolution_percent, resize_capture_for_output
from ..modules.capture.session_state import CaptureSessionState

if TYPE_CHECKING:
    from ..modules.scroll_capture import CaptureMetadata


class ScrollCaptureMixin:
    def open_scroll_capture(self):
        """고정영역과 스크롤영역을 분리해 웹페이지를 자동 연결 캡처합니다."""
        from ..modules.scroll_capture import (
            ScrollCaptureSettings,
            launch_two_zone_scroll_capture,
        )

        # Runtime ownership is the authoritative guard.  Do not create/replace
        # the registry entry before checking the live QObject, otherwise a
        # second click can clear the registry while the first capture continues.
        sessions = getattr(self, "capture_sessions", None)
        active = getattr(self, "_two_zone_scroll_capture_session", None)
        if active is not None:
            try:
                if bool(active.is_active):
                    self.notify("스크롤 캡처가 이미 실행 중입니다.")
                    try:
                        active.selector.toolbar.raise_()
                        active.selector.toolbar.activateWindow()
                    except Exception:
                        pass
                    return
            except (AttributeError, RuntimeError):
                pass
            # A completed/deleted wrapper must never block a new capture.
            self._two_zone_scroll_capture_session = None

        if sessions is not None and not sessions.begin("scroll", "scroll_capture", replace=False):
            QMessageBox.information(self, APP_DISPLAY_NAME, "이미 스크롤 캡처 세션이 실행 중입니다.")
            return

        old_overlay = getattr(self, "overlay", None)
        if old_overlay:
            try:
                old_overlay.close()
            except Exception as exc:
                log_error(f"nonfatal main_window_capture.py:360: {exc}")
            self.overlay = None

        resolution_percent = normalize_output_resolution_percent(
            getattr(self.settings, "scroll_capture_resolution_percent", 100)
        )
        native_pixel_budget = native_pixel_budget_for_scale(resolution_percent)
        settings = ScrollCaptureSettings(
            wheel_notches=3,
            after_scroll_delay_ms=170,
            settle_timeout_ms=1800,
            max_frames=160,
            max_output_pixels=native_pixel_budget,
            max_capture_seconds=300,
            minimum_confidence=0.62,
            stop_after_rejected_frames=3,
            stop_after_unchanged_attempts=3,
            use_fixed_region=bool(self.settings.scroll_capture_use_fixed_region),
            fixed_region_ratio=float(self.settings.scroll_capture_fixed_ratio),
        )
        try:
            self.notify(
                "스크롤 영역창을 원하는 모니터로 이동·크기조절한 뒤, "
                f"고정영역과 대상 조작 모드를 설정하세요. 출력 {resolution_percent}%"
            )
            session = launch_two_zone_scroll_capture(
                parent=self,
                on_completed=self._two_zone_scroll_capture_completed,
                on_error=self._two_zone_scroll_capture_failed,
                settings=settings,
                result_mode="pil",
                on_preferences_changed=self._save_scroll_capture_preferences,
            )
            self._two_zone_scroll_capture_session = session
            session.finished.connect(
                lambda current=session: self._two_zone_scroll_capture_session_closed(current)
            )
        except Exception as exc:
            self._two_zone_scroll_capture_session = None
            if sessions is not None:
                sessions.finish("scroll", CaptureSessionState.FAILED, "launch failed")
            log_error(
                "two-zone scroll capture launch failed: "
                f"{exc}\n{traceback.format_exc()}"
            )
            self.showNormal()
            QMessageBox.warning(
                self,
                APP_DISPLAY_NAME,
                f"스크롤 캡처 선택창을 열지 못했습니다.\n{exc}",
            )

    def _save_scroll_capture_preferences(
        self,
        use_fixed_region: bool,
        fixed_region_ratio: float,
    ):
        """Persist only confirmed selector preferences, not canceled experiments."""
        enabled = bool(use_fixed_region)
        ratio = max(0.02, min(0.75, float(fixed_region_ratio)))
        changed = (
            self.settings.scroll_capture_use_fixed_region != enabled
            or abs(float(self.settings.scroll_capture_fixed_ratio) - ratio) > 0.0001
        )
        self.settings.scroll_capture_use_fixed_region = enabled
        self.settings.scroll_capture_fixed_ratio = ratio
        if not changed:
            return
        try:
            save_settings(self.settings)
            log_info(
                "scroll capture fixed-region preference saved: "
                f"enabled={enabled}, ratio={ratio:.4f}"
            )
        except Exception as exc:
            log_error(f"scroll capture preference save failed: {exc}")

    def _two_zone_scroll_capture_session_closed(self, closed_session=None):
        sessions = getattr(self, "capture_sessions", None)
        if sessions is not None and sessions.is_active("scroll"):
            outcome = str(getattr(closed_session, "terminal_outcome", "") or "").lower()
            if outcome == "completed":
                final_state = CaptureSessionState.COMPLETED
            elif outcome == "failed":
                final_state = CaptureSessionState.FAILED
            else:
                final_state = CaptureSessionState.CANCELLED
            sessions.finish("scroll", final_state, f"session closed: {outcome or 'cancelled'}")
        current = getattr(self, "_two_zone_scroll_capture_session", None)
        if closed_session is None or current is closed_session:
            self._two_zone_scroll_capture_session = None
        try:
            sessions = getattr(self, "_sunrise_scroll_capture_sessions", None)
            if isinstance(sessions, list):
                sessions[:] = [item for item in sessions if getattr(item, "is_active", False)]
        except (AttributeError, RuntimeError):
            self._sunrise_scroll_capture_sessions = []

    def _two_zone_scroll_capture_completed(
        self,
        image: object,
        metadata: "CaptureMetadata",
    ):
        """새 스크롤 엔진 결과를 기존 저장·복사·편집 흐름에 연결합니다."""
        result = None
        handed_off = False
        try:
            result = image if isinstance(image, Image.Image) else qimage_to_pil(image)
            resolution_percent = normalize_output_resolution_percent(
                getattr(self.settings, "scroll_capture_resolution_percent", 100)
            )
            scaled_result = resize_capture_for_output(result, resolution_percent)
            if scaled_result is not result:
                result.close()
                result = scaled_result
                scale = resolution_percent / 100.0
                metadata = replace(
                    metadata,
                    output_width=result.width,
                    output_height=result.height,
                    fixed_height=max(0, int(round(metadata.fixed_height * scale))),
                    scroll_viewport_height=max(1, int(round(metadata.scroll_viewport_height * scale))),
                )
            region = metadata.region or {}
            rect = QRect(
                int(region.get("x", 0)),
                int(region.get("y", 0)),
                max(1, int(region.get("width", result.width))),
                max(1, int(region.get("height", min(result.height, 900)))),
            )
            handed_off = True
            self.process_capture(
                result,
                rect,
                source="Scroll Capture",
                pin_to_screen=False,
                release_source_after=True,
            )
            log_info(
                "two-zone scroll capture completed: "
                f"resolution={resolution_percent}%, "
                f"frames={metadata.frame_count}, "
                f"size={metadata.output_width}x{metadata.output_height}, "
                f"fixed={metadata.fixed_height}, "
                f"confidence={metadata.minimum_confidence:.4f}, "
                f"reason={metadata.stopped_reason}, "
                f"elapsed={metadata.elapsed_seconds:.2f}s"
            )
            self.notify(
                f"스크롤 캡처 완료 · {metadata.frame_count}개 화면 · "
                f"출력 {resolution_percent}% · {metadata.output_width:,}×{metadata.output_height:,}px"
            )
        except Exception as exc:
            if result is not None and not handed_off:
                try:
                    result.close()
                except Exception as close_exc:
                    log_error(f"scroll scaled result close failed: {close_exc}")
            self._two_zone_scroll_capture_failed(str(exc), traceback.format_exc())

    def _two_zone_scroll_capture_failed(self, message: str, details: str):
        sessions = getattr(self, "capture_sessions", None)
        if sessions is not None:
            sessions.finish("scroll", CaptureSessionState.FAILED, str(message))
        log_error(f"two-zone scroll capture failed: {message}\n{details}")
        try:
            self.showNormal()
            self.raise_()
        except Exception as exc:
            log_error(f"nonfatal main_window_capture.py:446: {exc}")
        QMessageBox.warning(
            self,
            APP_DISPLAY_NAME,
            "스크롤 캡처를 완료하지 못했습니다.\n"
            f"{message}\n\n자세한 내용은 설정/문의의 로그 기록에서 확인하세요.",
        )


__all__ = ["ScrollCaptureMixin"]
