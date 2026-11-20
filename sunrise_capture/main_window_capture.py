from __future__ import annotations

"""Capture-related main-window behavior composed from focused mixins."""

from .window_mixins.area_capture import AreaCaptureMixin
from .window_mixins.before_after import BeforeAfterMixin
from .window_mixins.capture_result import CaptureResultMixin
from .window_mixins.fixed_area import FixedAreaWorkflowMixin
from .window_mixins.recording import RecordingMixin
from .window_mixins.screen_capture import ScreenCaptureMixin
from .window_mixins.scroll_capture import ScrollCaptureMixin


class MainWindowCaptureMixin(
    CaptureResultMixin,
    AreaCaptureMixin,
    BeforeAfterMixin,
    ScrollCaptureMixin,
    FixedAreaWorkflowMixin,
    RecordingMixin,
    ScreenCaptureMixin,
):
    """Composition point for capture-related MainWindow behavior."""


__all__ = ["MainWindowCaptureMixin"]
