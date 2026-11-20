from __future__ import annotations

"""Self-test layer.

The package initializer intentionally avoids importing Qt-dependent runtime
checks.  Source-only validators must remain importable before PySide6 is
installed and before QApplication exists.
"""

__all__ = [
    "ArchitectureCheckResult",
    "REQUIRED_LAYER_MODULES",
    "run_architecture_selftest",
]


def __getattr__(name: str):
    if name in __all__:
        from .runtime_checks import (
            ArchitectureCheckResult,
            REQUIRED_LAYER_MODULES,
            run_architecture_selftest,
        )

        values = {
            "ArchitectureCheckResult": ArchitectureCheckResult,
            "REQUIRED_LAYER_MODULES": REQUIRED_LAYER_MODULES,
            "run_architecture_selftest": run_architecture_selftest,
        }
        return values[name]
    raise AttributeError(name)
