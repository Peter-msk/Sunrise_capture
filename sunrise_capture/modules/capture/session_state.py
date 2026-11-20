from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from enum import Enum
from typing import Callable, Dict, Optional


class CaptureSessionState(str, Enum):
    IDLE = "idle"
    SELECTING = "selecting"
    PREPARING = "preparing"
    RUNNING = "running"
    PROCESSING = "processing"
    PRESENTING = "presenting"
    COMPLETED = "completed"
    CANCELLED = "cancelled"
    FAILED = "failed"


@dataclass(frozen=True)
class CaptureSessionSnapshot:
    channel: str
    kind: str
    state: CaptureSessionState
    started_at: str
    detail: str = ""


class CaptureSessionManager:
    """Small state registry for independent capture/scroll/recording channels.

    It intentionally does not know about Qt widgets.  UI code owns widgets and
    this class owns only lifecycle state, which makes cleanup testable.
    """

    def __init__(self, logger: Optional[Callable[[str], None]] = None):
        self._active: Dict[str, CaptureSessionSnapshot] = {}
        self._logger = logger

    def begin(self, channel: str, kind: str, state: CaptureSessionState = CaptureSessionState.SELECTING, *, replace: bool = False) -> bool:
        channel = str(channel).strip()
        if not channel:
            raise ValueError("channel is required")
        if channel in self._active and not replace:
            return False
        snap = CaptureSessionSnapshot(
            channel=channel, kind=str(kind or channel), state=state,
            started_at=datetime.now(timezone.utc).isoformat(),
        )
        self._active[channel] = snap
        self._emit(f"capture-session begin channel={channel} kind={snap.kind} state={state.value}")
        return True

    def transition(self, channel: str, state: CaptureSessionState, detail: str = "") -> bool:
        snap = self._active.get(channel)
        if snap is None:
            return False
        self._active[channel] = CaptureSessionSnapshot(
            channel=snap.channel, kind=snap.kind, state=state,
            started_at=snap.started_at, detail=str(detail or ""),
        )
        self._emit(f"capture-session state channel={channel} state={state.value} detail={detail}")
        return True

    def finish(self, channel: str, state: CaptureSessionState = CaptureSessionState.COMPLETED, detail: str = "") -> bool:
        snap = self._active.pop(channel, None)
        if snap is None:
            return False
        self._emit(f"capture-session finish channel={channel} state={state.value} detail={detail}")
        return True

    def is_active(self, channel: str) -> bool:
        return channel in self._active

    def snapshot(self, channel: str) -> Optional[CaptureSessionSnapshot]:
        return self._active.get(channel)

    def reset(self, detail: str = "runtime reset") -> None:
        channels = tuple(self._active)
        for channel in channels:
            self.finish(channel, CaptureSessionState.CANCELLED, detail)

    def _emit(self, message: str) -> None:
        if self._logger is not None:
            try:
                self._logger(message)
            except Exception:
                pass


__all__ = ["CaptureSessionManager", "CaptureSessionSnapshot", "CaptureSessionState"]
