from __future__ import annotations

"""Small, dependency-free helpers for crash-safe local file replacement."""

import os
import tempfile
from pathlib import Path


def atomic_write_bytes(path: Path | str, payload: bytes) -> Path:
    """Write *payload* beside *path* and publish it with one atomic replace.

    The temporary name is unique, which prevents two independent writers from
    sharing a stale ``.tmp`` file.  ``fsync`` is best effort on filesystems that
    do not expose it, while ``os.replace`` ensures readers never observe a
    partially written final document.
    """
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    fd, temporary_name = tempfile.mkstemp(
        prefix=f".{target.name}.", suffix=".tmp", dir=target.parent
    )
    temporary = Path(temporary_name)
    try:
        with os.fdopen(fd, "wb") as stream:
            stream.write(bytes(payload))
            stream.flush()
            try:
                os.fsync(stream.fileno())
            except OSError:
                # Some virtual/network filesystems do not implement fsync.
                pass
        os.replace(temporary, target)
        return target
    except Exception:
        try:
            temporary.unlink(missing_ok=True)
        except OSError:
            pass
        raise


def atomic_write_text(path: Path | str, text: str, *, encoding: str = "utf-8") -> Path:
    return atomic_write_bytes(Path(path), str(text).encode(encoding))


__all__ = ["atomic_write_bytes", "atomic_write_text"]
