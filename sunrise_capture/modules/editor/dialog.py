from __future__ import annotations

from typing import Optional
from PySide6.QtCore import QEvent, QTimer, Qt, Signal
from PySide6.QtGui import QColor, QKeySequence, QPixmap, QShortcut
from PySide6.QtWidgets import (
    QColorDialog, QComboBox, QDialog, QFrame, QHBoxLayout, QLabel, QPushButton,
    QScrollArea, QSizePolicy, QSlider, QSpinBox, QVBoxLayout, QWidget,
)
from ...core import Settings, log_error, save_settings

from .canvas import AnnotationCanvas
class EditorDialog(QDialog):
    accepted_image = Signal(QPixmap)

    def __init__(self, pixmap: QPixmap, parent=None, settings: Optional[Settings] = None):
        super().__init__(parent)
        self.settings = settings or getattr(parent, "settings", None)
        if self.settings is None:
            self.settings = getattr(getattr(parent, "main_window", None), "settings", None)

        initial_color = getattr(self.settings, "editor_last_color", "#ff0000")
        initial_width = getattr(self.settings, "editor_last_width", 4)
        initial_highlighter_transparency = getattr(self.settings, "editor_highlighter_transparency", 72)

        self.setWindowTitle("Sunrise Capture - 편집")
        self.setProperty("sunrise_click_safe_popup", True)
        # QDialog 기본 플래그에는 최대화 버튼이 없어 Windows 제목 표시줄
        # 더블클릭이 최대화 동작으로 연결되지 않는 경우가 있습니다.
        # 시스템 제목 표시줄을 유지한 채 최소화·최대화 버튼을 명시합니다.
        self.setWindowFlags(
            Qt.Window
            | Qt.WindowTitleHint
            | Qt.WindowSystemMenuHint
            | Qt.WindowMinimizeButtonHint
            | Qt.WindowMaximizeButtonHint
            | Qt.WindowCloseButtonHint
        )
        self.setSizeGripEnabled(True)
        self.setMinimumSize(760, 520)
        self.resize(min(1280, max(900, pixmap.width() + 120)), min(900, max(640, pixmap.height() + 160)))
        self._fit_mode = True
        self._fit_timer = QTimer(self)
        self._fit_timer.setSingleShot(True)
        self._fit_timer.timeout.connect(self._fit_canvas)
        self._preference_timer = QTimer(self)
        self._preference_timer.setSingleShot(True)
        self._preference_timer.timeout.connect(self._write_editor_preferences)
        self.canvas = AnnotationCanvas(
            pixmap,
            initial_color=initial_color,
            initial_width=initial_width,
            initial_highlighter_transparency=initial_highlighter_transparency,
        )

        # 편집창 어느 곳에 포커스가 있어도 Ctrl+Z / Ctrl+Y가 동작하도록
        # 다이얼로그 전체 범위 단축키로 등록합니다.
        self.undo_shortcut = QShortcut(QKeySequence("Ctrl+Z"), self)
        self.undo_shortcut.setContext(Qt.WidgetWithChildrenShortcut)
        self.undo_shortcut.activated.connect(self.canvas.undo)

        self.redo_shortcut = QShortcut(QKeySequence("Ctrl+Y"), self)
        self.redo_shortcut.setContext(Qt.WidgetWithChildrenShortcut)
        self.redo_shortcut.activated.connect(self.canvas.redo)

        self.redo_alt_shortcut = QShortcut(QKeySequence("Ctrl+Shift+Z"), self)
        self.redo_alt_shortcut.setContext(Qt.WidgetWithChildrenShortcut)
        self.redo_alt_shortcut.activated.connect(self.canvas.redo)

        self.duplicate_shortcut = QShortcut(QKeySequence("Ctrl+D"), self)
        self.duplicate_shortcut.setContext(Qt.WidgetWithChildrenShortcut)
        self.duplicate_shortcut.activated.connect(self.canvas.duplicate_selected)

        self.zoom_out_shortcut = QShortcut(QKeySequence("Ctrl+-"), self)
        self.zoom_out_shortcut.setContext(Qt.WidgetWithChildrenShortcut)
        self.zoom_out_shortcut.activated.connect(self._zoom_out)

        self.zoom_in_shortcut = QShortcut(QKeySequence("Ctrl+="), self)
        self.zoom_in_shortcut.setContext(Qt.WidgetWithChildrenShortcut)
        self.zoom_in_shortcut.activated.connect(self._zoom_in)

        self.zoom_in_alt_shortcut = QShortcut(QKeySequence("Ctrl++"), self)
        self.zoom_in_alt_shortcut.setContext(Qt.WidgetWithChildrenShortcut)
        self.zoom_in_alt_shortcut.activated.connect(self._zoom_in)

        self.zoom_reset_shortcut = QShortcut(QKeySequence("Ctrl+0"), self)
        self.zoom_reset_shortcut.setContext(Qt.WidgetWithChildrenShortcut)
        self.zoom_reset_shortcut.activated.connect(self._reset_zoom)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(12, 10, 12, 10)
        layout.setSpacing(8)

        toolbar_panel = QWidget()
        tool_layout = QHBoxLayout(toolbar_panel)
        tool_layout.setContentsMargins(6, 4, 6, 4)
        tool_layout.setSpacing(6)

        def add_button(label: str, callback):
            btn = QPushButton(label)
            btn.setMinimumWidth(72)
            btn.setSizePolicy(QSizePolicy.Minimum, QSizePolicy.Fixed)
            btn.clicked.connect(callback)
            tool_layout.addWidget(btn)
            return btn

        add_button("되돌리기", self.canvas.undo)
        add_button("다시실행", self.canvas.redo)

        sep1 = QFrame()
        sep1.setFrameShape(QFrame.VLine)
        sep1.setFrameShadow(QFrame.Sunken)
        tool_layout.addWidget(sep1)

        tools = [
            ("선택/이동", "select"),
            ("펜", "pen"),
            ("형광펜", "highlighter"),
            ("사각형", "rect"),
            ("원/타원", "ellipse"),
            ("선", "line"),
            ("화살표", "arrow"),
            ("텍스트", "text"),
            ("번호", "marker"),
            ("모자이크", "mosaic"),
        ]
        for label, tool in tools:
            add_button(label, lambda checked=False, t=tool: self._select_tool(t))

        sep2 = QFrame()
        sep2.setFrameShape(QFrame.VLine)
        sep2.setFrameShadow(QFrame.Sunken)
        tool_layout.addWidget(sep2)

        toolbar_scroll = QScrollArea()
        toolbar_scroll.setWidget(toolbar_panel)
        toolbar_scroll.setWidgetResizable(True)
        toolbar_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAsNeeded)
        toolbar_scroll.setVerticalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        toolbar_scroll.setFixedHeight(54)
        toolbar_scroll.setFrameShape(QFrame.NoFrame)
        layout.addWidget(toolbar_scroll)

        # 도구 선택줄이 길어져도 핵심 보기·스타일 제어가 가로 스크롤 뒤로
        # 밀리지 않게 별도 줄로 고정합니다.
        options_panel = QWidget()
        options_layout = QVBoxLayout(options_panel)
        options_layout.setContentsMargins(6, 2, 6, 2)
        options_layout.setSpacing(2)
        style_layout = QHBoxLayout()
        style_layout.setSpacing(6)

        self.color_btn = self._add_option_button(style_layout, "색상", self.choose_color)
        self._update_color_button()

        width_label = QLabel("굵기")
        style_layout.addWidget(width_label)
        self.width_spin = QSpinBox()
        self.width_spin.setRange(1, 100)
        self.width_spin.setValue(int(self.canvas.width))
        self.width_spin.setMinimumWidth(68)
        self.width_spin.valueChanged.connect(self._width_changed)
        style_layout.addWidget(self.width_spin)

        line_style_label = QLabel("선 스타일")
        style_layout.addWidget(line_style_label)
        self.line_style_combo = QComboBox()
        self.line_style_combo.addItem("실선", "solid")
        self.line_style_combo.addItem("점선", "dashed")
        self.line_style_combo.setMinimumWidth(82)
        self.line_style_combo.setToolTip("사각형·원·선·화살표의 테두리 스타일")
        self.line_style_combo.currentIndexChanged.connect(self._line_style_changed)
        style_layout.addWidget(self.line_style_combo)

        transparency_label = QLabel("형광펜 투명도")
        style_layout.addWidget(transparency_label)
        self.highlighter_transparency_slider = QSlider(Qt.Horizontal)
        self.highlighter_transparency_slider.setRange(0, 100)
        self.highlighter_transparency_slider.setValue(self.canvas.highlighter_transparency)
        self.highlighter_transparency_slider.setMinimumWidth(110)
        self.highlighter_transparency_slider.setToolTip("0%는 불투명, 100%는 완전 투명입니다.")
        self.highlighter_transparency_slider.valueChanged.connect(self._highlighter_transparency_changed)
        style_layout.addWidget(self.highlighter_transparency_slider, 1)
        self.highlighter_transparency_spin = QSpinBox()
        self.highlighter_transparency_spin.setRange(0, 100)
        self.highlighter_transparency_spin.setSuffix("%")
        self.highlighter_transparency_spin.setValue(self.canvas.highlighter_transparency)
        self.highlighter_transparency_spin.setMinimumWidth(72)
        self.highlighter_transparency_spin.setToolTip("형광펜 투명도 직접 입력")
        self.highlighter_transparency_spin.valueChanged.connect(self._highlighter_transparency_changed)
        style_layout.addWidget(self.highlighter_transparency_spin)
        style_layout.addStretch(1)
        options_layout.addLayout(style_layout)

        view_layout = QHBoxLayout()
        view_layout.setSpacing(6)
        view_label = QLabel("보기")
        view_layout.addWidget(view_label)
        self.zoom_out_btn = self._add_option_button(view_layout, "축소", self._zoom_out)
        self.zoom_label = QLabel("100%")
        self.zoom_label.setAlignment(Qt.AlignCenter)
        self.zoom_label.setMinimumWidth(54)
        self.zoom_label.setToolTip("현재 편집 화면 배율")
        view_layout.addWidget(self.zoom_label)
        self.zoom_in_btn = self._add_option_button(view_layout, "확대", self._zoom_in)
        self.fit_btn = self._add_option_button(view_layout, "화면 맞춤", self._fit_canvas)
        self.original_size_btn = self._add_option_button(view_layout, "원본 100%", self._reset_zoom)
        self.maximize_btn = self._add_option_button(view_layout, "창 최대화", self._toggle_maximized)
        self.maximize_btn.setToolTip("제목 표시줄을 더블클릭해도 최대화·복원이 됩니다.")
        view_layout.addStretch(1)
        options_layout.addLayout(view_layout)
        layout.addWidget(options_panel)

        hint = QLabel(
            "창 제목 표시줄 더블클릭: 최대화·복원 | Shift+사각형: 정사각형, Shift+원/타원: 정원 | "
            "선 스타일: 사각형·원·선·화살표 적용 | 형광펜 투명도: 0~100% | "
            "Ctrl+Z 되돌리기 / Ctrl+Y 다시실행 / Ctrl+D 복제 | Ctrl+-/+: 확대·축소 | Ctrl+0: 원본 크기"
        )
        hint.setStyleSheet("color: #666;")
        hint.setWordWrap(True)
        layout.addWidget(hint)

        self.canvas_scroll = QScrollArea()
        self.canvas_scroll.setWidget(self.canvas)
        self.canvas_scroll.setWidgetResizable(False)
        self.canvas_scroll.setAlignment(Qt.AlignCenter)
        self.canvas_scroll.setFrameShape(QFrame.NoFrame)
        layout.addWidget(self.canvas_scroll, 1)

        self.canvas.zoom_changed.connect(self._update_zoom_label)
        self._update_zoom_label(self.canvas.zoom_factor)
        self._schedule_fit_canvas(0)

        ok_btn = QPushButton("적용")
        ok_btn.clicked.connect(self.accept_image)
        cancel_btn = QPushButton("취소")
        cancel_btn.clicked.connect(self.reject)

        btns = QHBoxLayout()
        btns.addStretch()
        btns.addWidget(ok_btn)
        btns.addWidget(cancel_btn)
        layout.addLayout(btns)

    def _select_tool(self, tool: str):
        self.canvas.set_tool(tool)
        self._update_color_button()

    @staticmethod
    def _add_option_button(layout, label: str, callback):
        btn = QPushButton(label)
        btn.setMinimumWidth(72)
        btn.setSizePolicy(QSizePolicy.Minimum, QSizePolicy.Fixed)
        btn.clicked.connect(callback)
        layout.addWidget(btn)
        return btn

    def _update_zoom_label(self, zoom: float):
        value = float(zoom)
        self.zoom_label.setText(f"{round(value * 100):g}%")
        self.zoom_out_btn.setEnabled(value > self.canvas.MIN_ZOOM)
        self.zoom_in_btn.setEnabled(value < self.canvas.MAX_ZOOM)

    def _fit_canvas(self):
        if not hasattr(self, "canvas_scroll"):
            return
        self._fit_mode = True
        self.canvas.fit_to_view(self.canvas_scroll.viewport().size())

    def _schedule_fit_canvas(self, delay_ms: int = 70):
        if hasattr(self, "_fit_timer"):
            self._fit_timer.start(max(0, int(delay_ms)))

    def _zoom_in(self):
        self._fit_mode = False
        self.canvas.zoom_in()

    def _zoom_out(self):
        self._fit_mode = False
        self.canvas.zoom_out()

    def _reset_zoom(self):
        self._fit_mode = False
        self.canvas.reset_zoom()

    def _toggle_maximized(self):
        if self.isMaximized():
            self.showNormal()
        else:
            self.showMaximized()

    def changeEvent(self, event):
        super().changeEvent(event)
        if event.type() == QEvent.WindowStateChange and hasattr(self, "maximize_btn"):
            self.maximize_btn.setText("창 복원" if self.isMaximized() else "창 최대화")

    def _line_style_changed(self):
        self.canvas.set_line_style(str(self.line_style_combo.currentData() or "solid"))

    def _highlighter_transparency_changed(self, value: int):
        value = max(0, min(100, int(value)))
        self.canvas.set_highlighter_transparency(value)
        self.highlighter_transparency_slider.blockSignals(True)
        self.highlighter_transparency_spin.blockSignals(True)
        self.highlighter_transparency_slider.setValue(value)
        self.highlighter_transparency_spin.setValue(value)
        self.highlighter_transparency_slider.blockSignals(False)
        self.highlighter_transparency_spin.blockSignals(False)
        self._persist_editor_preferences()

    def resizeEvent(self, event):
        super().resizeEvent(event)
        if self._fit_mode and hasattr(self, "canvas_scroll"):
            # Windows emits a burst of resize events while a user drags the
            # border.  One final fit is enough and avoids repeated layout work.
            self._schedule_fit_canvas(70)

    def _update_color_button(self):
        color_hex = self.canvas.color.name(QColor.HexRgb)
        text_color = "#ffffff" if self.canvas.color.lightness() < 150 else "#111827"
        self.color_btn.setToolTip(f"현재 편집 색상: {color_hex}")
        self.color_btn.setStyleSheet(
            f"QPushButton {{ background: {color_hex}; color: {text_color}; font-weight: 800; }}"
            "QPushButton:hover { border: 2px solid #475569; }"
        )

    def _persist_editor_preferences(self):
        if hasattr(self, "_preference_timer"):
            # Slider drags used to synchronously write settings up to 100 times.
            self._preference_timer.start(220)
            return
        self._write_editor_preferences()

    def _write_editor_preferences(self):
        if self.settings is None:
            return
        try:
            # Persist the ordinary drawing colour only. The highlighter keeps
            # its own yellow marker colour and must not overwrite pen defaults.
            self.settings.editor_last_color = self.canvas.pen_color_string().lower()
            self.settings.editor_last_width = max(1, min(100, int(self.canvas.width)))
            self.settings.editor_highlighter_transparency = self.canvas.highlighter_transparency
            save_settings(self.settings)
        except Exception as exc:
            log_error(f"editor preference save failed: {exc}")

    def _width_changed(self, value: int):
        self.canvas.set_width(value)
        self._persist_editor_preferences()

    def choose_color(self):
        color = QColorDialog.getColor(self.canvas.color, self, "색상 선택")
        if color.isValid():
            self.canvas.set_color(color)
            self._update_color_button()
            self._persist_editor_preferences()

    def accept_image(self):
        if hasattr(self, "_preference_timer") and self._preference_timer.isActive():
            self._preference_timer.stop()
            self._write_editor_preferences()
        self.accepted_image.emit(self.canvas.result_pixmap())
        self.accept()

__all__ = ["EditorDialog"]
