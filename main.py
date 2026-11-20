from __future__ import annotations

# Configure Qt before importing any module that owns PySide6 symbols.
from sunrise_capture.qt_bootstrap import configure_qt_environment

configure_qt_environment()

from sunrise_capture.runtime import main


if __name__ == "__main__":
    main()
