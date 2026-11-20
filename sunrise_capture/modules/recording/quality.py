from __future__ import annotations

from typing import Any, Dict, Optional, Tuple

from PySide6.QtCore import QTimer, Qt
from PySide6.QtWidgets import (
    QCheckBox, QDialog, QHBoxLayout, QLabel, QListWidget, QListWidgetItem,
    QPushButton, QVBoxLayout,
)

from ...core import log_error
from ..core.settings_model import Settings

RECORDING_QUALITY_PRESETS = (
    {
        "key": "economy",
        "name": "용량 절약",
        "fps": 15,
        "max_w": 1280,
        "max_h": 720,
        "quality": 68,
        "resolution_text": "최대 1280×720 (720p)",
        "estimated_size": "약 10~40 MB/분",
        "recommended_for": "장시간 문서 작업, 정적인 화면, 전송용 기록",
        "description": "움직임이 적은 업무 화면을 작은 용량으로 오래 기록할 때 적합합니다.",
        "min_free_mb": 512,
    },
    {
        "key": "standard",
        "name": "표준 (권장)",
        "fps": 30,
        "max_w": 1920,
        "max_h": 1080,
        "quality": 82,
        "resolution_text": "최대 1920×1080 (FHD)",
        "estimated_size": "약 30~120 MB/분",
        "recommended_for": "일반 업무, 프로그램 사용 설명, 회의 자료",
        "description": "화질·부드러움·용량의 균형을 맞춘 기본 권장 품질입니다.",
        "min_free_mb": 1024,
    },
    {
        "key": "high",
        "name": "고화질",
        "fps": 30,
        "max_w": 2560,
        "max_h": 1440,
        "quality": 92,
        "resolution_text": "최대 2560×1440 (QHD)",
        "estimated_size": "약 60~220 MB/분",
        "recommended_for": "작은 글자, 도면, 표, 세부 화면 기록",
        "description": "프레임률은 안정적으로 유지하면서 작은 글자와 선명도를 우선합니다.",
        "min_free_mb": 1536,
    },
    {
        "key": "original",
        "name": "원본 선명",
        "fps": 30,
        "max_w": 3840,
        "max_h": 2160,
        "quality": 100,
        "resolution_text": "원본 픽셀 유지, 최대 3840×2160 (4K)",
        "estimated_size": "약 100~400 MB/분",
        "recommended_for": "고해상도 모니터, 확대 검토, 원본 보존",
        "description": "선택 영역을 확대하지 않고 원본 픽셀을 최대한 보존합니다.",
        "min_free_mb": 2048,
    },
    {
        "key": "ultra",
        "name": "최고 품질",
        "fps": 60,
        "max_w": 3840,
        "max_h": 2160,
        "quality": 100,
        "resolution_text": "원본 픽셀 유지, 최대 3840×2160 (4K)",
        "estimated_size": "약 180~700 MB/분",
        "recommended_for": "빠른 화면 전환, 마우스 움직임, 짧은 고품질 기록",
        "description": "60fps를 사용해 움직임을 가장 부드럽게 기록하지만 CPU·디스크 사용량이 큽니다.",
        "min_free_mb": 3072,
    },
)

def get_recording_quality_preset(key: Optional[str]) -> Dict[str, Any]:
    wanted = str(key or "standard").strip().lower()
    for preset in RECORDING_QUALITY_PRESETS:
        if preset["key"] == wanted:
            return dict(preset)
    return dict(next(p for p in RECORDING_QUALITY_PRESETS if p["key"] == "standard"))

def recording_quality_summary(key: Optional[str]) -> str:
    preset = get_recording_quality_preset(key)
    return (
        f"{preset['name']} · {preset['fps']}fps · {preset['resolution_text']} · "
        f"예상 {preset['estimated_size']}"
    )

