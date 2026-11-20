from __future__ import annotations

import copy
from typing import Any


class SnapshotHistory:
    """Bounded, Qt-free snapshot history for annotation objects.

    The editor keeps rendering/input concerns in the canvas while this class owns
    undo/redo snapshot bookkeeping.  Snapshots are deep-copied at the boundary so
    callers cannot mutate history accidentally.
    """

    def __init__(self, limit: int = 80) -> None:
        self.limit = max(2, int(limit))
        self._states: list[list[dict[str, Any]]] = []
        self._future: list[list[dict[str, Any]]] = []

    def commit(self, items: list[dict[str, Any]]) -> None:
        self._states.append(copy.deepcopy(items))
        if len(self._states) > self.limit:
            self._states = self._states[-self.limit :]
        self._future.clear()

    def undo(self) -> list[dict[str, Any]] | None:
        if len(self._states) <= 1:
            return None
        self._future.append(copy.deepcopy(self._states.pop()))
        return copy.deepcopy(self._states[-1])

    def redo(self) -> list[dict[str, Any]] | None:
        if not self._future:
            return None
        state = copy.deepcopy(self._future.pop())
        self._states.append(copy.deepcopy(state))
        return state

    @property
    def depth(self) -> int:
        return len(self._states)


__all__ = ["SnapshotHistory"]
