from __future__ import annotations

from .geometry import DEFAULT_FIXED_RATIO, clamp_fixed_ratio
from .qt_compat import QT_IMPORT_ERROR, QPoint, QRect, Qt, Signal, QWidget
from .selector_interaction import ScrollSelectorInteractionMixin
from .selector_lifecycle import ScrollSelectorLifecycleMixin
from .selector_mode import ScrollSelectorModeMixin
from .toolbar import ScrollCaptureToolbar

if QT_IMPORT_ERROR is None:
    class ScrollAreaSelector(ScrollSelectorLifecycleMixin, ScrollSelectorInteractionMixin, ScrollSelectorModeMixin, QWidget):
        """Live, movable and resizable two-zone selector."""

        accepted = Signal(object)
        canceled = Signal()
        preferences_changed = Signal(bool, float)

        HANDLE = 9

        def __init__(
                    self,
                    screen=None,
                    parent: QWidget | None = None,
                    *,
                    use_fixed_region: bool = False,
                    fixed_region_ratio: float = DEFAULT_FIXED_RATIO,
                ) -> None:
            super().__init__(None)
            self._preferred_screen = screen
            self._use_fixed_region = bool(use_fixed_region)
            self._fixed_region_ratio = clamp_fixed_ratio(fixed_region_ratio)
            self._split_y = 0
            self._last_split_y = 0
            self._mode: str | None = None
            self._press_global = QPoint()
            self._start_geometry = QRect()
            self._dragging_split = False
            self._passthrough = False
            self._accepted = False
            self._cancel_emitted = False
            self._started = False
            self._repositioning_toolbar = False

            self.setWindowTitle("Sunrise Capture · 스크롤 캡처 영역")
            self.setWindowFlags(
                Qt.WindowType.Window
                | Qt.WindowType.FramelessWindowHint
                | Qt.WindowType.WindowStaysOnTopHint
                | Qt.WindowType.Tool
            )
            self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
            self.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose, False)
            self.setMouseTracking(True)
            self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
            self.setProperty("sunrise_capture_surface", True)
            self.setProperty("sunrise_click_safe_popup", True)

            self.toolbar = ScrollCaptureToolbar(
                use_fixed_region=self._use_fixed_region,
            )
            self.toolbar.start_requested.connect(self._confirm)
            self.toolbar.passthrough_toggled.connect(self._set_passthrough)
            self.toolbar.fixed_toggled.connect(self._set_fixed_enabled)
            self.toolbar.fixed_adjust_requested.connect(self._adjust_fixed_height)
            self.toolbar.move_to_cursor_requested.connect(self._move_to_cursor_screen)
            self.toolbar.close_requested.connect(self.close)

else:
    class ScrollAreaSelector:  # pragma: no cover
        def __init__(self, *_args, **_kwargs) -> None:
            raise RuntimeError(f"PySide6를 불러올 수 없습니다: {QT_IMPORT_ERROR}")

__all__ = ["ScrollAreaSelector"]
