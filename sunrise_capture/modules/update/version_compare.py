from __future__ import annotations

import re
from typing import Tuple

def version_tuple(version_text: str) -> Tuple[int, ...]:
    found = re.findall(r"\d+", str(version_text or ""))
    values = [int(v) for v in found[:4]]
    while len(values) < 3:
        values.append(0)
    return tuple(values)

def version_display_text(version_text: str) -> str:
    values = list(version_tuple(version_text))
    while len(values) < 3:
        values.append(0)
    return ".".join(str(v) for v in values[:3])

def is_newer_version(latest: str, current: str) -> bool:
    return version_tuple(latest) > version_tuple(current)
