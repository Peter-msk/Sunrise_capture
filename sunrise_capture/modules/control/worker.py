from __future__ import annotations

from PySide6.QtCore import QThread, Signal

from ..._shared import APP_VERSION
from .client import resolve_control
from .policy import ControlDecision


class ControlFetchThread(QThread):
    completed = Signal(object)

    def run(self) -> None:  # noqa: D401 - QThread entry point.
        if self.isInterruptionRequested():
            return
        try:
            decision = resolve_control(APP_VERSION)
        except Exception as exc:
            # Catastrophic local failures still follow the documented v1
            # fail-open fallback instead of leaving startup permanently hidden.
            decision = ControlDecision(
                source="fallback",
                operation="allow",
                update="allow",
                minimum_version="",
                update_required_now=False,
                message="",
                control_revision=1,
                error_message=str(exc),
            )
        if not self.isInterruptionRequested():
            self.completed.emit(decision)

    def cancel(self) -> None:
        self.requestInterruption()


__all__ = ["ControlFetchThread"]
