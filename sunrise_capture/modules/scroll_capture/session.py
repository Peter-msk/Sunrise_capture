from __future__ import annotations

import traceback
import weakref
from typing import Callable

from PIL import Image

from .controller import ScrollCaptureController
from .models import CaptureMetadata, CaptureRegion, ScrollCaptureSettings
from .qt_compat import (
    QT_IMPORT_ERROR,
    QApplication,
    QImage,
    QMessageBox,
    QObject,
    QTimer,
    QWidget,
    Signal,
)
from .selector import ScrollAreaSelector

if QT_IMPORT_ERROR is None:
    class TwoZoneScrollCaptureSession(QObject):
        """Own one complete selector -> controller -> result lifecycle."""

        finished = Signal()

        def __init__(
            self,
            parent: QWidget | None,
            on_completed: Callable[[object, CaptureMetadata], None] | None,
            on_error: Callable[[str, str], None] | None,
            settings: ScrollCaptureSettings | None,
            screen=None,
            result_mode: str = "qimage",
            on_preferences_changed: Callable[[bool, float], None] | None = None,
        ) -> None:
            super().__init__(parent)
            self.parent_widget = parent
            self.on_completed = on_completed
            self.on_error = on_error
            self.settings = settings or ScrollCaptureSettings()
            self.result_mode = "pil" if str(result_mode).lower() == "pil" else "qimage"
            self.on_preferences_changed = on_preferences_changed
            self.selector = ScrollAreaSelector(
                screen=screen,
                parent=parent,
                use_fixed_region=self.settings.use_fixed_region,
                fixed_region_ratio=self.settings.fixed_region_ratio,
            )
            self.controller: ScrollCaptureController | None = None
            self._success = False
            self._terminal_outcome = "active"
            self._active = True
            self._finalized = False
            self._parent_was_visible = bool(parent is not None and parent.isVisible())
            self.selector.accepted.connect(self._region_selected)
            self.selector.canceled.connect(self._canceled)
            self.selector.preferences_changed.connect(self._preferences_changed)

        @property
        def is_active(self) -> bool:
            return bool(self._active and not self._finalized)

        @property
        def terminal_outcome(self) -> str:
            return str(self._terminal_outcome)

        def begin(self) -> None:
            if not self.is_active:
                return
            if self.parent_widget is not None and self._parent_was_visible:
                self.parent_widget.hide()
            QTimer.singleShot(80, self._begin_selector_if_active)

        def _begin_selector_if_active(self) -> None:
            if self.is_active:
                self.selector.begin()

        def _preferences_changed(self, use_fixed_region: bool, fixed_region_ratio: float) -> None:
            self.settings.use_fixed_region = bool(use_fixed_region)
            self.settings.fixed_region_ratio = float(fixed_region_ratio)
            if self.on_preferences_changed is not None:
                self.on_preferences_changed(
                    self.settings.use_fixed_region,
                    self.settings.fixed_region_ratio,
                )

        def _region_selected(self, region: CaptureRegion) -> None:
            if not self.is_active:
                return
            self.selector.hide()
            self.controller = ScrollCaptureController(
                region,
                settings=self.settings,
                parent=None,
            )
            self.controller.capture_completed.connect(self._completed)
            self.controller.capture_failed.connect(self._failed)
            self.controller.lifecycle_finished.connect(self._controller_closed)
            self.controller.start()

        def _completed(self, image: Image.Image, metadata: CaptureMetadata) -> None:
            self._success = True
            self._terminal_outcome = "completed"
            self._restore_parent()
            delivered = False
            try:
                if self.result_mode == "pil":
                    if self.on_completed is not None:
                        self.on_completed(image, metadata)
                        delivered = True
                    else:
                        qimage = pil_image_to_qimage(image)
                        QApplication.clipboard().setImage(qimage)
                else:
                    qimage = pil_image_to_qimage(image)
                    if self.on_completed is not None:
                        self.on_completed(qimage, metadata)
                    else:
                        QApplication.clipboard().setImage(qimage)
            except Exception as exc:  # noqa: BLE001
                self._success = False
                self._terminal_outcome = "failed"
                self._restore_parent()
                details = traceback.format_exc()
                if self.on_error is not None:
                    self.on_error(str(exc), details)
                else:
                    QMessageBox.critical(
                        self.parent_widget,
                        "스크롤 캡처 결과 처리 오류",
                        f"캡처 이미지를 편집 흐름으로 전달하지 못했습니다.\n\n{exc}",
                    )
            finally:
                if not delivered:
                    try:
                        image.close()
                    except Exception:
                        pass

        def _failed(self, message: str, details: str) -> None:
            self._terminal_outcome = "failed"
            self._restore_parent()
            if self.on_error is not None:
                self.on_error(message, details)
            else:
                QMessageBox.critical(
                    self.parent_widget,
                    "스크롤 캡처 오류",
                    f"{message}\n\n자세한 내용은 프로그램 로그를 확인하세요.",
                )

        def _controller_closed(self) -> None:
            self.controller = None
            if not self._success:
                self._restore_parent()
            self._finalize()

        def _canceled(self) -> None:
            self._terminal_outcome = "cancelled"
            self._restore_parent()
            self._finalize()

        def cancel(self) -> None:
            """Close an idle selector or request a safe partial stop while capturing."""
            if not self.is_active:
                return
            if self.controller is not None:
                self.controller.request_stop()
                return
            try:
                self.selector.close()
            except RuntimeError:
                self._finalize()

        def _restore_parent(self) -> None:
            if self.parent_widget is not None and self._parent_was_visible:
                self.parent_widget.showNormal()
                self.parent_widget.raise_()
                self.parent_widget.activateWindow()

        def _finalize(self) -> None:
            if self._finalized:
                return
            self._finalized = True
            self._active = False
            self._restore_parent()
            try:
                if self.selector is not None:
                    self.selector.hide()
                    self.selector.deleteLater()
            except RuntimeError:
                pass
            self.finished.emit()
            self.on_completed = None
            self.on_error = None
            self.on_preferences_changed = None
            self.deleteLater()

    def pil_image_to_qimage(image: Image.Image) -> QImage:
        rgb = image.convert("RGB")
        data = rgb.tobytes("raw", "RGB")
        qimage = QImage(
            data,
            rgb.width,
            rgb.height,
            rgb.width * 3,
            QImage.Format.Format_RGB888,
        )
        return qimage.copy()

    def launch_two_zone_scroll_capture(
        parent: QWidget | None = None,
        on_completed: Callable[[object, CaptureMetadata], None] | None = None,
        on_error: Callable[[str, str], None] | None = None,
        *,
        settings: ScrollCaptureSettings | None = None,
        screen=None,
        result_mode: str = "qimage",
        on_preferences_changed: Callable[[bool, float], None] | None = None,
    ) -> TwoZoneScrollCaptureSession:
        """Launch the live two-zone selector and return its active session."""

        session = TwoZoneScrollCaptureSession(
            parent=parent,
            on_completed=on_completed,
            on_error=on_error,
            settings=settings,
            screen=screen,
            result_mode=result_mode,
            on_preferences_changed=on_preferences_changed,
        )
        # Generic callers may not retain the returned QObject. Keep it on the
        # parent only until the explicit finished signal fires; do not wait for
        # QObject.destroyed, which previously created a permanent ownership loop.
        if parent is not None:
            sessions = getattr(parent, "_sunrise_scroll_capture_sessions", None)
            if sessions is None:
                sessions = []
                setattr(parent, "_sunrise_scroll_capture_sessions", sessions)
            sessions.append(session)
            parent_ref = weakref.ref(parent)
            session_ref = weakref.ref(session)

            def release_reference() -> None:
                owner = parent_ref()
                current = session_ref()
                if owner is not None and current is not None:
                    _remove_session_reference(owner, current)

            session.finished.connect(release_reference)
        session.begin()
        return session

    def _remove_session_reference(parent: QWidget, session: TwoZoneScrollCaptureSession) -> None:
        sessions = getattr(parent, "_sunrise_scroll_capture_sessions", None)
        if isinstance(sessions, list):
            try:
                sessions.remove(session)
            except ValueError:
                pass
else:
    class TwoZoneScrollCaptureSession:  # pragma: no cover
        def __init__(self, *_args, **_kwargs) -> None:
            raise RuntimeError(f"PySide6를 불러올 수 없습니다: {QT_IMPORT_ERROR}")

    def pil_image_to_qimage(_image: Image.Image):  # pragma: no cover
        raise RuntimeError(f"PySide6를 불러올 수 없습니다: {QT_IMPORT_ERROR}")

    def launch_two_zone_scroll_capture(*_args, **_kwargs):  # pragma: no cover
        raise RuntimeError(f"PySide6를 불러올 수 없습니다: {QT_IMPORT_ERROR}")


__all__ = [
    "TwoZoneScrollCaptureSession",
    "launch_two_zone_scroll_capture",
    "pil_image_to_qimage",
]
