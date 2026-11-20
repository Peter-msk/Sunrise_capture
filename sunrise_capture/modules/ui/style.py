from __future__ import annotations

from PySide6.QtWidgets import QApplication

def apply_global_button_style(app: QApplication):
    """
    제품 전체에 필요한 최소 foundation만 적용합니다.

    버튼·카드·메뉴의 색상, border, padding은 각 화면 또는 컴포넌트의
    로컬 style owner가 결정합니다. 여기에서 QPushButton 전체를 꾸미면
    대시보드의 수정이 편집기·설정창·메시지 상자까지 전파될 수 있습니다.
    """
    app.setStyleSheet("QApplication { font-family: '맑은 고딕'; }")

__all__ = ["apply_global_button_style"]
