from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QFrame, QHBoxLayout, QLabel, QPushButton, QSizePolicy, QTextEdit, QVBoxLayout, QWidget

from .modules.ui.layout_metrics import CAPTURE_CARD_ROW_HEIGHT
from .ui_dashboard_components import (
    cards_panel,
    capture_cards_panel,
    compact_cards_panel,
    monitor_panel,
    recent_preview_panel,
    scrollable_page,
    section_header,
)

def build_dashboard_pages(self) -> None:
    notice_page = QWidget()
    notice_layout = QVBoxLayout(notice_page)
    notice_layout.setContentsMargins(0, 0, 0, 0)
    notice_layout.setSpacing(8)
    notice_panel = QFrame()
    notice_panel.setObjectName("PanelCard")
    notice_panel_layout = QVBoxLayout(notice_panel)
    notice_panel_layout.setContentsMargins(12, 12, 12, 12)
    notice_panel_layout.setSpacing(8)
    self.notice_page_title = QLabel("공지사항을 불러오는 중입니다.")
    self.notice_page_title.setObjectName("SectionTitle")
    self.notice_page_body = QTextEdit()
    self.notice_page_body.setObjectName("NoticeBody")
    self.notice_page_body.setReadOnly(True)
    self.notice_page_body.setMinimumHeight(330)
    self.notice_page_body.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
    self.notice_page_body.setPlainText("프로그램 시작 시 공지사항을 확인하고, 실행 중에는 기본 1시간 단위로 다시 확인합니다. 공지 내용이 바뀌면 Windows 알림을 1회 표시합니다.")
    notice_button_row = QHBoxLayout()
    notice_button_row.addStretch(1)
    notice_refresh = QPushButton("공지사항 새로고침")
    notice_refresh.setObjectName("SecondaryButton")
    notice_refresh.clicked.connect(lambda: self.refresh_notices(show_message=True))
    notice_update = QPushButton("업데이트 확인/진행")
    notice_update.setObjectName("PrimaryButton")
    notice_update.clicked.connect(self.check_for_updates)
    notice_button_row.addWidget(notice_refresh)
    notice_button_row.addWidget(notice_update)
    notice_panel_layout.addWidget(self.notice_page_title)
    notice_panel_layout.addWidget(self.notice_page_body, 1)
    notice_panel_layout.addLayout(notice_button_row)
    notice_layout.addWidget(notice_panel, 1)
    self.page_stack.addWidget(scrollable_page(notice_page))

    home_page = QWidget()
    home_layout = QVBoxLayout(home_page)
    home_layout.setContentsMargins(0, 0, 0, 0)
    home_layout.setSpacing(7)
    home_layout.addLayout(section_header("빠른 캡처", "기능별 독립 워크플로를 바로 실행합니다."))
    home_capture_cards = [
        ("▣", "#1768e8", "영역 캡처", "영역을 지정해 한 번에 캡처합니다.", self.capture_area),
        ("↻", "#1768e8", "영역 지정 후 캡처", "지정 영역을 유지하며 반복 캡처합니다.", self.capture_fixed_area),
        ("JPG", "#1768e8", "JPG 바로 저장", "지정 영역을 JPG 파일로 바로 저장합니다.", self.open_jpg_area_selector),
        ("▦", "#1768e8", "다중 영역 캡처", "여러 영역을 지정해 한 번에 캡처합니다.", self.open_multi_area_selector),
    ]
    home_layout.addWidget(compact_cards_panel(home_capture_cards, columns=4, row_height=CAPTURE_CARD_ROW_HEIGHT))
    home_layout.addLayout(section_header("녹화·고급 캡처", "화면 유형에 맞는 전용 기능입니다."))
    home_advanced_cards = [
        ("● REC", "#df2031", "영역 녹화", "선택 영역과 품질을 지정해 녹화합니다.", self.open_record_area_selector),
        ("↕", "#1768e8", "스크롤 캡처", "고정 메뉴는 한 번만, 본문은 자동 연결합니다.", self.open_scroll_capture),
        ("▭", "#1768e8", "전체 화면 캡처", "모든 화면을 한 번에 캡처합니다.", self.capture_fullscreen),
        ("⇄", "#1768e8", "전후 화면 비교", "같은 영역을 전후로 캡처해 변경점을 표시합니다.", self.open_before_after_capture),
    ]
    home_layout.addWidget(compact_cards_panel(home_advanced_cards, columns=4, row_height=CAPTURE_CARD_ROW_HEIGHT))
    self.page_stack.addWidget(scrollable_page(home_page))

    capture_page = QWidget()
    capture_layout = QVBoxLayout(capture_page)
    capture_layout.setContentsMargins(0, 0, 0, 0)
    capture_layout.setSpacing(8)
    capture_cards = [
        ("▣", "#1768e8", "영역 캡처", "영역을 지정해\n한 번에 캡처합니다.", self.capture_area),
        ("↻", "#1768e8", "영역 지정 후 캡처", "영역을 지정한 후\n반복해서 캡처합니다.", self.capture_fixed_area),
        ("JPG", "#1768e8", "JPG 바로 저장", "영역을 지정해\nJPG 파일로 바로 저장합니다.", self.open_jpg_area_selector),
        ("▦", "#1768e8", "다중 영역 캡처", "여러 영역을 지정해\n한 번에 캡처합니다.", self.open_multi_area_selector),
        ("● REC", "#df2031", "영역 녹화", "영역을 지정해\n화면을 녹화합니다.", self.open_record_area_selector),
        ("↕", "#1768e8", "스크롤 캡처", "고정영역과 본문을 나눠\n자동으로 연결합니다.", self.open_scroll_capture),
        ("▭", "#1768e8", "전체 화면 캡처", "모든 화면을\n한 번에 캡처합니다.", self.capture_fullscreen),
        ("⇄", "#1768e8", "전후 화면 비교", "변경 전후 같은 영역을\n비교합니다.", self.open_before_after_capture),
    ]
    capture_layout.setAlignment(Qt.AlignTop)
    self.capture_cards_panel_widget = capture_cards_panel(capture_cards)
    capture_layout.addWidget(self.capture_cards_panel_widget, 0)
    self.capture_monitor_panel_widget = monitor_panel(self, compact=True)
    capture_layout.addWidget(self.capture_monitor_panel_widget, 0)
    capture_page.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Minimum)
    self.capture_page_area = scrollable_page(capture_page, content_packed=True)
    self.page_stack.addWidget(self.capture_page_area)

    recent_page = QWidget()
    recent_layout = QVBoxLayout(recent_page)
    recent_layout.setContentsMargins(0, 0, 0, 0)
    recent_layout.setSpacing(7)
    recent_banner = QLabel("최근 항목을 더블클릭하거나 우클릭하여 열기·복사·편집·이름변경·삭제 작업을 실행할 수 있습니다.")
    recent_banner.setObjectName("PageBanner")
    recent_banner.setWordWrap(True)
    recent_layout.addWidget(recent_banner)
    recent_panel, self.recent_visual_list = recent_preview_panel(self, "최근 캡처/저장", "최근 20개 항목을 썸네일과 함께 표시합니다.")
    recent_layout.addWidget(recent_panel)
    self.page_stack.addWidget(scrollable_page(recent_page))

    settings_page = QWidget()
    settings_layout = QVBoxLayout(settings_page)
    settings_layout.setContentsMargins(0, 0, 0, 0)
    settings_layout.setSpacing(7)
    settings_cards = [
        ("⚙", "#1768e8", "설정/백업", "저장 위치, 파일명, 백업을 관리합니다.", self.open_settings),
        ("↑", "#1768e8", "업데이트", "최신 버전 확인 및 설치를 진행합니다.", self.check_for_updates),
        ("?", "#1768e8", "설명서", "주요 기능과 사용 방법을 확인합니다.", self.open_manual),
        ("↻", "#1768e8", "상태초기화", "임시 상태를 정리하고 초기화합니다.", self.reset_runtime_state),
        ("▤", "#1768e8", "로그 기록", "실행 로그와 오류 기록을 확인합니다.", self.open_logs_folder),
        ("＋", "#1768e8", "진단 정보", "환경 진단 정보를 저장합니다.", self.save_diagnostics),
        ("✉", "#1768e8", "문의", "오류 제보와 요청을 작성합니다.", self.open_contact_form),
        ("⧉", "#1768e8", "제출 방법", "문의 메일 정보를 복사합니다.", self.copy_contact_email),
    ]
    settings_layout.addWidget(cards_panel(settings_cards, columns=4, fill_vertical=True), 1)
    self.page_stack.addWidget(scrollable_page(settings_page))



__all__ = ["build_dashboard_pages"]
