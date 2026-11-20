from __future__ import annotations

from PySide6.QtWidgets import QDialog, QDialogButtonBox, QLabel, QTextEdit, QVBoxLayout
from ..._shared import APP_DISPLAY_NAME


class FirstRunGuideDialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle(f"{APP_DISPLAY_NAME} - 처음 사용 안내")
        self.setProperty("sunrise_click_safe_popup", True)
        self.resize(620, 500)

        layout = QVBoxLayout(self)
        title = QLabel("Sunrise Capture 간략 사용 안내")
        title.setStyleSheet("font-size: 15pt; font-weight: bold;")
        layout.addWidget(title)

        body = QTextEdit()
        body.setReadOnly(True)
        body.setHtml("""
        <h2>주요 기능</h2>
        <p><b>영역 캡처</b>: 화면을 드래그하면 즉시 캡처합니다.</p>
        <p><b>영역 지정 후 캡처</b>: 분리형 도구막대의 캡처 버튼으로 같은 위치를 반복 캡처합니다.</p>
        <p><b>JPG 바로 저장</b>: 지정 영역을 JPG로 바로 저장합니다.</p>
        <p><b>다중영역 캡처</b>: 여러 번호 영역을 한 번에 저장하며 설정에서 25~400% 출력 해상도를 직접 입력할 수 있습니다.</p>
        <p><b>영역 녹화</b>: 시작·중지 제어창은 녹화 영역 밖의 클릭 가능한 위치를 우선 사용합니다.</p>
        <p><b>스크롤 캡처</b>: 다른 모니터로 이동 가능한 선택창, 고정영역, 대상 조작, 사용자 지정 출력 해상도를 제공합니다.</p>
        <p><b>플로우 이미지</b>: 이동·확대·편집할 수 있으며 우클릭의 <b>모두 닫기</b>로 열린 플로우 창을 한 번에 닫습니다.</p>
        <p><b>반응형 화면</b>: 기능 카드와 모니터 버튼의 글자·아이콘이 실제 가용 공간에 맞춰 함께 조절됩니다.</p>

        <h2>기본 단축키</h2>
        <ul>
          <li>영역 캡처: Ctrl+Shift+F6</li>
          <li>영역 지정 후 캡처: Ctrl+Shift+F5</li>
          <li>전체 화면 캡처: Ctrl+Shift+F7</li>
          <li>활성 창 캡처: Ctrl+Shift+F8</li>
          <li>최근 캡처 플로우 표시: Ctrl+Shift+F9</li>
        </ul>

        <h2>설명서와 문제 해결</h2>
        <p>자세한 내용은 <b>설정/문의 → 설명서</b>에서 확인합니다. 기능이 남아 있으면 상태초기화를 실행하고, 반복 오류는 로그 기록과 진단 정보를 함께 확인합니다.</p>
        """)
        layout.addWidget(body, 1)

        buttons = QDialogButtonBox()
        open_manual_btn = buttons.addButton("상세 설명서 열기", QDialogButtonBox.ActionRole)
        ok_btn = buttons.addButton("확인", QDialogButtonBox.AcceptRole)
        open_manual_btn.clicked.connect(lambda: parent.open_manual() if parent else None)
        ok_btn.clicked.connect(self.accept)
        layout.addWidget(buttons)

__all__ = ["FirstRunGuideDialog"]
