from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Iterable

from .atomic_io import atomic_write_text


@dataclass(frozen=True)
class PreviousSession:
    version: str
    started_at: str
    recent_paths: tuple[str, ...]


class SessionJournal:
    """Small crash marker/checkpoint store.

    It stores only app state needed to resume work; capture pixels and clipboard
    contents are never embedded in the JSON.  Disk-backed recent capture cache is
    recovered separately by MainWindow when it exists.
    """

    def __init__(self, path: Path) -> None:
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._current: dict[str, object] = {}

    def _read(self) -> dict[str, object]:
        try:
            raw = json.loads(self.path.read_text(encoding="utf-8"))
            return raw if isinstance(raw, dict) else {}
        except Exception:
            return {}

    def _write(self) -> None:
        atomic_write_text(
            self.path,
            json.dumps(self._current, ensure_ascii=False, indent=2),
        )

    def begin(self, version: str) -> PreviousSession | None:
        old = self._read()
        previous = None
        if old.get("dirty") is True:
            previous = PreviousSession(
                version=str(old.get("version", "")),
                started_at=str(old.get("started_at", "")),
                recent_paths=tuple(str(x) for x in old.get("recent_paths", []) if str(x).strip())[:20],
            )
        self._current = {
            "dirty": True,
            "version": str(version),
            "started_at": datetime.now(timezone.utc).isoformat(),
            "recent_paths": [],
        }
        self._write()
        return previous

    def checkpoint(self, recent_paths: Iterable[Path | str]) -> None:
        self._current["recent_paths"] = [str(Path(item)) for item in recent_paths][:20]
        self._write()

    def mark_clean(self) -> None:
        self.path.unlink(missing_ok=True)


__all__ = ["PreviousSession", "SessionJournal"]
