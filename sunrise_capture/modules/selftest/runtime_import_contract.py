from __future__ import annotations

import argparse
import importlib
import json
import pkgutil
import sys
import traceback
from ...qt_bootstrap import configure_qt_environment

configure_qt_environment()

from dataclasses import asdict, dataclass


@dataclass(frozen=True)
class RuntimeImportFailure:
    module: str
    error_type: str
    message: str
    traceback_text: str


def collect_runtime_module_names() -> list[str]:
    import sunrise_capture

    names = {"sunrise_capture"}
    for module_info in pkgutil.walk_packages(
        sunrise_capture.__path__, prefix="sunrise_capture."
    ):
        names.add(module_info.name)
    return sorted(names)


def import_all_runtime_modules() -> list[RuntimeImportFailure]:
    from PySide6.QtWidgets import QApplication

    app = QApplication.instance()
    owns_app = app is None
    if app is None:
        app = QApplication([sys.argv[0], "--runtime-import-contract"])

    failures: list[RuntimeImportFailure] = []
    try:
        for module_name in collect_runtime_module_names():
            try:
                importlib.import_module(module_name)
            except Exception as exc:
                failures.append(
                    RuntimeImportFailure(
                        module=module_name,
                        error_type=type(exc).__name__,
                        message=str(exc),
                        traceback_text=traceback.format_exc(),
                    )
                )
    finally:
        if owns_app:
            try:
                app.processEvents()
                app.quit()
            except Exception:
                pass
    return failures


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Import every Sunrise Capture runtime module.")
    parser.add_argument("--json", action="store_true", help="Print JSON")
    args = parser.parse_args(argv)

    module_names = collect_runtime_module_names()
    failures = import_all_runtime_modules()
    payload = {
        "module_count": len(module_names),
        "failures": [asdict(item) for item in failures],
    }
    if args.json:
        print(json.dumps(payload, ensure_ascii=False, indent=2))
    elif failures:
        print(f"RUNTIME_IMPORT_CONTRACT_FAIL: {len(failures)} module(s)")
        for item in failures:
            print(f"  {item.module}: {item.error_type}: {item.message}")
            print(item.traceback_text)
    else:
        print(f"RUNTIME_IMPORT_CONTRACT_OK: {len(module_names)} modules imported")
    return 1 if failures else 0


if __name__ == "__main__":
    raise SystemExit(main())


__all__ = [
    "RuntimeImportFailure",
    "collect_runtime_module_names",
    "import_all_runtime_modules",
]
