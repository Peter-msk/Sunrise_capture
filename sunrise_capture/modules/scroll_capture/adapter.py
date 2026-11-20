from __future__ import annotations

import traceback
from typing import Callable

try:
    from PySide6.QtCore import QObject, Signal
    from PySide6.QtGui import QImage
    from PySide6.QtWidgets import QMessageBox, QWidget
except (ImportError, OSError) as exc:
    _QT_IMPORT_ERROR = exc
    QObject = object
else:
    _QT_IMPORT_ERROR = None

from .models import CaptureMetadata, ScrollCaptureSettings
from .qt_runtime import launch_two_zone_scroll_capture

if _QT_IMPORT_ERROR is None:

    class ScrollCaptureActionAdapter(QObject):
        """Explicit bridge from an existing MainWindow to this one-file module."""

        started = Signal()
        completed = Signal(object, object)
        failed = Signal(str, str)

        def __init__(
            self,
            owner: QWidget,
            result_handler: Callable[[QImage, CaptureMetadata], None],
            error_handler: Callable[[str, str], None] | None = None,
            settings: ScrollCaptureSettings | None = None,
            preferences_handler: Callable[[bool, float], None] | None = None,
        ) -> None:
            super().__init__(owner)
            if not callable(result_handler):
                raise TypeError("result_handler must be callable")
            self.owner = owner
            self.result_handler = result_handler
            self.error_handler = error_handler
            self.settings = settings or ScrollCaptureSettings()
            self.preferences_handler = preferences_handler
            self._session = None

        def start(self) -> None:
            if self._session is not None:
                return
            self.started.emit()
            try:
                self._session = launch_two_zone_scroll_capture(
                    parent=self.owner,
                    on_completed=self._completed,
                    on_error=self._failed,
                    settings=self.settings,
                    on_preferences_changed=self.preferences_handler,
                )
                self._session.finished.connect(self._session_finished)
            except Exception as exc:  # noqa: BLE001
                self._session = None
                self._failed(str(exc), traceback.format_exc())

        def _completed(self, image: QImage, metadata: CaptureMetadata) -> None:
            try:
                self.result_handler(image, metadata)
            except Exception as exc:  # noqa: BLE001
                self._failed(str(exc), traceback.format_exc())
                return
            self.completed.emit(image, metadata)

        def _failed(self, message: str, details: str) -> None:
            if self.error_handler is not None:
                self.error_handler(message, details)
            else:
                QMessageBox.critical(
                    self.owner,
                    "스크롤 캡처 오류",
                    f"{message}\n\n상세 오류는 프로그램 로그에서 확인할 수 있습니다.",
                )
            self.failed.emit(message, details)

        def _session_finished(self) -> None:
            self._session = None


    def install_scroll_capture_action(
        owner: QWidget,
        trigger,
        result_handler: Callable[[QImage, CaptureMetadata], None],
        error_handler: Callable[[str, str], None] | None = None,
        settings: ScrollCaptureSettings | None = None,
        preferences_handler: Callable[[bool, float], None] | None = None,
    ) -> ScrollCaptureActionAdapter:
        """Create an adapter, connect ``trigger.clicked``, and retain it on owner."""
        adapter = ScrollCaptureActionAdapter(
            owner=owner,
            result_handler=result_handler,
            error_handler=error_handler,
            settings=settings,
            preferences_handler=preferences_handler,
        )
        clicked = getattr(trigger, "clicked", None)
        if clicked is None or not hasattr(clicked, "connect"):
            raise TypeError("trigger must expose a Qt clicked signal")
        clicked.connect(adapter.start)
        adapters = getattr(owner, "_sunrise_scroll_capture_adapters", None)
        if adapters is None:
            adapters = []
            setattr(owner, "_sunrise_scroll_capture_adapters", adapters)
        adapters.append(adapter)
        return adapter

else:

    class ScrollCaptureActionAdapter:  # pragma: no cover
        def __init__(self, *_args, **_kwargs) -> None:
            raise RuntimeError(f"PySide6를 불러올 수 없습니다: {_QT_IMPORT_ERROR}")

    def install_scroll_capture_action(*_args, **_kwargs):  # pragma: no cover
        raise RuntimeError(f"PySide6를 불러올 수 없습니다: {_QT_IMPORT_ERROR}")



__all__ = ["ScrollCaptureActionAdapter", "install_scroll_capture_action"]
