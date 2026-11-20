from __future__ import annotations

"""Qt environment bootstrap executed before any PySide6 import.

Qt reads these variables while ``QGuiApplication`` is constructed.  Keeping the
configuration in a dependency-free module prevents late Qt policy changes after
a validation path has already initialized Qt.  Qt 6 already defaults the scale
factor rounding policy to PassThrough, so this module intentionally does not
override ``QT_SCALE_FACTOR_ROUNDING_POLICY``.
"""

import os

_CONFIGURED = False

QT_ENV_DEFAULTS = {
    "QT_ENABLE_HIGHDPI_SCALING": "0",
    "QT_AUTO_SCREEN_SCALE_FACTOR": "0",
    "QT_SCALE_FACTOR": "1",
}


def configure_qt_environment() -> dict[str, str]:
    """Set Qt environment once, before PySide6/QGuiApplication initialization."""
    global _CONFIGURED
    if not _CONFIGURED and os.name == "nt":
        for name, value in QT_ENV_DEFAULTS.items():
            os.environ.setdefault(name, value)
    _CONFIGURED = True
    return {name: str(os.environ.get(name, "")) for name in QT_ENV_DEFAULTS}


__all__ = ["QT_ENV_DEFAULTS", "configure_qt_environment"]
