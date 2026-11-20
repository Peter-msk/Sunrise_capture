from __future__ import annotations

from typing import List, Optional

from PySide6.QtCore import QPoint, QRect, Qt, Signal
from PySide6.QtWidgets import QLabel, QPushButton, QSpinBox, QWidget

from ...capture_workflows import area_workflow_spec, normalize_area_workflow_key
from ...core import resource_path
from .fixed_selector_geometry import FixedSelectorGeometryMixin
from .fixed_selector_multi import FixedSelectorMultiMixin
from .selector_toolbar import AreaSelectorToolbar

class FixedAreaLiveSelector(FixedSelectorMultiMixin, FixedSelectorGeometryMixin, QWidget):
    """Resizable live region for one independent area workflow.

    Capture, direct JPG save, recording and multi-area work remain separate workflows.
    Non-multi workflows display exactly one relevant action in a detached
    toolbar.  The primary action uses a solid purpose colour so the clickable
    control remains obvious even over a visually busy desktop background.
    """

    HANDLE = 8
    MIN_W = 64
    MIN_H = 48

    request_capture = Signal(QRect, bool)  # rect, save_jpg_only
    request_record = Signal(QRect)
    request_multi_prepare = Signal(int)
    request_multi_capture = Signal(int)
    request_multi_toggle = Signal(int)
    request_multi_resize = Signal(str)
    request_multi_clear = Signal()
    request_multi_template_save = Signal()
    request_multi_template_load = Signal()
    cancelled = Signal()
    def __init__(self, purpose: str = "capture", parent=None):
        super().__init__(parent)
        self.purpose = normalize_area_workflow_key(purpose)
        self.spec = area_workflow_spec(self.purpose)
        self.setWindowTitle(self.spec.window_title)
        self.setWindowFlags(Qt.Window | Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.Tool)
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self.setMouseTracking(True)
        self.setProperty("sunrise_capture_surface", True)

        self.mode = None
        self.press_global = QPoint()
        self.start_geo = QRect()
        self.moved = False
        self.multi_mode = self.purpose == "multi"
        self.multi_created_count = 0
        self.multi_total_numbers: List[int] = []
        self.multi_existing_numbers: List[int] = []
        self._cancel_emitted = False

        self.toolbar: Optional[AreaSelectorToolbar] = None
        self._toolbar_positioning = False
        if not self.multi_mode:
            self.toolbar = AreaSelectorToolbar(self.purpose)
            self.toolbar.action_requested.connect(self._emit_primary_action)
            self.toolbar.close_requested.connect(self.close)

        self.multi_count_label = QLabel('생성 개수', self)
        self.multi_count_label.setAlignment(Qt.AlignCenter)
        self.multi_count_spin = QSpinBox(self)
        self.multi_count_spin.setRange(1, 20)
        self.multi_count_spin.setValue(2)
        self.multi_count_spin.setMinimumWidth(96)

        self.multi_create_btn = QPushButton('영역 생성', self)
        self.multi_create_btn.setToolTip('개수 지정 후 화면에서 드래그하여 템플릿 크기를 정하고 동일한 선택창들을 생성')
        self.multi_create_btn.clicked.connect(self.emit_multi_prepare)

        self.multi_upto_label = QLabel('캡처 번호', self)
        self.multi_upto_label.setAlignment(Qt.AlignCenter)
        self.multi_upto_spin = QSpinBox(self)
        self.multi_upto_spin.setRange(1, 1)
        self.multi_upto_spin.setValue(1)
        self.multi_upto_spin.setMinimumWidth(96)

        self.multi_toggle_label = QLabel('영역 표시', self)
        self.multi_toggle_label.setAlignment(Qt.AlignCenter)
        self.multi_number_buttons: List[QPushButton] = []
        for n in range(1, 21):
            btn = QPushButton(str(n), self)
            btn.setCheckable(True)
            btn.setEnabled(False)
            btn.setVisible(False)
            btn.setToolTip(f'{n}번 영역 표시/숨김 전환')
            btn.clicked.connect(lambda checked=False, num=n: self.emit_multi_toggle(num))
            self.multi_number_buttons.append(btn)

        self.multi_resize_btn = QPushButton('크기 일괄 수정', self)
        self.multi_resize_btn.setToolTip('전체 또는 지정 번호 영역의 크기를 화면 드래그 방식으로 다시 지정합니다.')
        self.multi_resize_btn.clicked.connect(self.emit_multi_resize_request)

        self.multi_run_btn = QPushButton('1~N 저장', self)
        self.multi_run_btn.setToolTip('1번부터 지정한 번호까지 다중 선택창 순서대로 캡처')
        self.multi_run_btn.clicked.connect(self.emit_multi_capture)

        self.multi_clear_btn = QPushButton('전체 지우기', self)
        self.multi_clear_btn.setToolTip('현재 생성된 다중 선택창들을 모두 닫습니다.')
        self.multi_clear_btn.clicked.connect(lambda: self.request_multi_clear.emit())

        self.multi_template_save_btn = QPushButton('템플릿 저장', self)
        self.multi_template_save_btn.setToolTip('현재 다중 영역 위치·크기·표시 상태를 이름으로 저장합니다.')
        self.multi_template_save_btn.clicked.connect(lambda: self.request_multi_template_save.emit())
        self.multi_template_load_btn = QPushButton('템플릿 불러오기', self)
        self.multi_template_load_btn.setToolTip('저장한 다중 영역 템플릿을 현재 모니터 구성에 맞춰 복원합니다.')
        self.multi_template_load_btn.clicked.connect(lambda: self.request_multi_template_load.emit())

        self.multi_back_btn = QPushButton('닫기', self)
        self.multi_back_btn.clicked.connect(self.close)

        self.close_btn = QPushButton('×', self)
        self.close_btn.setFixedWidth(30)
        self.close_btn.clicked.connect(self.close)

        self._style_buttons()
        self._sync_multi_mode_widgets()
        if self.multi_mode:
            self.resize(430, 460)
        else:
            self.resize(560, 340)

    def _style_buttons(self):
        up_arrow_path = resource_path("assets/spin_up.png").as_posix()
        down_arrow_path = resource_path("assets/spin_down.png").as_posix()
        multi_button_style = """
        QPushButton {
            background-color: #d9dde3; color: #111827; border: 2px solid #5f6b7a;
            border-radius: 7px; padding: 5px 10px; font-family: '맑은 고딕';
            font-size: 9pt; font-weight: bold;
        }
        QPushButton:hover { background-color: #c7cdd5; border-color: #46505e; }
        QPushButton:pressed { color: #ffffff; background-color: #6b7280; border-color: #374151; }
        QPushButton:disabled { color: #9ca3af; background-color: #eef0f3; border-color: #c7cdd5; }
        """
        toggle_button_style = multi_button_style + """
        QPushButton:checked { color:#ffffff; background-color:#0f766e; border-color:#14b8a6; }
        QPushButton:!checked { color:#6b7280; background-color:#f3f4f6; border:2px dashed #9ca3af; }
        """
        label_style = """
        QLabel { background-color:#eceff3; color:#111827; border:2px solid #6b7280;
                 border-radius:7px; padding:4px 7px; font-family:'맑은 고딕';
                 font-size:9pt; font-weight:bold; }
        """
        spin_style = f"""
        QSpinBox {{ background-color:#f9fafb; color:#111827; border:2px solid #7b8794;
                    border-radius:7px; padding:3px 28px 3px 7px; font-family:'맑은 고딕';
                    font-size:10pt; font-weight:bold; selection-background-color:#4b5563;
                    selection-color:#ffffff; }}
        QSpinBox::up-button {{ subcontrol-origin:border; subcontrol-position:top right; width:22px;
                              background-color:#e5e7eb; border-left:1px solid #7b8794;
                              border-bottom:1px solid #7b8794; border-top-right-radius:5px; }}
        QSpinBox::down-button {{ subcontrol-origin:border; subcontrol-position:bottom right; width:22px;
                                background-color:#e5e7eb; border-left:1px solid #7b8794;
                                border-bottom-right-radius:5px; }}
        QSpinBox::up-arrow {{ image:url({up_arrow_path}); width:10px; height:10px; }}
        QSpinBox::down-arrow {{ image:url({down_arrow_path}); width:10px; height:10px; }}
        """
        multi_create_style = multi_button_style + """
        QPushButton { color:#ffffff; background-color:#2563eb; border-color:#1d4ed8; }
        QPushButton:hover { background-color:#1d4ed8; border-color:#1e40af; }
        QPushButton:pressed { background-color:#1e40af; border-color:#172554; }
        """
        multi_run_style = multi_button_style + """
        QPushButton { color:#ffffff; background-color:#7c3aed; border-color:#6d28d9; }
        QPushButton:hover { background-color:#6d28d9; border-color:#5b21b6; }
        QPushButton:pressed { background-color:#5b21b6; border-color:#4c1d95; }
        """
        multi_clear_style = multi_button_style + """
        QPushButton { color:#991b1b; background-color:#fee2e2; border-color:#fca5a5; }
        QPushButton:hover { color:#7f1d1d; background-color:#fecaca; border-color:#f87171; }
        QPushButton:pressed { color:#ffffff; background-color:#dc2626; border-color:#991b1b; }
        """
        for widget in (self.multi_resize_btn, self.multi_template_save_btn, self.multi_template_load_btn, self.multi_back_btn, self.close_btn):
            widget.setStyleSheet(multi_button_style)
            widget.setCursor(Qt.PointingHandCursor)
        self.multi_create_btn.setStyleSheet(multi_create_style)
        self.multi_run_btn.setStyleSheet(multi_run_style)
        self.multi_clear_btn.setStyleSheet(multi_clear_style)
        for widget in (self.multi_create_btn, self.multi_run_btn, self.multi_clear_btn):
            widget.setCursor(Qt.PointingHandCursor)
        for widget in self.multi_number_buttons:
            widget.setStyleSheet(toggle_button_style)
            widget.setCursor(Qt.PointingHandCursor)
        for widget in (self.multi_count_label, self.multi_upto_label, self.multi_toggle_label):
            widget.setStyleSheet(label_style)
        for widget in (self.multi_count_spin, self.multi_upto_spin):
            widget.setStyleSheet(spin_style)
            widget.setCursor(Qt.ArrowCursor)

    def _emit_primary_action(self):
        if self.purpose == 'record':
            self.request_record.emit(self.capture_rect_global())
        elif self.purpose == 'jpg':
            self.request_capture.emit(self.capture_rect_global(), True)
        else:
            self.request_capture.emit(self.capture_rect_global(), False)

__all__ = ["FixedAreaLiveSelector"]
