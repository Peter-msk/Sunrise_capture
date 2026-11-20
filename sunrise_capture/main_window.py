from __future__ import annotations

from .main_window_base import MainWindowBase
from .main_window_capture import MainWindowCaptureMixin
from .main_window_misc import MainWindowMiscMixin
from .main_window_multi import MainWindowMultiMixin
from .main_window_ui import MainWindowUiMixin
from .main_window_update import MainWindowUpdateMixin

class MainWindow(
    MainWindowBase,
    MainWindowUiMixin,
    MainWindowCaptureMixin,
    MainWindowMultiMixin,
    MainWindowUpdateMixin,
    MainWindowMiscMixin,
):
    pass


__all__ = [name for name in globals() if not (name.startswith('__') and name.endswith('__'))]
