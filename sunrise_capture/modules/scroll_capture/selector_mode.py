from __future__ import annotations

import ctypes
import os

from .geometry import MIN_FIXED_HEIGHT, MIN_SCROLL_HEIGHT, calculate_fixed_height, clamp_fixed_ratio, fit_rect_to_screen
from .models import CaptureRegion
from .qt_compat import QGuiApplication, QMessageBox, QRect, QTimer, Qt


class ScrollSelectorModeMixin:
    def _set_passthrough(self, enabled: bool) -> None:
        enabled = bool(enabled)
        if self._passthrough == enabled:
            return
        self._passthrough = enabled
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, enabled)
        # WindowTransparentForInput provides OS-level click-through on Qt 6;
        # WA_TransparentForMouseEvents remains the portable fallback.
        try:
            was_visible = self.isVisible()
            geometry = QRect(self.geometry())
            self.setWindowFlag(Qt.WindowType.WindowTransparentForInput, enabled)
            self.setGeometry(geometry)
            if was_visible:
                self.show()
        except (AttributeError, RuntimeError):
            pass
        self.toolbar.set_passthrough(enabled)
        self.toolbar.raise_()
        self._position_toolbar()
        self._update_toolbar_status()
        self.update()
        QTimer.singleShot(0, self._apply_native_input_passthrough)

    def _apply_native_input_passthrough(self) -> None:
        """Mirror Qt click-through state into the Windows extended style."""
        if os.name != "nt":
            return
        try:
            from ctypes import wintypes

            hwnd = wintypes.HWND(int(self.winId()))
            user32 = ctypes.windll.user32
            # Declare pointer-sized Windows signatures explicitly.  Without
            # these prototypes ctypes assumes 32-bit ``int`` arguments and can
            # truncate a 64-bit HWND, leaving Qt click-through apparently set
            # while the native selector still intercepts fixed-header buttons.
            user32.GetWindowLongW.argtypes = [wintypes.HWND, ctypes.c_int]
            user32.GetWindowLongW.restype = ctypes.c_long
            user32.SetWindowLongW.argtypes = [
                wintypes.HWND,
                ctypes.c_int,
                ctypes.c_long,
            ]
            user32.SetWindowLongW.restype = ctypes.c_long
            user32.SetWindowPos.argtypes = [
                wintypes.HWND,
                wintypes.HWND,
                ctypes.c_int,
                ctypes.c_int,
                ctypes.c_int,
                ctypes.c_int,
                wintypes.UINT,
            ]
            user32.SetWindowPos.restype = wintypes.BOOL

            gwl_exstyle = -20
            ws_ex_transparent = 0x00000020
            ws_ex_noactivate = 0x08000000
            swp_nosize = 0x0001
            swp_nomove = 0x0002
            swp_nozorder = 0x0004
            swp_noactivate = 0x0010
            swp_framechanged = 0x0020
            style = int(user32.GetWindowLongW(hwnd, gwl_exstyle))
            mask = ws_ex_transparent | ws_ex_noactivate
            if self._passthrough:
                style |= mask
            else:
                style &= ~mask
            user32.SetWindowLongW(hwnd, gwl_exstyle, ctypes.c_long(style))
            user32.SetWindowPos(
                hwnd,
                wintypes.HWND(0),
                0,
                0,
                0,
                0,
                swp_nosize | swp_nomove | swp_nozorder | swp_noactivate | swp_framechanged,
            )
        except Exception:
            pass

    def _set_fixed_enabled(self, enabled: bool) -> None:
        self._use_fixed_region = bool(enabled)
        if self._use_fixed_region:
            self._split_y = calculate_fixed_height(self.height(), self._fixed_region_ratio)
            self._last_split_y = self._split_y
        else:
            if self._split_y > 0:
                self._last_split_y = self._split_y
                self._fixed_region_ratio = self._current_fixed_ratio()
            self._split_y = 0
        self.toolbar.set_fixed_enabled(self._use_fixed_region)
        self._update_toolbar_status()
        self.update()

    def _adjust_fixed_height(self, delta: int) -> None:
        if not self._use_fixed_region:
            self._set_fixed_enabled(True)
        maximum = max(MIN_FIXED_HEIGHT, self.height() - MIN_SCROLL_HEIGHT)
        current = self._split_y or calculate_fixed_height(self.height(), self._fixed_region_ratio)
        self._split_y = max(MIN_FIXED_HEIGHT, min(maximum, current + int(delta)))
        self._last_split_y = self._split_y
        self._fixed_region_ratio = self._current_fixed_ratio()
        self._update_toolbar_status()
        self.update()

    def _set_split_from_local_y(self, local_y: int) -> None:
        maximum = max(MIN_FIXED_HEIGHT, self.height() - MIN_SCROLL_HEIGHT)
        self._split_y = max(MIN_FIXED_HEIGHT, min(maximum, int(local_y)))
        self._last_split_y = self._split_y
        self._fixed_region_ratio = self._current_fixed_ratio()
        self._update_toolbar_status()
        self.update()

    def _current_fixed_ratio(self) -> float:
        if self.height() <= 0 or self._split_y <= 0:
            return self._fixed_region_ratio
        return clamp_fixed_ratio(self._split_y / self.height())

    def _confirm(self) -> None:
        if self._accepted:
            return
        selection = self._selection_global_rect()
        screen = self._screen_for_rect(selection)
        if screen is None:
            QMessageBox.warning(self.toolbar, "스크롤 캡처", "사용 가능한 모니터를 찾지 못했습니다.")
            return

        fitted = fit_rect_to_screen(selection, screen.geometry())
        if fitted != selection:
            self.setGeometry(fitted)
            selection = self._selection_global_rect()
            self._update_toolbar_status()

        screens = list(QGuiApplication.screens())
        screen_index = max(0, screens.index(screen)) if screen in screens else 0
        geometry = screen.geometry()
        fixed_height = self._split_y if self._use_fixed_region else 0
        region = CaptureRegion(
            x=selection.x(),
            y=selection.y(),
            width=selection.width(),
            height=selection.height(),
            fixed_height=fixed_height,
            screen_index=screen_index,
            screen_x=geometry.x(),
            screen_y=geometry.y(),
            screen_width=geometry.width(),
            screen_height=geometry.height(),
            screen_name=screen.name(),
            device_pixel_ratio=float(screen.devicePixelRatio()),
        )
        try:
            region.validate()
        except ValueError as exc:
            QMessageBox.warning(self.toolbar, "스크롤 캡처", str(exc))
            return

        self._accepted = True
        self.preferences_changed.emit(
            self._use_fixed_region,
            self._current_fixed_ratio(),
        )
        self._set_passthrough(False)
        self.toolbar.hide()
        self.hide()
        self.accepted.emit(region)

    def closeEvent(self, event) -> None:  # noqa: N802
        self._set_passthrough(False)
        if self.toolbar is not None:
            try:
                self.toolbar.hide()
                self.toolbar.deleteLater()
            except Exception:
                pass
        if not self._accepted and not self._cancel_emitted:
            self._cancel_emitted = True
            self.canceled.emit()
        event.accept()

__all__ = ["ScrollSelectorModeMixin"]
