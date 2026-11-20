from __future__ import annotations

import ctypes
import os

from PySide6.QtCore import QEvent, QObject, QTimer, Qt
from PySide6.QtWidgets import QApplication, QDialog, QMessageBox, QWidget

from ..._shared import user32
from ..core.app_resources import app_icon
from ..core.logging_service import log_error

class TopmostMessageBoxEventFilter(QObject):
    """Make every Sunrise Capture QMessageBox visible and mouse-clickable.

    Capture selectors and overlays are top-level ``Qt.Tool`` windows that may
    retain a mouse/keyboard grab or remain in the topmost window group.  Merely
    adding ``WindowStaysOnTopHint`` after a message box is already visible can
    recreate the native window and, on some Windows systems, make the alert
    disappear.  This filter therefore configures each message box *before*
    display, releases input ownership, temporarily makes competing topmost
    surfaces mouse-transparent, and then repeatedly promotes the alert without
    calling ``show()`` a second time.
    """

    _SUSPEND_COUNT_PROPERTY = "sunrise_modal_suspend_count"
    _ORIGINAL_TRANSPARENT_PROPERTY = "sunrise_modal_original_mouse_transparent"

    def __init__(self, parent=None):
        super().__init__(parent)
        self._dialog_suspended_widgets = {}

    def eventFilter(self, watched, event):
        try:
            is_click_safe_popup = isinstance(watched, QMessageBox) or bool(
                isinstance(watched, QDialog) and watched.property("sunrise_click_safe_popup")
            )
            if not is_click_safe_popup:
                return False

            event_type = event.type()
            if event_type == QEvent.Polish:
                self._configure_before_show(watched)
            elif event_type == QEvent.Show:
                self._configure_before_show(watched)
                self._suspend_competing_surfaces(watched)
                for delay_ms in (0, 80, 220, 600):
                    QTimer.singleShot(delay_ms, lambda box=watched: self._promote(box))
            elif event_type in (QEvent.Hide, QEvent.Close):
                self._restore_competing_surfaces(watched)
        except Exception as exc:
            log_error(f"topmost message-box filter failed: {exc}")
        return False

    @staticmethod
    def _configure_before_show(box):
        """Apply modal/topmost flags before the native message window appears."""
        try:
            if bool(box.property("sunrise_topmost_configured")):
                return

            parent = box.parentWidget()
            parent_is_hidden = bool(parent is not None and not parent.isVisible())
            parent_is_overlay = bool(
                parent is not None
                and (parent.windowFlags() & Qt.WindowStaysOnTopHint)
            )
            if parent_is_hidden or parent_is_overlay:
                # A child dialog can be hidden together with a selector or a
                # tray-resident main window.  Detach it so it owns a native
                # top-level window and remains independently clickable.
                box.setParent(None)

            box.setProperty("sunrise_topmost_configured", True)
            box.setWindowFlag(Qt.WindowStaysOnTopHint, True)
            if isinstance(box, QMessageBox):
                box.setWindowModality(Qt.ApplicationModal)
            try:
                box.setWindowIcon(app_icon())
            except Exception:
                pass
        except RuntimeError:
            pass
        except Exception as exc:
            log_error(f"message-box pre-show configuration failed: {exc}")

    def _suspend_competing_surfaces(self, box):
        """Release grabs and prevent selection overlays from stealing clicks."""
        key = id(box)
        if key in self._dialog_suspended_widgets:
            return

        suspended = []
        try:
            mouse_grabber = QWidget.mouseGrabber()
            if mouse_grabber is not None and mouse_grabber is not box:
                try:
                    mouse_grabber.releaseMouse()
                except Exception:
                    pass
            keyboard_grabber = QWidget.keyboardGrabber()
            if keyboard_grabber is not None and keyboard_grabber is not box:
                try:
                    keyboard_grabber.releaseKeyboard()
                except Exception:
                    pass
        except Exception as exc:
            log_error(f"global popup grab release failed: {exc}")

        app = QApplication.instance()
        if app is None:
            self._dialog_suspended_widgets[key] = suspended
            return

        for widget in list(app.topLevelWidgets()):
            try:
                if widget is box or isinstance(widget, QMessageBox) or not widget.isVisible():
                    continue

                flags = widget.windowFlags()
                class_name = type(widget).__name__.lower()
                object_name = str(widget.objectName() or "").lower()
                looks_like_capture_surface = any(token in class_name or token in object_name for token in (
                    "overlay", "selector", "recordingcontrol", "quickaction", "floatingcapture",
                ))
                if not looks_like_capture_surface and not bool(flags & Qt.WindowStaysOnTopHint):
                    continue

                try:
                    widget.releaseMouse()
                except Exception:
                    pass
                try:
                    widget.releaseKeyboard()
                except Exception:
                    pass

                count = int(widget.property(self._SUSPEND_COUNT_PROPERTY) or 0)
                if count <= 0:
                    widget.setProperty(
                        self._ORIGINAL_TRANSPARENT_PROPERTY,
                        bool(widget.testAttribute(Qt.WA_TransparentForMouseEvents)),
                    )
                widget.setProperty(self._SUSPEND_COUNT_PROPERTY, count + 1)
                widget.setAttribute(Qt.WA_TransparentForMouseEvents, True)
                try:
                    widget.lower()
                except Exception:
                    pass
                suspended.append(widget)
            except RuntimeError:
                continue
            except Exception as exc:
                log_error(f"popup surface suspension failed: {exc}")

        self._dialog_suspended_widgets[key] = suspended

    def _restore_competing_surfaces(self, box):
        suspended = self._dialog_suspended_widgets.pop(id(box), [])
        for widget in suspended:
            try:
                count = max(0, int(widget.property(self._SUSPEND_COUNT_PROPERTY) or 1) - 1)
                widget.setProperty(self._SUSPEND_COUNT_PROPERTY, count)
                if count == 0:
                    original = bool(widget.property(self._ORIGINAL_TRANSPARENT_PROPERTY))
                    widget.setAttribute(Qt.WA_TransparentForMouseEvents, original)
                    widget.setProperty(self._ORIGINAL_TRANSPARENT_PROPERTY, None)
            except RuntimeError:
                continue
            except Exception as exc:
                log_error(f"popup surface restore failed: {exc}")

    @staticmethod
    def _promote(box):
        """Raise an already-visible alert without recreating its native window."""
        try:
            if not box.isVisible():
                return
            box.raise_()
            box.activateWindow()
            default_button = box.defaultButton() if isinstance(box, QMessageBox) else None
            if default_button is not None:
                default_button.setFocus(Qt.OtherFocusReason)

            if os.name == "nt":
                try:
                    hwnd = ctypes.wintypes.HWND(int(box.winId()))
                    hwnd_topmost = ctypes.wintypes.HWND(-1)
                    # HWND_TOPMOST=-1, SWP_NOSIZE|SWP_NOMOVE|SWP_SHOWWINDOW
                    user32.SetWindowPos(hwnd, hwnd_topmost, 0, 0, 0, 0, 0x0001 | 0x0002 | 0x0040)
                    user32.BringWindowToTop(hwnd)
                    user32.SetForegroundWindow(hwnd)
                except Exception:
                    pass
        except RuntimeError:
            # The static convenience call may already have destroyed the box.
            pass
        except Exception as exc:
            log_error(f"topmost message-box promotion failed: {exc}")

def install_topmost_message_box_filter(app: QApplication):
    """Install and retain the global click-safe QMessageBox policy once per app."""
    existing = getattr(app, "_sunrise_topmost_message_filter", None)
    if existing is not None:
        return existing
    event_filter = TopmostMessageBoxEventFilter(app)
    app.installEventFilter(event_filter)
    app._sunrise_topmost_message_filter = event_filter
    return event_filter

__all__ = ["TopmostMessageBoxEventFilter", "install_topmost_message_box_filter"]
