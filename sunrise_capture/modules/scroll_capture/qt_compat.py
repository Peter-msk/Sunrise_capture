from __future__ import annotations

try:
    from PySide6.QtCore import QObject, QPoint, QRect, QThread, QTimer, Qt, Signal
    from PySide6.QtGui import (
        QColor, QCursor, QFont, QGuiApplication, QImage, QKeyEvent,
        QMouseEvent, QPainter, QPen,
    )
    from PySide6.QtWidgets import (
        QApplication, QDialog, QHBoxLayout, QLabel, QMessageBox, QPushButton,
        QProgressBar, QVBoxLayout, QWidget,
    )
except (ImportError, OSError) as exc:  # pragma: no cover - build/runtime dependency gate
    QT_IMPORT_ERROR = exc
    QObject = QPoint = QRect = QThread = QTimer = Qt = object  # type: ignore[assignment]
    QColor = QCursor = QFont = QGuiApplication = QImage = object  # type: ignore[assignment]
    QKeyEvent = QMouseEvent = QPainter = QPen = object  # type: ignore[assignment]
    QApplication = QDialog = QHBoxLayout = QLabel = QMessageBox = object  # type: ignore[assignment]
    QPushButton = QProgressBar = QVBoxLayout = QWidget = object  # type: ignore[assignment]
    def Signal(*_args, **_kwargs):  # type: ignore[misc]
        return None
else:
    QT_IMPORT_ERROR = None

__all__ = [
    "QT_IMPORT_ERROR", "QObject", "QPoint", "QRect", "QThread", "QTimer", "Qt", "Signal",
    "QColor", "QCursor", "QFont", "QGuiApplication", "QImage", "QKeyEvent", "QMouseEvent",
    "QPainter", "QPen", "QApplication", "QDialog", "QHBoxLayout", "QLabel", "QMessageBox",
    "QPushButton", "QProgressBar", "QVBoxLayout", "QWidget",
]
