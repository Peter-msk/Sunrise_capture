from __future__ import annotations

from .qt_compat import (
    QT_IMPORT_ERROR, QGuiApplication, QHBoxLayout, QLabel, QPoint, QPushButton, QRect,
    Qt, QVBoxLayout, Signal, QWidget,
)

if QT_IMPORT_ERROR is None:
    class ScrollCaptureToolbar(QWidget):
            """Detached controls for the live scroll-capture selection rectangle."""

            start_requested = Signal()
            passthrough_toggled = Signal(bool)
            fixed_toggled = Signal(bool)
            fixed_adjust_requested = Signal(int)
            move_to_cursor_requested = Signal()
            close_requested = Signal()

            def __init__(self, *, use_fixed_region: bool, parent=None) -> None:
                super().__init__(parent)
                self.setObjectName("ScrollCaptureToolbar")
                self.setWindowTitle("Sunrise Capture · 스크롤 캡처 영역")
                self.setWindowFlags(
                    Qt.WindowType.Tool
                    | Qt.WindowType.FramelessWindowHint
                    | Qt.WindowType.WindowStaysOnTopHint
                )
                self.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose, False)
                self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
                self.setProperty("sunrise_capture_surface", True)
                self.setProperty("sunrise_click_safe_popup", True)

                self.setStyleSheet(
                    """
                    QWidget#ScrollCaptureToolbar {
                        background: rgba(248, 250, 252, 246);
                        border: 1px solid rgba(100, 116, 139, 220);
                        border-radius: 11px;
                    }
                    QLabel#ScrollToolbarTitle {
                        color: #0f172a;
                        background: transparent;
                        border: 0;
                        font-family: '맑은 고딕';
                        font-size: 9pt;
                        font-weight: 900;
                    }
                    QLabel#ScrollToolbarStatus {
                        color: #334155;
                        background: #e8eef5;
                        border: 1px solid #c4ceda;
                        border-radius: 7px;
                        padding: 3px 7px;
                        font-family: '맑은 고딕';
                        font-size: 8.5pt;
                        font-weight: 700;
                    }
                    QPushButton {
                        color: #111827;
                        background: #e2e8f0;
                        border: 1px solid #94a3b8;
                        border-radius: 7px;
                        padding: 4px 9px;
                        min-height: 27px;
                        font-family: '맑은 고딕';
                        font-size: 8.5pt;
                        font-weight: 800;
                    }
                    QPushButton:hover { background: #d5dde8; border-color: #64748b; }
                    QPushButton:pressed { background: #cbd5e1; }
                    QPushButton:checked {
                        color: #ffffff;
                        background: #0f766e;
                        border-color: #115e59;
                    }
                    QPushButton#ScrollStartButton {
                        color: #ffffff;
                        background: #2563eb;
                        border: 2px solid #1d4ed8;
                        min-width: 100px;
                        font-weight: 900;
                    }
                    QPushButton#ScrollStartButton:hover { background: #1d4ed8; }
                    QPushButton#ScrollCloseButton {
                        color: #991b1b;
                        background: #fee2e2;
                        border-color: #fca5a5;
                        min-width: 34px;
                        max-width: 34px;
                    }
                    """
                )

                outer = QVBoxLayout(self)
                outer.setContentsMargins(9, 8, 9, 8)
                outer.setSpacing(6)

                header = QHBoxLayout()
                header.setSpacing(7)
                title = QLabel("스크롤 캡처 영역 설정")
                title.setObjectName("ScrollToolbarTitle")
                header.addWidget(title)
                self.status_label = QLabel("영역을 이동하거나 크기를 조절하세요.")
                self.status_label.setObjectName("ScrollToolbarStatus")
                header.addWidget(self.status_label, 1)
                outer.addLayout(header)

                row = QHBoxLayout()
                row.setSpacing(6)

                self.start_button = QPushButton("캡처 시작")
                self.start_button.setObjectName("ScrollStartButton")
                self.start_button.setToolTip("현재 고정/스크롤 영역 설정으로 자동 스크롤 캡처를 시작합니다.")
                self.start_button.clicked.connect(self.start_requested.emit)
                row.addWidget(self.start_button)

                self.passthrough_button = QPushButton("대상 조작")
                self.passthrough_button.setCheckable(True)
                self.passthrough_button.setToolTip(
                    "ON이면 선택창 안쪽 클릭과 휠을 아래 웹페이지로 통과시킵니다. "
                    "영역을 다시 편집하려면 OFF로 전환하세요."
                )
                self.passthrough_button.toggled.connect(self.passthrough_toggled.emit)
                row.addWidget(self.passthrough_button)

                self.fixed_button = QPushButton("고정영역")
                self.fixed_button.setCheckable(True)
                self.fixed_button.setChecked(bool(use_fixed_region))
                self.fixed_button.setToolTip("상단 고정영역을 최초 화면에서 한 번만 보존합니다.")
                self.fixed_button.toggled.connect(self.fixed_toggled.emit)
                row.addWidget(self.fixed_button)

                minus_button = QPushButton("고정 -10")
                minus_button.setToolTip("고정영역 높이를 10px 줄입니다.")
                minus_button.clicked.connect(lambda: self.fixed_adjust_requested.emit(-10))
                row.addWidget(minus_button)

                plus_button = QPushButton("고정 +10")
                plus_button.setToolTip("고정영역 높이를 10px 늘립니다.")
                plus_button.clicked.connect(lambda: self.fixed_adjust_requested.emit(10))
                row.addWidget(plus_button)

                move_button = QPushButton("커서 모니터")
                move_button.setToolTip("선택 영역을 현재 마우스가 있는 모니터 중앙으로 이동합니다.")
                move_button.clicked.connect(self.move_to_cursor_requested.emit)
                row.addWidget(move_button)

                close_button = QPushButton("×")
                close_button.setObjectName("ScrollCloseButton")
                close_button.setToolTip("스크롤 캡처 닫기")
                close_button.clicked.connect(self.close_requested.emit)
                row.addWidget(close_button)
                outer.addLayout(row)

                self.resize(790, 92)

            def set_status(self, text: str) -> None:
                self.status_label.setText(str(text))

            def set_passthrough(self, enabled: bool) -> None:
                self.passthrough_button.blockSignals(True)
                self.passthrough_button.setChecked(bool(enabled))
                self.passthrough_button.setText("영역 편집" if enabled else "대상 조작")
                self.passthrough_button.blockSignals(False)

            def set_fixed_enabled(self, enabled: bool) -> None:
                self.fixed_button.blockSignals(True)
                self.fixed_button.setChecked(bool(enabled))
                self.fixed_button.blockSignals(False)

            def position_near(self, selector: QWidget) -> bool:
                """Place the toolbar without covering the capture rectangle.

                The former fallback placed the toolbar *inside* a large selection when
                there was no room above or below it.  That covered fixed-header buttons
                and also contaminated interaction testing.  Search every monitor first;
                the selector reserves a toolbar lane only when no free rectangle exists.
                """
                selector_rect = selector.frameGeometry()
                screens = list(QGuiApplication.screens())
                preferred = selector._screen_for_rect(selector_rect)  # type: ignore[attr-defined]
                if preferred in screens:
                    screens.remove(preferred)
                    screens.insert(0, preferred)
                if not screens:
                    return False

                self.adjustSize()
                max_width = max(520, max(screen.availableGeometry().width() for screen in screens) - 16)
                width = min(max(700, self.sizeHint().width()), max_width)
                height = max(88, self.sizeHint().height())
                self.resize(width, height)

                candidates: list[tuple[int, QRect]] = []
                for screen_index, screen in enumerate(screens):
                    available = screen.availableGeometry()
                    local_width = min(width, max(360, available.width() - 12))
                    x_left = available.left() + 6
                    x_right = available.right() - local_width + 1 - 6
                    x_near = max(x_left, min(selector_rect.left(), x_right))
                    points = [
                        QPoint(x_near, selector_rect.top() - height - 8),
                        QPoint(x_near, selector_rect.bottom() + 8),
                        QPoint(selector_rect.left() - local_width - 8, selector_rect.top()),
                        QPoint(selector_rect.right() + 8, selector_rect.top()),
                        QPoint(x_left, available.top() + 6),
                        QPoint(x_right, available.top() + 6),
                        QPoint(x_left, available.bottom() - height + 1 - 6),
                        QPoint(x_right, available.bottom() - height + 1 - 6),
                    ]
                    for point in points:
                        rect = QRect(point.x(), point.y(), local_width, height)
                        if not available.contains(rect):
                            continue
                        if rect.intersects(selector_rect):
                            continue
                        distance = abs(rect.center().x() - selector_rect.center().x()) + abs(
                            rect.center().y() - selector_rect.center().y()
                        )
                        candidates.append((screen_index * 1_000_000 + distance, rect))

                if not candidates:
                    return False
                _score, chosen = min(candidates, key=lambda item: item[0])
                self.resize(chosen.width(), chosen.height())
                self.move(chosen.topLeft())
                return True

else:
    class ScrollCaptureToolbar:  # pragma: no cover
        def __init__(self, *_args, **_kwargs) -> None:
            raise RuntimeError(f"PySide6를 불러올 수 없습니다: {QT_IMPORT_ERROR}")

__all__ = ["ScrollCaptureToolbar"]
