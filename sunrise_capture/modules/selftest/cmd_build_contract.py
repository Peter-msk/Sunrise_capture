from __future__ import annotations

import argparse
import re
from pathlib import Path

_FORBIDDEN_ACTIVE = re.compile(r"(?i)(?:powershell\.exe|pwsh\.exe|\.ps1\b)")


def validate_cmd_build_contract(root: Path | str) -> list[str]:
    root = Path(root).resolve()
    errors: list[str] = []
    active_text_files = [
        root / "BUILD.cmd",
        root / "build_scripts" / "build_pipeline.py",
        root / "scripts" / "RUN_WINDOWS_VALIDATION.cmd",
        root / "tools" / "windows_release_validation.py",
        root / "tools" / "build_launcher" / "launcher.c",
    ]
    for path in active_text_files:
        if not path.is_file():
            errors.append(f"missing active build file: {path.relative_to(root)}")
            continue
        text = path.read_text(encoding="utf-8-sig", errors="replace")
        for line_no, line in enumerate(text.splitlines(), 1):
            if _FORBIDDEN_ACTIVE.search(line):
                errors.append(f"forbidden shell/script reference: {path.relative_to(root)}:{line_no}: {line.strip()}")
    ps1 = [p.relative_to(root).as_posix() for p in root.rglob("*.ps1") if p.is_file()]
    if ps1:
        errors.append("distributed PS1 files are forbidden: " + ", ".join(ps1[:20]))
    launcher = root / "SunriseCapture_Build.exe"
    if not launcher.is_file():
        errors.append("SunriseCapture_Build.exe is missing")
    else:
        data = launcher.read_bytes()
        if not data.startswith(b"MZ") or b"PE\x00\x00" not in data[:1024]:
            errors.append("SunriseCapture_Build.exe is not a valid PE launcher")
        for required in ("cmd.exe", "\\BUILD.cmd", "/k call \""):
            if required.encode("utf-16le") not in data:
                errors.append(f"launcher binary missing UTF-16 token: {required}")
        for forbidden in ("powershell.exe", "BUILD_INSTALLER.ps1", "-ExecutionPolicy"):
            if forbidden.encode("utf-16le") in data:
                errors.append(f"launcher binary contains forbidden token: {forbidden}")
    return errors


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", default=str(Path(__file__).resolve().parents[3]))
    args = parser.parse_args()
    errors = validate_cmd_build_contract(args.root)
    if errors:
        for error in errors:
            print(f"CMD_BUILD_CONTRACT_FAIL: {error}")
        return 1
    print("CMD_BUILD_CONTRACT_OK")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
