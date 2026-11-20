from __future__ import annotations

from .geometry import MIN_SELECTION_HEIGHT, calculate_fixed_height, fit_rect_to_screen
from .qt_compat import QCursor, QGuiApplication, QRect, Qt


class ScrollSelectorLifecycleMixin:
    @property
    def use_fixed_region(self) -> bool:
        return self._use_fixed_region

    @property
    def fixed_region_ratio(self) -> float:
        return self._current_fixed_ratio()

    @property
    def passthrough_enabled(self) -> bool:
        return self._passthrough

    def begin(self) -> None:
        if self._started:
            return
        self._started = True
        self._move_to_cursor_screen(initial=True)
        self.show()
        self.raise_()
        self.activateWindow()
        self.setFocus(Qt.FocusReason.ActiveWindowFocusReason)
        self.toolbar.show()
        self.toolbar.raise_()
        self._position_toolbar()
        self._update_toolbar_status()

    def _screen_for_rect(self, rect: QRect):
        screens = list(QGuiApplication.screens())
        if not screens:
            return QGuiApplication.primaryScreen()
        center_screen = QGuiApplication.screenAt(rect.center())
        if center_screen is not None:
            return center_screen

        def area(screen) -> int:
            overlap = screen.geometry().intersected(rect)
            return max(0, overlap.width()) * max(0, overlap.height())

        return max(screens, key=area)

    def _move_to_cursor_screen(self, initial: bool = False) -> None:
        screen = (
            self._preferred_screen
            if initial and self._preferred_screen is not None
            else QGuiApplication.screenAt(QCursor.pos())
        ) or QGuiApplication.primaryScreen()
        if screen is None:
            raise RuntimeError("사용 가능한 모니터를 찾지 못했습니다.")
        available = screen.availableGeometry()
        width = min(900, max(420, available.width() - 140))
        height = min(620, max(260, available.height() - 210))
        x = available.left() + max(12, (available.width() - width) // 2)
        y = available.top() + max(74, (available.height() - height) // 2)
        self.setGeometry(x, y, width, height)
        self._sync_split_to_geometry()
        self._position_toolbar()
        self._update_toolbar_status()

    def _position_toolbar(self) -> None:
        if self.toolbar is None or self._repositioning_toolbar:
            return
        self._repositioning_toolbar = True
        try:
            if self.toolbar.position_near(self):
                return
            self._reserve_toolbar_lane()
            self.toolbar.position_near(self)
        finally:
            self._repositioning_toolbar = False

    def _reserve_toolbar_lane(self) -> None:
        """Shrink/move the selector only when a toolbar-free lane is impossible."""
        screen = self._screen_for_rect(self.frameGeometry())
        if screen is None:
            return
        available = screen.availableGeometry()
        self.toolbar.adjustSize()
        lane_height = min(available.height() // 3, max(96, self.toolbar.sizeHint().height() + 14))
        capture_bounds = QRect(
            available.left(),
            available.top() + lane_height,
            available.width(),
            max(0, available.height() - lane_height),
        )
        if capture_bounds.height() < MIN_SELECTION_HEIGHT:
            return
        current = self.frameGeometry()
        if capture_bounds.contains(current):
            return
        fitted = fit_rect_to_screen(current, capture_bounds)
        self.setGeometry(fitted)

    def showEvent(self, event) -> None:  # noqa: N802
        self.toolbar.show()
        self.toolbar.raise_()
        self._position_toolbar()
        super().showEvent(event)

    def hideEvent(self, event) -> None:  # noqa: N802
        self.toolbar.hide()
        super().hideEvent(event)

    def moveEvent(self, event) -> None:  # noqa: N802
        self._position_toolbar()
        self._update_toolbar_status()
        super().moveEvent(event)

    def resizeEvent(self, event) -> None:  # noqa: N802
        self._sync_split_to_geometry()
        self._position_toolbar()
        self._update_toolbar_status()
        super().resizeEvent(event)

    def _sync_split_to_geometry(self) -> None:
        if self._use_fixed_region:
            self._split_y = calculate_fixed_height(self.height(), self._fixed_region_ratio)
            self._last_split_y = self._split_y
        else:
            self._split_y = 0
        self.update()

    def _selection_global_rect(self) -> QRect:
        return QRect(self.geometry())

    def _screen_crossing(self, rect: QRect) -> bool:
        screen = self._screen_for_rect(rect)
        return bool(screen is not None and not screen.geometry().contains(rect))

    def _update_toolbar_status(self) -> None:
        if self.toolbar is None:
            return
        rect = self._selection_global_rect()
        screen = self._screen_for_rect(rect)
        screen_name = screen.name() if screen is not None else "모니터"
        fixed = self._split_y if self._use_fixed_region else 0
        scroll = max(0, rect.height() - fixed)
        crossing = " · 경계 걸침(시작 시 자동 맞춤)" if self._screen_crossing(rect) else ""
        mode = "대상 조작 중" if self._passthrough else "영역 편집 중"
        self.toolbar.set_status(
            f"{screen_name} · {rect.width()}×{rect.height()} · 고정 {fixed}px / 스크롤 {scroll}px · {mode}{crossing}"
        )

__all__ = ["ScrollSelectorLifecycleMixin"]
