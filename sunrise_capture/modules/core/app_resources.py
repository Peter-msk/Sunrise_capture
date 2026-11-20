from __future__ import annotations

import logging
import os
import sys
from pathlib import Path
from typing import List

from PySide6.QtCore import QTimer, Qt
from PySide6.QtGui import QIcon
from PySide6.QtWidgets import QDialog, QDialogButtonBox, QTextEdit, QVBoxLayout

from ..._shared import APP_DISPLAY_NAME, APP_NAME, ORG_NAME
from .atomic_io import atomic_write_text
from .group_paths import app_data_path, migrate_legacy_appdata

_LOGGER = logging.getLogger(__name__)

def app_data_dir() -> Path:
    return app_data_path()

def default_capture_dir() -> Path:
    return Path.home() / "Pictures" / APP_DISPLAY_NAME

def ensure_dirs():
    # Run before settings/control/cache reads; original locations remain untouched.
    migrate_legacy_appdata()
    (app_data_dir() / "logs").mkdir(parents=True, exist_ok=True)
    default_capture_dir().mkdir(parents=True, exist_ok=True)

from .resource_paths import resource_candidates, resource_path

def app_icon() -> QIcon:
    """
    공식 SC 모노그램 아이콘을 반환합니다.

    런타임 창/트레이 아이콘은 공식 Sunrise Capture 아이콘만 사용합니다.
    설치 폴더 루트와 PyInstaller bundled resource를 순서대로 확인합니다.
    """
    candidates: List[Path] = []
    names = (
        "assets/sunrise_capture_official_icon.ico",
        "assets/sunrise_capture_official_icon.png",
    )
    if getattr(sys, "frozen", False):
        try:
            exe_dir = Path(sys.executable).resolve().parent
            for name in names:
                candidates.append(exe_dir / name)
        except Exception:
            pass
    for name in names:
        candidates.append(resource_path(name))
    seen = set()
    for p in candidates:
        try:
            key = str(p).lower()
            if key in seen:
                continue
            seen.add(key)
            if p.exists():
                icon = QIcon(str(p))
                if not icon.isNull():
                    return icon
        except Exception:
            pass
    return QIcon()

EMBEDDED_USER_MANUAL_HTML = r"""<!doctype html><html lang="ko"><head><meta charset="utf-8"><title>Sunrise Capture 4.2.2 사용자 설명서</title>
<style>body{font-family:"Malgun Gothic",sans-serif;line-height:1.65;margin:28px;color:#1f2937}h1,h2{color:#0f3b66}.notice{padding:12px 14px;background:#f3f7fb;border:1px solid #d8e4ef;border-radius:8px}</style></head><body>
<h1>Sunrise Capture 4.2.2 사용자 설명서</h1><p class="notice">현재 4.2.2 기능 기준 설명서입니다. OCR 및 개인정보 자동 가림 기능은 포함하지 않으며 수동 모자이크 도구는 유지합니다.</p>
<h2>주요 기능</h2><ul><li>영역/반복/JPG/전체화면/활성창/전후 화면 비교</li><li>다중영역 캡처와 템플릿</li><li>스크롤 캡처와 고정영역·대상 조작</li><li>플로우 이미지 표시·편집·저장·모두 닫기</li><li>펜·형광펜·도형·화살표·텍스트·번호 마커·수동 모자이크 편집</li><li>도형·선·화살표 실선/점선, 형광펜 투명도 0~100% 조절</li><li>편집 팝업 최대화, 화면 맞춤, 5%~400% 확대·축소, 원본 크기</li><li>영역 녹화, 품질 선택, 일시정지/계속, 클릭 표시, MP4 저장</li><li>최근 항목 검색·필터·다중선택·재편집</li><li>비정상 종료 후 복구 가능한 작업 복구</li></ul>
<h2>기본 흐름</h2><p>기능 선택 → 화면/영역 지정 → 캡처 또는 녹화 → 필요한 경우 편집 → 저장·복사·플로우·최근 항목 활용</p>
<h2>편집 화면</h2><p>편집 팝업 제목 표시줄을 더블클릭하거나 <b>창 최대화</b> 버튼으로 창을 최대화·복원할 수 있습니다. 보기·스타일 줄은 도구 선택줄과 분리되어 항상 표시됩니다. 세로로 길거나 가로로 넓은 캡처는 <b>화면 맞춤</b>으로 전체 이미지를 표시하고, <b>축소</b>/<b>확대</b> 또는 <code>Ctrl+-</code>/<code>Ctrl+=</code>로 배율을 조정합니다. <b>원본 100%</b> 또는 <code>Ctrl+0</code>은 100%로 돌아갑니다. 사각형·원·선·화살표는 <b>선 스타일</b>에서 실선 또는 점선을 고르고, 형광펜은 <b>투명도</b>를 0~100%로 직접 조절합니다. 배율은 표시만 변경하며 적용·저장 이미지는 원본 해상도를 유지합니다.</p>
<h2>지원 환경</h2><p>Windows 10/11 64비트, 설치형 Setup EXE, 제품 버전 4.2.2</p>
</body></html>
"""

def user_manual_path() -> Path:
    """
    설명서는 실행파일 내부에 포함된 HTML을 우선 사용합니다.
    설치 폴더의 docs 파일이 없어도 항상 AppData에 설명서를 생성해 열 수 있습니다.
    """
    embedded = app_data_dir() / "SunriseCapture_UserManual.html"
    try:
        atomic_write_text(embedded, EMBEDDED_USER_MANUAL_HTML)
        return embedded
    except Exception:
        _LOGGER.warning("embedded manual write failed", exc_info=True)

    # AppData 쓰기에 실패한 경우에만 패키징된 docs 리소스를 보조 경로로 사용합니다.
    for rel in [
        "docs/SunriseCapture_UserManual.html",
        "docs/SunriseCapture_UserManual.md",
        "docs/SunriseCapture_UserManual.txt",
    ]:
        p = resource_path(rel)
        if p.exists():
            return p

    return embedded

def show_user_manual_dialog(parent=None):
    """
    Windows의 .html 파일 연결/기본 브라우저 설정이 깨져 있어도 설명서를 열 수 있도록
    외부 실행 연결을 전혀 사용하지 않는
    내장 Qt 설명서 창을 표시합니다.
    """
    dialog = QDialog(parent)
    dialog.setWindowTitle(f"{APP_DISPLAY_NAME} 사용 설명서")
    dialog.setWindowIcon(app_icon())
    dialog.resize(820, 600)
    dialog.setWindowFlag(Qt.WindowStaysOnTopHint, True)
    dialog.setWindowModality(Qt.ApplicationModal if parent is not None else Qt.NonModal)

    layout = QVBoxLayout(dialog)
    viewer = QTextEdit(dialog)
    viewer.setReadOnly(True)
    viewer.setHtml(EMBEDDED_USER_MANUAL_HTML)
    viewer.setMinimumSize(680, 500)
    layout.addWidget(viewer)

    buttons = QDialogButtonBox(QDialogButtonBox.Close, dialog)
    close_btn = buttons.button(QDialogButtonBox.Close)
    if close_btn is not None:
        close_btn.setText("닫기")
    buttons.rejected.connect(dialog.reject)
    layout.addWidget(buttons)

    def _activate():
        try:
            dialog.raise_()
            dialog.activateWindow()
        except Exception:
            pass

    QTimer.singleShot(0, _activate)
    dialog.exec()

__all__ = ["app_data_dir", "default_capture_dir", "ensure_dirs", "resource_candidates", "resource_path", "app_icon", "user_manual_path", "show_user_manual_dialog"]
