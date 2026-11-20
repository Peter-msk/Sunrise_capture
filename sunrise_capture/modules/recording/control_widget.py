from __future__ import annotations

from PySide6.QtCore import QTimer, Qt, Signal
from PySide6.QtWidgets import QHBoxLayout, QLabel, QPushButton, QWidget

class RecordingControlWidget(QWidget):
    stop_requested = Signal()
    pause_requested = Signal(bool)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("녹화 중")
        self.setWindowFlags(Qt.Window | Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.Tool)
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self.setAttribute(Qt.WA_TransparentForMouseEvents, False)
        self.setProperty("sunrise_recording_control", True)
        self.setProperty("sunrise_click_safe_popup", True)
        self.setFocusPolicy(Qt.StrongFocus)

        layout = QHBoxLayout(self)
        layout.setContentsMargins(8, 8, 8, 8)
        self.label = QLabel("● 녹화 중")
        self.label.setStyleSheet("color: #ffffff; font-weight: bold; padding: 4px 8px;")
        self.pause_btn = QPushButton("일시정지")
        self.pause_btn.setCursor(Qt.PointingHandCursor)
        self.pause_btn.setMinimumHeight(32)
        self.pause_btn.clicked.connect(self._toggle_pause)
        self.pause_btn.setStyleSheet("QPushButton { background:#334155; color:#fff; border:1px solid #1e293b; border-radius:6px; padding:6px 10px; font-weight:bold; } QPushButton:hover { background:#475569; }")
        self.stop_btn = QPushButton("녹화 중지")
        self.stop_btn.clicked.connect(self.stop_requested.emit)
        self.stop_btn.setCursor(Qt.PointingHandCursor)
        self.stop_btn.setMinimumHeight(32)
        self.stop_btn.setStyleSheet("""
            QPushButton {
                background: #ff1744; color: #ffffff; border: 1px solid #a00020;
                border-radius: 6px; padding: 6px 12px; font-weight: bold;
            }
            QPushButton:hover { color: #ffffff; background: #d50000; }
        """)
        layout.addWidget(self.label)
        layout.addWidget(self.pause_btn)
        layout.addWidget(self.stop_btn)
        self.setStyleSheet("background: rgba(25,25,25,220); border-radius: 10px;")
        self.resize(280, 50)
        self._paused = False

    def _toggle_pause(self):
        self._paused = not self._paused
        self.pause_btn.setText("계속" if self._paused else "일시정지")
        self.label.setText("Ⅱ 일시정지" if self._paused else "● 녹화 중")
        self.pause_requested.emit(self._paused)

    def set_paused(self, paused: bool):
        self._paused = bool(paused)
        self.pause_btn.setText("계속" if self._paused else "일시정지")
        self.label.setText("Ⅱ 일시정지" if self._paused else "● 녹화 중")

    def showEvent(self, event):
        super().showEvent(event)
        self.raise_()
        QTimer.singleShot(0, self.raise_)
        QTimer.singleShot(120, self.raise_)

__all__ = ["RecordingControlWidget"]