class RecordingQualityDialog(QDialog):
    """Topmost profile chooser displayed before the selection overlay is hidden."""

    def __init__(self, settings: Settings, parent=None):
        super().__init__(parent)
        self.settings = settings
        self.setWindowTitle("Sunrise Capture - 녹화 품질 선택")
        self.setProperty("sunrise_click_safe_popup", True)
        self.setWindowFlags(self.windowFlags() | Qt.WindowStaysOnTopHint)
        self.setWindowModality(Qt.ApplicationModal)
        self.setMinimumSize(650, 470)
        self.resize(700, 500)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(18, 16, 18, 16)
        layout.setSpacing(10)

        title = QLabel("녹화 품질을 선택하세요")
        title.setStyleSheet("font-size: 14pt; font-weight: 900; color: #0f172a;")
        layout.addWidget(title)

        intro = QLabel(
            "프레임률·최대 해상도·예상 용량을 비교해 선택할 수 있습니다. "
            "선택한 품질은 다음 녹화에도 유지됩니다. 실제 파일 크기는 화면 움직임과 코덱 환경에 따라 달라집니다."
        )
        intro.setWordWrap(True)
        intro.setStyleSheet("color: #475569; line-height: 1.4;")
        layout.addWidget(intro)

        self.show_clicks_check = QCheckBox("녹화 영상에 마우스 클릭 위치 표시")
        self.show_clicks_check.setChecked(bool(getattr(settings, "recording_show_clicks", True)))
        self.show_clicks_check.setToolTip("Windows에서 마우스를 클릭하는 동안 녹화 영상에 원형 표시를 추가합니다.")
        layout.addWidget(self.show_clicks_check)

        self.preset_list = QListWidget()
        self.preset_list.setAlternatingRowColors(True)
        self.preset_list.setStyleSheet("""
            QListWidget { border: 1px solid #cbd5e1; border-radius: 8px; padding: 4px; background: #ffffff; }
            QListWidget::item { min-height: 36px; padding: 6px 8px; border-radius: 6px; }
            QListWidget::item:selected { background: #dbeafe; color: #0f172a; }
        """)
        current_key = str(getattr(settings, "recording_quality_preset", "standard") or "standard")
        current_row = 1
        for row, preset in enumerate(RECORDING_QUALITY_PRESETS):
            item = QListWidgetItem(
                f"{preset['name']}   |   {preset['fps']}fps   |   {preset['resolution_text']}   |   {preset['estimated_size']}"
            )
            item.setData(Qt.UserRole, preset["key"])
            item.setToolTip(preset["description"])
            self.preset_list.addItem(item)
            if preset["key"] == current_key:
                current_row = row
        self.preset_list.setCurrentRow(current_row)
        self.preset_list.currentRowChanged.connect(self._update_details)
        self.preset_list.itemDoubleClicked.connect(lambda _item: self.accept())
        layout.addWidget(self.preset_list, 1)

        self.detail_label = QLabel()
        self.detail_label.setWordWrap(True)
        self.detail_label.setMinimumHeight(88)
        self.detail_label.setStyleSheet(
            "background: #f8fafc; border: 1px solid #cbd5e1; border-radius: 8px; "
            "padding: 10px; color: #1e293b;"
        )
        layout.addWidget(self.detail_label)

        button_row = QHBoxLayout()
        button_row.addStretch(1)
        start_btn = QPushButton("이 품질로 녹화 시작")
        start_btn.setDefault(True)
        start_btn.clicked.connect(self.accept)
        cancel_btn = QPushButton("취소")
        cancel_btn.clicked.connect(self.reject)
        button_row.addWidget(start_btn)
        button_row.addWidget(cancel_btn)
        layout.addLayout(button_row)

        self._update_details(current_row)

    def selected_preset_key(self) -> str:
        item = self.preset_list.currentItem()
        return str(item.data(Qt.UserRole) if item is not None else "standard")

    def show_clicks_enabled(self) -> bool:
        return bool(self.show_clicks_check.isChecked())


    def _update_details(self, _row: int):
        preset = get_recording_quality_preset(self.selected_preset_key())
        self.detail_label.setText(
            f"<b>{preset['name']}</b><br>"
            f"• 프레임률: {preset['fps']}fps<br>"
            f"• 출력 해상도: {preset['resolution_text']}<br>"
            f"• 예상 파일 크기: {preset['estimated_size']}<br>"
            f"• 권장 용도: {preset['recommended_for']}<br>"
            f"• 설명: {preset['description']}"
        )

    def showEvent(self, event):
        super().showEvent(event)
        QTimer.singleShot(0, self._raise_and_focus)

    def _raise_and_focus(self):
        try:
            self.raise_()
            self.activateWindow()
            self.preset_list.setFocus(Qt.OtherFocusReason)
        except Exception as exc:
            log_error(f"nonfatal recording.py:221: {exc}")

def fit_recording_size(width: int, height: int, max_w: int = 3840, max_h: int = 2160) -> Tuple[int, int]:
    """Fit a selected region into a preset maximum without upscaling it."""
    width = max(2, int(width))
    height = max(2, int(height))
    max_w = max(2, int(max_w))
    max_h = max(2, int(max_h))
    scale = min(1.0, max_w / width, max_h / height)
    out_w = max(2, int(width * scale))
    out_h = max(2, int(height * scale))
    # Most MP4 encoders prefer even dimensions.
    out_w = max(2, out_w - (out_w % 2))
    out_h = max(2, out_h - (out_h % 2))
    return out_w, out_h

__all__ = ["RECORDING_QUALITY_PRESETS", "get_recording_quality_preset", "recording_quality_summary", "RecordingQualityDialog", "fit_recording_size"]
