from __future__ import annotations

from dataclasses import dataclass
from typing import Callable


@dataclass(frozen=True)
class ExceptionContext:
    scope: str
    action: str
    recoverable: bool = True


def log_exception(logger: Callable[[str], None], context: ExceptionContext, exc: BaseException) -> None:
    level = "nonfatal" if context.recoverable else "fatal"
    logger(f"{level} {context.scope}.{context.action}: {type(exc).__name__}: {exc}")


def run_nonfatal(logger: Callable[[str], None], scope: str, action: str, func: Callable[[], object], fallback=None):
    try:
        return func()
    except Exception as exc:
        log_exception(logger, ExceptionContext(scope, action, True), exc)
        return fallback


__all__ = ["ExceptionContext", "log_exception", "run_nonfatal"]
