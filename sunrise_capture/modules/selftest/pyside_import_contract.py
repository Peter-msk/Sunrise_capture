from __future__ import annotations

import argparse
import ast
import importlib
import json
from dataclasses import dataclass, asdict
from pathlib import Path
from typing import Iterable

_QT_MODULES = ("PySide6.QtCore", "PySide6.QtGui", "PySide6.QtWidgets")

# Canonical ownership for every PySide6 symbol imported by the Sunrise Capture
# source tree.  This catches mistakes that py_compile/AST cannot detect, such as
# importing QGuiApplication from QtWidgets instead of QtGui.
_CANONICAL_SYMBOL_MODULE: dict[str, str] = {}
for _module, _symbols in {
    "PySide6.QtCore": {
        "QEvent", "QObject", "QPoint", "QPointF", "QRect", "QRectF", "QSize",
        "QThread", "QTimer", "QUrl", "Qt", "Signal",
    },
    "PySide6.QtGui": {
        "QAction", "QBrush", "QColor", "QCursor", "QDesktopServices", "QFont",
        "QGuiApplication", "QIcon", "QImage", "QKeyEvent", "QKeySequence", "QFontMetrics",
        "QMouseEvent", "QPainter", "QPainterPath", "QPen", "QPixmap",
        "QPolygonF", "QShortcut",
    },
    "PySide6.QtWidgets": {
        "QApplication", "QCheckBox", "QColorDialog", "QComboBox", "QDialog",
        "QDialogButtonBox", "QFileDialog", "QFormLayout", "QFrame", "QGridLayout",
        "QGroupBox", "QHBoxLayout", "QInputDialog", "QKeySequenceEdit", "QLabel",
        "QLineEdit", "QListWidget", "QListWidgetItem", "QMainWindow", "QMenu",
        "QMessageBox", "QProgressBar", "QProgressDialog", "QPushButton", "QScrollArea",
        "QSizePolicy", "QSlider", "QSpinBox", "QStackedWidget", "QSystemTrayIcon", "QTabWidget",
        "QTextEdit", "QToolBar", "QVBoxLayout", "QWidget",
    },
}.items():
    for _symbol in _symbols:
        _CANONICAL_SYMBOL_MODULE[_symbol] = _module


@dataclass(frozen=True)
class QtImportRecord:
    path: str
    line: int
    module: str
    symbol: str


@dataclass(frozen=True)
class QtImportViolation:
    path: str
    line: int
    module: str
    symbol: str
    reason: str


def _candidate_files(root: Path) -> Iterable[Path]:
    for relative in ("main.py", "updater_main.py"):
        path = root / relative
        if path.is_file():
            yield path
    for directory in (root / "sunrise_capture", root / "tests"):
        if directory.is_dir():
            yield from sorted(directory.rglob("*.py"))


def collect_qt_imports(root: Path) -> list[QtImportRecord]:
    root = root.resolve()
    records: list[QtImportRecord] = []
    for path in _candidate_files(root):
        tree = ast.parse(path.read_text(encoding="utf-8-sig"), filename=str(path))
        for node in ast.walk(tree):
            if not isinstance(node, ast.ImportFrom) or node.module not in _QT_MODULES:
                continue
            for alias in node.names:
                records.append(
                    QtImportRecord(
                        path=str(path.relative_to(root)).replace("\\", "/"),
                        line=int(node.lineno),
                        module=str(node.module),
                        symbol=str(alias.name),
                    )
                )
    return records


def validate_qt_imports(root: Path, *, runtime_check: bool = False) -> list[QtImportViolation]:
    records = collect_qt_imports(root)
    violations: list[QtImportViolation] = []

    for record in records:
        expected = _CANONICAL_SYMBOL_MODULE.get(record.symbol)
        if expected is None:
            violations.append(
                QtImportViolation(
                    **asdict(record),
                    reason="symbol is not registered in the canonical Qt ownership map",
                )
            )
        elif expected != record.module:
            violations.append(
                QtImportViolation(
                    **asdict(record),
                    reason=f"canonical module is {expected}",
                )
            )

    if runtime_check:
        modules: dict[str, object] = {}
        for module_name in _QT_MODULES:
            try:
                modules[module_name] = importlib.import_module(module_name)
            except Exception as exc:
                violations.append(
                    QtImportViolation(
                        path="<runtime>",
                        line=0,
                        module=module_name,
                        symbol="*",
                        reason=f"module import failed: {type(exc).__name__}: {exc}",
                    )
                )
        for record in records:
            module = modules.get(record.module)
            if module is not None and not hasattr(module, record.symbol):
                violations.append(
                    QtImportViolation(
                        **asdict(record),
                        reason="symbol is not exported by the installed PySide6 module",
                    )
                )

    # Stable deduplication keeps logs readable when a static and runtime check
    # report the same declaration.
    unique: dict[tuple[str, int, str, str, str], QtImportViolation] = {}
    for item in violations:
        unique[(item.path, item.line, item.module, item.symbol, item.reason)] = item
    return list(unique.values())


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Validate PySide6 import ownership.")
    parser.add_argument("--root", default=".", help="Project root")
    parser.add_argument("--runtime", action="store_true", help="Check installed PySide6 exports")
    parser.add_argument("--json", action="store_true", help="Print JSON")
    args = parser.parse_args(argv)

    root = Path(args.root).resolve()
    records = collect_qt_imports(root)
    violations = validate_qt_imports(root, runtime_check=bool(args.runtime))
    payload = {
        "root": str(root),
        "runtime_check": bool(args.runtime),
        "import_count": len(records),
        "violations": [asdict(item) for item in violations],
    }
    if args.json:
        print(json.dumps(payload, ensure_ascii=False, indent=2))
    elif violations:
        print(f"PYSIDE_IMPORT_CONTRACT_FAIL: {len(violations)} violation(s)")
        for item in violations:
            print(
                f"  {item.path}:{item.line}: from {item.module} import "
                f"{item.symbol} -> {item.reason}"
            )
    else:
        print(f"PYSIDE_IMPORT_CONTRACT_OK: {len(records)} imports checked")
    return 1 if violations else 0


if __name__ == "__main__":
    raise SystemExit(main())


__all__ = [
    "QtImportRecord",
    "QtImportViolation",
    "collect_qt_imports",
    "validate_qt_imports",
]
