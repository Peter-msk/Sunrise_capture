from __future__ import annotations

"""Stable runtime entrypoint.

The executable intentionally exposes only the application entrypoints so importing
the runtime does not eagerly load GUI, capture, editor, and update implementations.
"""

from .qt_bootstrap import configure_qt_environment

configure_qt_environment()

from .app_entry import main, run_self_test

__all__ = ["main", "run_self_test"]

if __name__ == "__main__":
    main()
