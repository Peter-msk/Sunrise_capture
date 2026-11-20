from __future__ import annotations

import hashlib
import re
from pathlib import Path

def sha256_file(path: str | Path, chunk_size: int = 1024 * 1024) -> str:
    p = Path(path)
    h = hashlib.sha256()
    with p.open("rb") as f:
        while True:
            chunk = f.read(chunk_size)
            if not chunk:
                break
            h.update(chunk)
    return h.hexdigest()

def is_valid_sha256(text: str) -> bool:
    return bool(re.fullmatch(r"[0-9a-fA-F]{64}", str(text or "").strip()))

def verify_sha256(path: str | Path, expected_sha256: str) -> bool:
    expected = str(expected_sha256 or "").strip().lower()
    return is_valid_sha256(expected) and sha256_file(path).lower() == expected
