from __future__ import annotations

"""Canonical runtime-layer inventory for Sunrise Capture.

This module is the single source of truth for the current modular architecture.
Runtime/self-test validators consume these names directly instead of duplicating
per-package manifest constants that can become stale after refactoring.
"""

from ..version import APP_VERSION

ARCHITECTURE_VERSION = APP_VERSION
LAYER_NAMES = (
    "core",
    "ui",
    "capture",
    "editor",
    "recording",
    "scroll_capture",
    "storage",
    "update",
    "security",
    "platform_windows",
    "selftest",
)

# Lightweight package imports used by the application source self-test.  The
# heavier editor/recording/scroll implementations are validated through their
# own runtime contracts and must not be eagerly imported just to inspect the
# architecture inventory.
SELFTEST_IMPORT_LAYERS = (
    "core",
    "ui",
    "capture",
    "storage",
    "update",
    "security",
    "platform_windows",
    "selftest",
)


def qualified_layer_module(layer_name: str) -> str:
    name = str(layer_name).strip()
    if name not in LAYER_NAMES:
        raise ValueError(f"unknown Sunrise Capture layer: {layer_name!r}")
    return f"sunrise_capture.modules.{name}"


__all__ = [
    "ARCHITECTURE_VERSION",
    "LAYER_NAMES",
    "SELFTEST_IMPORT_LAYERS",
    "qualified_layer_module",
]
