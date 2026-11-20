from __future__ import annotations

from PySide6.QtCore import QSize, Qt
from PySide6.QtGui import QPixmap
from PySide6.QtWidgets import QFrame, QHBoxLayout, QLabel, QPushButton, QSizePolicy, QStackedWidget, QVBoxLayout, QWidget

from ._shared import APP_VERSION
from .core import resource_path
from .ui_dashboard_components import nav_button
from .ui_dashboard_footer import build_dashboard_footer
from .ui_dashboard_pages import build_dashboard_pages
from .ui_dashboard_style import DASHBOARD_STYLE
from .ui_icons import make_ui_icon
from .modules.ui.layout_metrics import (
    BRAND_TITLE_MIN_WIDTH,
    DASHBOARD_MIN_HEIGHT,
    DASHBOARD_MIN_WIDTH,
    DASHBOARD_WINDOW_HEIGHT,
    DASHBOARD_WINDOW_WIDTH,
    SIDEBAR_WIDTH,
)

def build_main_window_ui(self):
    """Build the image-aligned dashboard without changing capture workflows.

    The layout keeps the existing five-page navigation, notice/update data
    bindings, PageScrollArea safety container, 4 x 2 capture grid, detached
    area workflow architecture, official Sunrise Capture icon, and the
    automatic feature-description rotator.
    """
    self.resize(DASHBOARD_WINDOW_WIDTH, DASHBOARD_WINDOW_HEIGHT)
    self.setMinimumSize(DASHBOARD_MIN_WIDTH, DASHBOARD_MIN_HEIGHT)

    central = QWidget()
    central.setObjectName("CentralRoot")
    root = QHBoxLayout(central)
    root.setContentsMargins(0, 0, 0, 0)
    root.setSpacing(0)

    # Dashboard stylesheet belongs to the dashboard root only.  Applying it to
    # MainWindow would also style child dialogs such as the image editor.
    central.setStyleSheet(DASHBOARD_STYLE)


    sidebar = QFrame()
    sidebar.setObjectName("Sidebar")
    sidebar.setFixedWidth(SIDEBAR_WIDTH)
    side = QVBoxLayout(sidebar)
    side.setContentsMargins(11, 20, 11, 12)
    side.setSpacing(6)

    brand_icon = QLabel()
    brand_icon.setFixedSize(104, 104)
    brand_icon.setAlignment(Qt.AlignCenter)
    brand_pixmap = QPixmap(str(resource_path("assets/sunrise_capture_official_icon.png")))
    if not brand_pixmap.isNull():
        brand_icon.setPixmap(brand_pixmap.scaled(96, 96, Qt.KeepAspectRatio, Qt.SmoothTransformation))
    else:
        brand_icon.setText("SC")
        brand_icon.setStyleSheet("font-size: 24pt; color: white; font-weight: 900;")
    side.addWidget(brand_icon, 0, Qt.AlignHCenter)

    brand_title = QLabel("SUNRISE\nCAPTURE")
    brand_title.setObjectName("BrandTitle")
    brand_title.setAlignment(Qt.AlignCenter)
    brand_title.setMinimumWidth(BRAND_TITLE_MIN_WIDTH)
    brand_title.setWordWrap(True)
    side.addWidget(brand_title)
    side.addSpacing(30)

    self.nav_buttons = {}
    self.nav_buttons["notice"] = nav_button(self, "공지사항", "megaphone", "notice")
    self.nav_buttons["home"] = nav_button(self, "홈", "home", "home", True)
    self.nav_buttons["capture"] = nav_button(self, "캡처", "camera", "capture")
    self.nav_buttons["recent"] = nav_button(self, "최근 항목", "clock", "recent")
    self.nav_buttons["settings"] = nav_button(self, "설정/문의", "settings", "settings")
    for key in ("notice", "home", "capture", "recent", "settings"):
        side.addWidget(self.nav_buttons[key])
    side.addStretch(1)
    version_label = QLabel(f"Sunrise Capture  v{APP_VERSION}")
    version_label.setObjectName("SidebarVersion")
    side.addWidget(version_label)
    copyright_label = QLabel("© Sunrise Group All rights reserved.")
    copyright_label.setObjectName("SidebarCopyright")
    copyright_label.setWordWrap(True)
    side.addWidget(copyright_label)
    root.addWidget(sidebar)

    content = QFrame()
    content.setObjectName("ContentPane")
    content_layout = QVBoxLayout(content)
    content_layout.setContentsMargins(16, 12, 16, 10)
    content_layout.setSpacing(9)

    header = QHBoxLayout()
    header.setSpacing(10)
    header_text = QVBoxLayout()
    header_text.setSpacing(1)
    self.page_title_label = QLabel("홈")
    self.page_title_label.setObjectName("HeroTitle")
    self.page_subtitle_label = QLabel("자주 사용하는 화면 캡처 기능을 빠르게 실행하세요.")
    self.page_subtitle_label.setObjectName("HeroSubtitle")
    header_text.addWidget(self.page_title_label)
    header_text.addWidget(self.page_subtitle_label)
    header.addLayout(header_text, 1)
    settings_header_btn = QPushButton("설정/문의")
    settings_header_btn.setObjectName("HeaderSettingsButton")
    settings_header_btn.setIcon(make_ui_icon("settings", "#334155", 18))
    settings_header_btn.setIconSize(QSize(16, 16))
    settings_header_btn.setCursor(Qt.PointingHandCursor)
    settings_header_btn.clicked.connect(lambda: self.switch_dashboard_page("settings"))
    header.addWidget(settings_header_btn, 0, Qt.AlignTop)
    content_layout.addLayout(header)

    self.notice_banner = QFrame()
    self.notice_banner.setObjectName("NoticeStripContainer")
    notice_strip_layout = QHBoxLayout(self.notice_banner)
    notice_strip_layout.setContentsMargins(0, 0, 0, 0)
    notice_strip_layout.setSpacing(9)

    notice_card = QFrame()
    notice_card.setObjectName("NoticeBanner")
    notice_card_layout = QHBoxLayout(notice_card)
    notice_card_layout.setContentsMargins(11, 7, 9, 7)
    notice_card_layout.setSpacing(8)
    notice_icon_label = QLabel("ⓘ")
    notice_icon_label.setObjectName("NoticeTitle")
    notice_card_layout.addWidget(notice_icon_label)
    self.notice_title_label = QLabel("공지사항")
    self.notice_title_label.setObjectName("NoticeTitle")
    notice_card_layout.addWidget(self.notice_title_label)
    self.notice_message_label = QLabel("프로그램 시작 시 최신 공지사항을 확인합니다.")
    self.notice_message_label.setObjectName("NoticeText")
    self.notice_message_label.setWordWrap(False)
    self.notice_message_label.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Preferred)
    notice_card_layout.addWidget(self.notice_message_label, 1)
    notice_more = QPushButton("더보기  ›")
    notice_more.setObjectName("BannerTextButton")
    notice_more.clicked.connect(lambda: self.switch_dashboard_page("notice"))
    notice_card_layout.addWidget(notice_more)
    notice_strip_layout.addWidget(notice_card, 3)

    update_card = QFrame()
    update_card.setObjectName("UpdateBanner")
    update_card_layout = QHBoxLayout(update_card)
    update_card_layout.setContentsMargins(11, 7, 9, 7)
    update_card_layout.setSpacing(8)
    update_icon = QLabel("ⓘ")
    update_icon.setObjectName("UpdateTitle")
    update_card_layout.addWidget(update_icon)
    update_title = QLabel("업데이트")
    update_title.setObjectName("UpdateTitle")
    update_card_layout.addWidget(update_title)
    update_dot = QLabel("●")
    update_dot.setObjectName("UpdateTitle")
    update_card_layout.addWidget(update_dot)
    update_text = QLabel("최신 버전 확인")
    update_text.setObjectName("UpdateText")
    update_card_layout.addWidget(update_text, 1)
    update_version = QLabel(f"v{APP_VERSION}")
    update_version.setObjectName("UpdateVersion")
    update_card_layout.addWidget(update_version)
    self.notice_update_btn = QPushButton("확인")
    self.notice_update_btn.setObjectName("BannerTextButton")
    self.notice_update_btn.clicked.connect(self.check_for_updates)
    update_card_layout.addWidget(self.notice_update_btn)
    self.notice_refresh_btn = QPushButton("↻")
    self.notice_refresh_btn.setObjectName("BannerIconButton")
    self.notice_refresh_btn.setToolTip("공지사항 새로고침")
    self.notice_refresh_btn.clicked.connect(lambda: self.refresh_notices(show_message=True))
    update_card_layout.addWidget(self.notice_refresh_btn)
    notice_strip_layout.addWidget(update_card, 2)
    content_layout.addWidget(self.notice_banner)

    workspace_frame = QFrame()
    workspace_frame.setObjectName("WorkspaceFrame")
    workspace_layout = QVBoxLayout(workspace_frame)
    workspace_layout.setContentsMargins(0, 0, 0, 0)
    workspace_layout.setSpacing(8)
    self.workspace_layout = workspace_layout
    content_layout.addWidget(workspace_frame, 1)

    self.page_stack = QStackedWidget()

    build_dashboard_pages(self)

    workspace_layout.addWidget(self.page_stack, 1)
    self.workspace_page_stack_index = workspace_layout.indexOf(self.page_stack)

    build_dashboard_footer(self, workspace_layout, content_layout)

    root.addWidget(content, 1)
    self.setCentralWidget(central)
    self._page_headers = {
        "notice": ("공지사항", "운영 공지와 최신 업데이트 안내를 확인하세요."),
        "home": ("홈", "자주 사용하는 화면 캡처 기능을 빠르게 실행하세요."),
        "capture": ("캡처", "원하는 화면을 쉽고 빠르게 캡처하거나 녹화하세요."),
        "recent": ("최근 항목", "최근 캡처와 저장 파일을 한곳에서 관리하세요."),
        "settings": ("설정/문의", "환경 설정, 설명서, 진단 및 문의 기능을 관리하세요."),
    }
    self._setup_footer_tip_rotator()
    self._refresh_storage_status()
    self.refresh_monitors()
    self.switch_dashboard_page("home")
    self._refresh_recent_views()


__all__ = ["build_main_window_ui"]
