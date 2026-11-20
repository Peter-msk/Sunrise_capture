from __future__ import annotations

"""Static runtime call/binding contract for the Sunrise Capture source tree.

This gate targets Python errors that syntax/import checks cannot catch, notably a
method defined inside a class without ``self``/``cls``/``@staticmethod`` and
then invoked through an instance.  It intentionally stays standard-library only
so it can run before PySide6/runtime feature imports.
"""

import argparse
import ast
from pathlib import Path


def _decorator_names(node: ast.FunctionDef | ast.AsyncFunctionDef) -> set[str]:
    names: set[str] = set()
    for decorator in node.decorator_list:
        target = decorator.func if isinstance(decorator, ast.Call) else decorator
        if isinstance(target, ast.Name):
            names.add(target.id)
        elif isinstance(target, ast.Attribute):
            names.add(target.attr)
    return names


def _positional_parameters(node: ast.FunctionDef | ast.AsyncFunctionDef) -> list[ast.arg]:
    return [*node.args.posonlyargs, *node.args.args]


def _method_table(class_node: ast.ClassDef):
    table = {}
    for child in class_node.body:
        if not isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef)):
            continue
        decorators = _decorator_names(child)
        positional = _positional_parameters(child)
        first = positional[0].arg if positional else None
        kind = "staticmethod" if "staticmethod" in decorators else "classmethod" if "classmethod" in decorators else "instance"
        table[child.name] = (child, kind, first)
    return table


def _call_bounds(node: ast.FunctionDef | ast.AsyncFunctionDef, kind: str) -> tuple[int, int | None, set[str]]:
    positional = _positional_parameters(node)
    if kind in {"instance", "classmethod"} and positional:
        positional = positional[1:]
    default_count = len(node.args.defaults)
    required_positional = max(0, len(positional) - default_count)
    max_positional = None if node.args.vararg is not None else len(positional)
    keyword_names = {arg.arg for arg in positional}
    keyword_names.update(arg.arg for arg in node.args.kwonlyargs)
    return required_positional, max_positional, keyword_names


def collect_runtime_call_errors(project_root: Path) -> list[str]:
    runtime_root = project_root / "sunrise_capture"
    errors: list[str] = []
    for path in sorted(runtime_root.rglob("*.py")):
        rel = path.relative_to(project_root).as_posix()
        try:
            tree = ast.parse(path.read_text(encoding="utf-8-sig"), filename=str(path))
        except (OSError, SyntaxError) as exc:
            errors.append(f"{rel}: parse failed: {exc}")
            continue
        for class_node in [node for node in ast.walk(tree) if isinstance(node, ast.ClassDef)]:
            methods = _method_table(class_node)
            for method_name, (method, kind, first) in methods.items():
                if kind == "instance" and first != "self":
                    errors.append(
                        f"{rel}:{method.lineno}: {class_node.name}.{method_name} is instance-bound but first parameter is {first!r}; add self or @staticmethod"
                    )
                elif kind == "classmethod" and first != "cls":
                    errors.append(
                        f"{rel}:{method.lineno}: {class_node.name}.{method_name} is @classmethod but first parameter is {first!r}"
                    )
            # For calls whose target is defined in the same class, verify the
            # number of explicit positional args and obvious keyword names.
            for caller_name, (caller, _caller_kind, _caller_first) in methods.items():
                for call in ast.walk(caller):
                    if not isinstance(call, ast.Call) or not isinstance(call.func, ast.Attribute):
                        continue
                    owner = call.func.value
                    if not isinstance(owner, ast.Name) or owner.id not in {"self", "cls"}:
                        continue
                    target_name = call.func.attr
                    if target_name not in methods:
                        continue
                    target, target_kind, _ = methods[target_name]
                    required, maximum, keywords = _call_bounds(target, target_kind)
                    given = len(call.args)
                    if given < required or (maximum is not None and given > maximum):
                        errors.append(
                            f"{rel}:{call.lineno}: {class_node.name}.{caller_name} calls {owner.id}.{target_name} with {given} positional args; expected {required}..{maximum if maximum is not None else '*'}"
                        )
                    for kw in call.keywords:
                        if kw.arg is not None and kw.arg not in keywords and target.args.kwarg is None:
                            errors.append(
                                f"{rel}:{call.lineno}: {class_node.name}.{caller_name} calls {owner.id}.{target_name} with unknown keyword {kw.arg!r}"
                            )
    return errors


def run(project_root: Path) -> int:
    errors = collect_runtime_call_errors(project_root.resolve())
    if errors:
        print(f"RUNTIME_CALL_CONTRACT_FAIL: {len(errors)} issue(s)")
        for error in errors:
            print(f"  - {error}")
        return 1
    print("RUNTIME_CALL_CONTRACT_OK")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description="Validate Python class method binding/call contracts")
    parser.add_argument("--root", default=str(Path(__file__).resolve().parents[3]))
    args = parser.parse_args()
    return run(Path(args.root))


if __name__ == "__main__":
    raise SystemExit(main())
