from __future__ import annotations

import os
import sys
from pathlib import Path
from typing import List


def resource_candidates(relative_path: str) -> List[Path]:
    """Return canonical resource candidates for source and packaged runtimes."""
    relative = Path(relative_path)
    candidates: List[Path] = []

    meipass = getattr(sys, "_MEIPASS", None)
    if meipass:
        candidates.append(Path(meipass) / relative)

    if getattr(sys, "frozen", False):
        candidates.append(Path(sys.executable).resolve().parent / relative)

    try:
        module_file = Path(__file__).resolve()
        package_root = module_file.parents[2]   # .../sunrise_capture
        project_root = package_root.parent      # source root / extraction root
        candidates.append(project_root / relative)
        candidates.append(package_root / relative)
    except (IndexError, OSError, RuntimeError):
        pass

    unique: List[Path] = []
    seen = set()
    for candidate in candidates:
        try:
            key = os.path.normcase(os.path.abspath(str(candidate)))
        except Exception:
            key = str(candidate)
        if key in seen:
            continue
        seen.add(key)
        unique.append(candidate)
    return unique


def resource_path(relative_path: str) -> Path:
    candidates = resource_candidates(relative_path)
    for candidate in candidates:
        if candidate.exists():
            return candidate
    if candidates:
        return candidates[0]
    return Path(relative_path)


__all__ = ["resource_candidates", "resource_path"]
