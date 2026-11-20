from __future__ import annotations

"""Cross-platform source architecture contract for Sunrise Capture.

This module intentionally uses only the Python standard library so Stage.1 can
run it before importing PySide6.  It blocks structural defects that are likely
to break execution: syntax errors, internal import cycles, MainWindow mixin
collisions and broken ``signal.connect(self.x)`` links.  Maintainability signals
such as large modules/functions and duplicate diagnostic exit codes are warnings
so normal feature growth does not become a false build failure.
"""

import argparse
import ast
import json
from collections import defaultdict
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Iterable

from ...version import APP_VERSION
from .. import ARCHITECTURE_VERSION, LAYER_NAMES, SELFTEST_IMPORT_LAYERS

MAX_MODULE_LINES = 1800
MAX_CLASS_LINES = 1200
MAX_FUNCTION_LINES = 600

# Qt base-class methods legitimately connected through ``self`` but not
# declared in the application source itself.
INHERITED_SIGNAL_TARGETS = {
    "accept",
    "reject",
    "close",
    "hide",
    "show",
    "deleteLater",
    "update",
    "raise_",
    "activateWindow",
    "quit",
}

ROOT_ENTRY_POINTS = ("main.py", "updater_main.py")

MAIN_WINDOW_PARTS = (
    "main_window_base.py",
    "main_window_ui.py",
    "main_window_capture.py",
    "main_window_multi.py",
    "main_window_update.py",
    "main_window_misc.py",
)


@dataclass(frozen=True)
class ArchitectureReport:
    file_count: int
    module_count: int
    import_edge_count: int
    signal_connection_count: int
    selftest_exit_code_count: int
    errors: tuple[str, ...]
    warnings: tuple[str, ...]

    @property
    def ok(self) -> bool:
        return not self.errors


def _module_name(root: Path, path: Path) -> str:
    relative = path.relative_to(root).with_suffix("")
    parts = list(relative.parts)
    if parts and parts[-1] == "__init__":
        parts.pop()
    return ".".join(parts)


def _resolve_import(current: str, node: ast.ImportFrom) -> str:
    if node.level <= 0:
        return node.module or ""
    base = current.split(".")[:-1]
    if node.level > 1:
        base = base[: -(node.level - 1)]
    if node.module:
        base.extend(node.module.split("."))
    return ".".join(base)


def _tarjan_cycles(nodes: Iterable[str], edges: dict[str, set[str]]) -> list[list[str]]:
    index = 0
    stack: list[str] = []
    on_stack: set[str] = set()
    indices: dict[str, int] = {}
    low_links: dict[str, int] = {}
    components: list[list[str]] = []

    def visit(node: str) -> None:
        nonlocal index
        indices[node] = low_links[node] = index
        index += 1
        stack.append(node)
        on_stack.add(node)
        for target in edges.get(node, set()):
            if target not in indices:
                visit(target)
                low_links[node] = min(low_links[node], low_links[target])
            elif target in on_stack:
                low_links[node] = min(low_links[node], indices[target])
        if low_links[node] == indices[node]:
            component: list[str] = []
            while True:
                target = stack.pop()
                on_stack.remove(target)
                component.append(target)
                if target == node:
                    break
            components.append(component)

    for node in sorted(nodes):
        if node not in indices:
            visit(node)
    return [sorted(component) for component in components if len(component) > 1]


def _class_methods(tree: ast.Module) -> dict[str, set[str]]:
    result: dict[str, set[str]] = {}
    for node in tree.body:
        if isinstance(node, ast.ClassDef):
            result[node.name] = {
                child.name
                for child in node.body
                if isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef))
            }
    return result


def _run_selftest_returns(tree: ast.Module) -> list[tuple[int, int]]:
    run_node = next(
        (
            node
            for node in tree.body
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
            and node.name == "run_self_test"
        ),
        None,
    )
    if run_node is None:
        return []
    returns: list[tuple[int, int]] = []
    for node in ast.walk(run_node):
        if (
            isinstance(node, ast.Return)
            and isinstance(node.value, ast.Constant)
            and isinstance(node.value.value, int)
        ):
            returns.append((int(node.value.value), int(node.lineno)))
    return returns


