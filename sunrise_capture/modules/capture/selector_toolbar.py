from __future__ import annotations

from PySide6.QtCore import QPoint, QRect, Qt, Signal
from PySide6.QtGui import QGuiApplication
from PySide6.QtWidgets import QHBoxLayout, QLabel, QPushButton, QSizePolicy, QWidget
from ...capture_workflows import area_workflow_spec, normalize_area_workflow_key
from ...core import log_error


class AreaSelectorToolbar(QWidget):
    """Detached action bar for one area workflow.

    The toolbar is a separate top-level tool window rather than a child of the
    selection rectangle.  Therefore shrinking the selected area never clips or
    removes the action button.
    """

    action_requested = Signal()
    close_requested = Signal()

    def __init__(self, purpose: str, parent=None):
        super().__init__(parent)
        self.purpose = normalize_area_workflow_key(purpose)
        self.spec = area_workflow_spec(self.purpose)
        self.setObjectName("AreaSelectorToolbar")
        self.setWindowTitle(self.spec.window_title)
        self.setWindowFlags(Qt.Tool | Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint)
        self.setAttribute(Qt.WA_DeleteOnClose, False)
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self.setProperty("sunrise_capture_surface", True)
        self.setStyleSheet(f"""
            QWidget#AreaSelectorToolbar {{
                background: rgba(255, 255, 255, 238);
                border: 1px solid rgba(148, 163, 184, 210);
                border-radius: 10px;
            }}
            QLabel#AreaToolbarTitle {{
                color: #111827;
                background: transparent;
                border: 0;
                font-family: '맑은 고딕';
                font-size: 9pt;
                font-weight: 800;
            }}
            QPushButton#AreaToolbarAction {{
                color: #ffffff;
                background: {self.spec.accent};
                border: 2px solid {self.spec.accent};
                border-radius: 7px;
                padding: 4px 13px;
                font-family: '맑은 고딕';
                font-size: 9pt;
                font-weight: 900;
                min-width: 92px;
                min-height: 24px;
            }}
            QPushButton#AreaToolbarAction:hover {{
                color: #ffffff;
                border-color: #0f172a;
            }}
            QPushButton#AreaToolbarAction:pressed {{
                color: #ffffff;
                border-color: #ffffff;
                padding-top: 5px;
                padding-bottom: 3px;
            }}
            QPushButton#AreaToolbarClose {{
                color: #334155;
                background: #e8eef5;
                border: 1px solid #94a3b8;
                border-radius: 7px;
                font-size: 11pt;
                font-weight: 900;
                min-width: 28px;
                max-width: 28px;
                min-height: 28px;
                max-height: 28px;
            }}
            QPushButton#AreaToolbarClose:hover {{
                background: #d7e1ec;
                color: #0f172a;
                border-color: #64748b;
            }}
            QPushButton#AreaToolbarClose:pressed {{
                background: #cbd5e1;
            }}
        """)

        layout = QHBoxLayout(self)
        layout.setContentsMargins(9, 7, 7, 7)
        layout.setSpacing(7)

        title = QLabel(self.spec.toolbar_title)
        title.setObjectName("AreaToolbarTitle")
        title.setMinimumWidth(88)
        title.setSizePolicy(QSizePolicy.Preferred, QSizePolicy.Fixed)
        layout.addWidget(title)

        self.action_btn = QPushButton(self.spec.action_label)
        self.action_btn.setObjectName("AreaToolbarAction")
        self.action_btn.setToolTip(self.spec.tooltip)
        self.action_btn.setCursor(Qt.PointingHandCursor)
        self.action_btn.clicked.connect(self.action_requested.emit)
        layout.addWidget(self.action_btn)

        close_btn = QPushButton("×")
        close_btn.setObjectName("AreaToolbarClose")
        close_btn.setToolTip("영역 작업 닫기")
        close_btn.setCursor(Qt.PointingHandCursor)
        close_btn.clicked.connect(self.close_requested.emit)
        layout.addWidget(close_btn)

        self.adjustSize()
        self.setFixedHeight(44)
        self.setMinimumWidth(248)
        self.setMaximumWidth(320)

    def position_near(self, selector: QWidget) -> bool:
        """Place the detached toolbar outside the selected capture rectangle.

        Every monitor is searched before any selector geometry is changed.  The
        old fallback could put the recording button inside the selected area,
        where the selector surface intercepted the click.  Returning ``False``
        lets the selector reserve a small toolbar lane only as a last resort.
        """
        try:
            selector_geo = selector.frameGeometry()
            screens = list(QGuiApplication.screens())
            preferred = QGuiApplication.screenAt(selector_geo.center()) or QGuiApplication.primaryScreen()
            if preferred in screens:
                screens.remove(preferred)
                screens.insert(0, preferred)
            if not screens:
                return False

            self.adjustSize()
            toolbar_h = 44
            requested_w = max(248, min(320, self.sizeHint().width()))
            candidates = []
            for screen_index, screen in enumerate(screens):
                available = screen.availableGeometry()
                toolbar_w = min(requested_w, max(196, available.width() - 8))
                left = available.left() + 4
                right = available.right() - toolbar_w + 1 - 4
                x_near = max(left, min(selector_geo.left(), right))
                points = [
                    QPoint(x_near, selector_geo.top() - toolbar_h - 7),
                    QPoint(x_near, selector_geo.bottom() + 7),
                    QPoint(selector_geo.left() - toolbar_w - 7, selector_geo.top()),
                    QPoint(selector_geo.right() + 7, selector_geo.top()),
                    QPoint(left, available.top() + 4),
                    QPoint(right, available.top() + 4),
                    QPoint(left, available.bottom() - toolbar_h + 1 - 4),
                    QPoint(right, available.bottom() - toolbar_h + 1 - 4),
                ]
                for point in points:
                    rect = QRect(point.x(), point.y(), toolbar_w, toolbar_h)
                    if not available.contains(rect) or rect.intersects(selector_geo):
                        continue
                    distance = abs(rect.center().x() - selector_geo.center().x()) + abs(
                        rect.center().y() - selector_geo.center().y()
                    )
                    candidates.append((screen_index * 1_000_000 + distance, rect))

            if not candidates:
                return False
            _score, chosen = min(candidates, key=lambda item: item[0])
            self.resize(chosen.width(), chosen.height())
            self.move(chosen.topLeft())
            self.raise_()
            return True
        except Exception as exc:
            log_error(f"position area selector toolbar failed: {exc}")
            return False

__all__ = ["AreaSelectorToolbar"]