def validate_source_architecture(root: Path | str) -> ArchitectureReport:
    root = Path(root).resolve()
    package_root = root / "sunrise_capture"
    errors: list[str] = []
    warnings: list[str] = []
    if not package_root.is_dir():
        return ArchitectureReport(0, 0, 0, 0, 0, ("sunrise_capture package is missing",), ())

    # The source validator and the runtime application self-test consume the
    # same canonical layer inventory.  Do not maintain a second per-package
    # manifest contract: it becomes stale as soon as modules are split.
    if ARCHITECTURE_VERSION != APP_VERSION:
        errors.append(
            f"architecture version mismatch: architecture={ARCHITECTURE_VERSION}, app={APP_VERSION}"
        )
    if len(LAYER_NAMES) != len(set(LAYER_NAMES)):
        errors.append("duplicate names in canonical layer inventory")
    unknown_selftest_layers = sorted(set(SELFTEST_IMPORT_LAYERS) - set(LAYER_NAMES))
    if unknown_selftest_layers:
        errors.append(
            "self-test layer inventory contains unknown layers: "
            + ", ".join(unknown_selftest_layers)
        )
    modules_root = package_root / "modules"
    for layer_name in LAYER_NAMES:
        layer_init = modules_root / layer_name / "__init__.py"
        if not layer_init.is_file():
            errors.append(f"canonical layer package is missing: {layer_name}")

    entry_points = [root / name for name in ROOT_ENTRY_POINTS]
    for entry_point in entry_points:
        if not entry_point.is_file():
            errors.append(f"required Python entry point is missing: {entry_point.name}")
    python_files = sorted(
        [path for path in entry_points if path.is_file()]
        + list(package_root.rglob("*.py"))
    )
    module_by_path = {path: _module_name(root, path) for path in python_files}
    modules = set(module_by_path.values())
    trees: dict[Path, ast.Module] = {}
    all_declared_methods: set[str] = set()
    edges: dict[str, set[str]] = defaultdict(set)
    signal_connections: list[tuple[Path, int, str]] = []

    for path in python_files:
        try:
            text = path.read_text(encoding="utf-8-sig", errors="strict")
            tree = ast.parse(text, filename=str(path))
        except (UnicodeError, SyntaxError) as exc:
            errors.append(f"{path.relative_to(root)}: source parse failed: {exc}")
            continue
        trees[path] = tree
        line_count = len(text.splitlines())
        if line_count > MAX_MODULE_LINES:
            warnings.append(
                f"{path.relative_to(root)}: module is {line_count} lines; recommended limit is {MAX_MODULE_LINES}"
            )
        elif line_count > 1000:
            warnings.append(f"{path.relative_to(root)}: large module ({line_count} lines)")

        current = module_by_path[path]
        for node in ast.walk(tree):
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                all_declared_methods.add(node.name)
                length = int(getattr(node, "end_lineno", node.lineno) - node.lineno + 1)
                if length > MAX_FUNCTION_LINES:
                    warnings.append(
                        f"{path.relative_to(root)}:{node.lineno} function {node.name} is "
                        f"{length} lines; recommended limit is {MAX_FUNCTION_LINES}"
                    )
            elif isinstance(node, ast.ClassDef):
                length = int(getattr(node, "end_lineno", node.lineno) - node.lineno + 1)
                if length > MAX_CLASS_LINES:
                    warnings.append(
                        f"{path.relative_to(root)}:{node.lineno} class {node.name} is "
                        f"{length} lines; recommended limit is {MAX_CLASS_LINES}"
                    )
            elif isinstance(node, ast.Import):
                for alias in node.names:
                    for candidate in modules:
                        if alias.name == candidate or alias.name.startswith(candidate + "."):
                            edges[current].add(candidate)
            elif isinstance(node, ast.ImportFrom):
                target = _resolve_import(current, node)
                import_targets = [target]
                if node.module is None:
                    import_targets.extend(
                        f"{target}.{alias.name}" if target else alias.name
                        for alias in node.names
                    )
                for import_target in import_targets:
                    matches = [
                        candidate
                        for candidate in modules
                        if import_target == candidate
                        or import_target.startswith(candidate + ".")
                    ]
                    if matches:
                        edges[current].add(max(matches, key=len))
            elif (
                isinstance(node, ast.Call)
                and isinstance(node.func, ast.Attribute)
                and node.func.attr == "connect"
                and node.args
            ):
                target = node.args[0]
                if (
                    isinstance(target, ast.Attribute)
                    and isinstance(target.value, ast.Name)
                    and target.value.id == "self"
                ):
                    signal_connections.append((path, int(node.lineno), target.attr))

    for cycle in _tarjan_cycles(modules, edges):
        errors.append("internal import cycle: " + " -> ".join(cycle))
    for module, targets in edges.items():
        if module in targets:
            errors.append(f"self import cycle: {module}")

    for path, line, target in signal_connections:
        if target not in all_declared_methods and target not in INHERITED_SIGNAL_TARGETS:
            errors.append(
                f"{path.relative_to(root)}:{line}: signal target self.{target} is not declared"
            )

    # MainWindow is assembled from mixins.  A duplicate method silently changes
    # MRO behaviour, so fail before a build rather than relying on runtime order.
    mixin_methods: dict[str, set[str]] = {}
    for name in MAIN_WINDOW_PARTS:
        path = package_root / name
        tree = trees.get(path)
        if tree is None:
            errors.append(f"required MainWindow layer is missing or invalid: {name}")
            continue
        class_map = _class_methods(tree)
        if not class_map:
            errors.append(f"{name}: no MainWindow class/mixin found")
            continue
        methods = set().union(*class_map.values())
        mixin_methods[name] = methods
    names = sorted(mixin_methods)
    for index, left in enumerate(names):
        for right in names[index + 1 :]:
            collisions = sorted(mixin_methods[left].intersection(mixin_methods[right]))
            if collisions:
                errors.append(
                    f"MainWindow method collision between {left} and {right}: {', '.join(collisions)}"
                )

    selftest_path = package_root / "modules" / "selftest" / "app_selftest.py"
    selftest_tree = trees.get(selftest_path)
    selftest_returns: list[tuple[int, int]] = []
    if selftest_tree is None:
        errors.append("app_selftest.py is missing or invalid")
    else:
        selftest_returns = _run_selftest_returns(selftest_tree)
        by_code: dict[int, list[int]] = defaultdict(list)
        for code, line in selftest_returns:
            if code != 0:
                by_code[code].append(line)
        for code, lines in sorted(by_code.items()):
            if len(lines) > 1:
                warnings.append(
                    f"app_selftest.py: diagnostic exit code {code} is reused at lines "
                    + ", ".join(str(line) for line in lines)
                )

    return ArchitectureReport(
        file_count=len(python_files),
        module_count=len(modules),
        import_edge_count=sum(len(targets) for targets in edges.values()),
        signal_connection_count=len(signal_connections),
        selftest_exit_code_count=len({code for code, _ in selftest_returns if code != 0}),
        errors=tuple(errors),
        warnings=tuple(warnings),
    )


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", default=str(Path(__file__).resolve().parents[3]))
    parser.add_argument("--json-output", default="")
    args = parser.parse_args()
    report = validate_source_architecture(args.root)
    for warning in report.warnings:
        print(f"SOURCE_ARCH_WARNING: {warning}")
    for error in report.errors:
        print(f"SOURCE_ARCH_FAIL: {error}")
    payload = asdict(report) | {"ok": report.ok}
    if args.json_output:
        output = Path(args.json_output)
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    if not report.ok:
        return 1
    print(
        "SOURCE_ARCHITECTURE_OK: "
        f"files={report.file_count}, modules={report.module_count}, "
        f"edges={report.import_edge_count}, signals={report.signal_connection_count}, "
        f"selftest_codes={report.selftest_exit_code_count}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
