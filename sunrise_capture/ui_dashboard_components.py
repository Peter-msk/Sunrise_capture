from __future__ import annotations

from PySide6.QtCore import QSize, Qt
from PySide6.QtGui import QFont
from PySide6.QtWidgets import (
    QComboBox,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

from .settings_widgets import ClickableCard
from .ui_icons import make_ui_icon, make_ui_pixmap
from .modules.ui.layout_metrics import (
    CAPTURE_CARD_ROW_HEIGHT,
    COMPACT_CARD_GAP,
    COMPACT_MONITOR_PANEL_MAX_HEIGHT,
    COMPACT_MONITOR_PANEL_MIN_HEIGHT,
    MONITOR_BUTTON_GAP,
    FEATURE_CARD_ROW_HEIGHT_4COL,
    FEATURE_CARD_ROW_HEIGHT_NARROW,
    compact_panel_height,
    resolve_monitor_button_layout,
    resolve_monitor_grid_layout,
)


PANEL_CARD_STYLE = "QFrame#PanelCard { background: #ffffff; border: 1px solid #d8e1ec; border-radius: 12px; }"
FEATURE_PANEL_STYLE = (
    "QFrame#CardPanelCard { background-color: #e4edf8; border: 1px solid #b8c7d9; border-radius: 13px; }"
)
RECENT_LIST_STYLE = "QListWidget#RecentList { background: transparent; border: 0; outline: none; } QListWidget#RecentList::item { border: 0; padding: 3px; }"


class ResponsiveMonitorButton(QPushButton):
    """Monitor capture button with a vector monitor icon and bounded scaling."""

    def __init__(self, title: str, detail: str, icon_name: str = "monitor", parent=None):
        super().__init__(parent)
        self._title = str(title)
        self._detail = str(detail)
        self._icon_name = str(icon_name or "monitor")
        self.setObjectName("MonitorButton")
        self.setText(f"{self._title}\n{self._detail}")
        self.setCursor(Qt.PointingHandCursor)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        self.setMinimumWidth(82)
        self.setMaximumWidth(16777215)
        self._apply_metrics()

    def _apply_metrics(self) -> None:
        metrics = resolve_monitor_button_layout(self.width())
        font = QFont(self.font())
        font.setPointSizeF(metrics.point_size)
        font.setWeight(QFont.Weight.DemiBold)
        self.setFont(font)
        self.setIcon(make_ui_icon(self._icon_name, "#1768e8", metrics.icon_size + 4))
        self.setIconSize(QSize(metrics.icon_size, metrics.icon_size))
        self.setMinimumHeight(metrics.minimum_height)
        self.setMaximumHeight(metrics.minimum_height + 8)

    def resizeEvent(self, event):
        self._apply_metrics()
        super().resizeEvent(event)


class AdaptiveMonitorButtonGrid(QWidget):
    """Content-driven monitor button grid with no reserved empty rows.

    Only the buttons that actually exist are laid out.  The grid wraps when the
    available width can no longer keep a readable button width, and its own
    height follows the resulting row count.
    """

    def __init__(self, parent=None):
        super().__init__(parent)
        self._buttons: list[ResponsiveMonitorButton] = []
        self._columns = 0
        self._layout = QGridLayout(self)
        self._layout.setContentsMargins(0, 0, 0, 0)
        self._layout.setHorizontalSpacing(MONITOR_BUTTON_GAP)
        self._layout.setVerticalSpacing(MONITOR_BUTTON_GAP)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        self.setMinimumHeight(0)
        self.setMaximumHeight(0)

    def clear_buttons(self) -> None:
        while self._layout.count():
            item = self._layout.takeAt(0)
            widget = item.widget()
            if widget is not None:
                widget.setParent(None)
                widget.deleteLater()
        self._buttons.clear()
        self._columns = 0
        self.setMinimumHeight(0)
        self.setMaximumHeight(0)
        self.updateGeometry()

    def replace_buttons(self, buttons: list[ResponsiveMonitorButton]) -> None:
        self.clear_buttons()
        self._buttons = list(buttons)
        for button in self._buttons:
            button.setParent(self)
        self._reflow(force=True)

    def _reflow(self, *, force: bool = False) -> None:
        count = len(self._buttons)
        row_height = max((button.minimumHeight() for button in self._buttons), default=58)
        metrics = resolve_monitor_grid_layout(self.width(), count, row_height=row_height)
        columns = metrics.columns
        if not force and columns == self._columns:
            return
        while self._layout.count():
            self._layout.takeAt(0)
        self._columns = columns
        if not count or columns <= 0:
            self.setMinimumHeight(0)
            self.setMaximumHeight(0)
            self.updateGeometry()
            return
        for index, button in enumerate(self._buttons):
            row, column = divmod(index, columns)
            self._layout.addWidget(button, row, column)
        for column in range(columns):
            self._layout.setColumnStretch(column, 1)
        self.setMinimumHeight(metrics.exact_height)
        self.setMaximumHeight(metrics.exact_height)
        self.updateGeometry()
        parent = self.parentWidget()
        if parent is not None:
            parent.updateGeometry()

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self._reflow()


def nav_button(owner, text: str, icon_name: str, page_name: str, checked: bool = False):
    btn = QPushButton(text)
    btn.setObjectName("NavButton")
    btn.setIcon(make_ui_icon(icon_name, "#f4f8ff", 22))
    btn.setIconSize(QSize(20, 20))
    btn.setCheckable(True)
    btn.setChecked(checked)
    btn.setMinimumHeight(46)
    btn.setCursor(Qt.PointingHandCursor)
    btn.clicked.connect(lambda: owner.switch_dashboard_page(page_name))
    return btn


def section_header(title: str, hint: str = ""):
    row = QHBoxLayout()
    row.setSpacing(8)
    t = QLabel(title)
    t.setObjectName("SectionTitle")
    row.addWidget(t)
    row.addStretch(1)
    if hint:
        h = QLabel(hint)
        h.setObjectName("TinyHint")
        row.addWidget(h)
    return row


def panel_card(max_width: int | None = None, fill_vertical: bool = False, object_name: str = "PanelCard"):
    frame = QFrame()
    frame.setObjectName(object_name)
    if object_name == "PanelCard":
        frame.setStyleSheet(PANEL_CARD_STYLE)
    vertical_policy = QSizePolicy.Expanding if fill_vertical else QSizePolicy.Minimum
    if max_width:
        frame.setMaximumWidth(max_width)
        frame.setSizePolicy(QSizePolicy.Maximum, vertical_policy)
    else:
        frame.setSizePolicy(QSizePolicy.Expanding, vertical_policy)
    layout = QVBoxLayout(frame)
    layout.setContentsMargins(12, 10, 12, 10)
    layout.setSpacing(8)
    return frame, layout


def feature_panel_card(fill_vertical: bool = False):
    frame, layout = panel_card(fill_vertical=fill_vertical, object_name="CardPanelCard")
    frame.setStyleSheet(FEATURE_PANEL_STYLE)
    return frame, layout


def cards_panel(cards, columns=3, fill_vertical: bool = False):
    gap = 10
    row_count = max(1, (len(cards) + columns - 1) // columns)
    frame, layout = feature_panel_card(fill_vertical=fill_vertical)
    grid = QGridLayout()
    grid.setContentsMargins(0, 0, 0, 0)
    grid.setHorizontalSpacing(gap)
    grid.setVerticalSpacing(10)
    for idx, (icon, color, title, desc, slot) in enumerate(cards):
        row, col = idx // columns, idx % columns
        card = ClickableCard(title, desc, icon, color, slot)
        card.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        grid.addWidget(card, row, col)
    for col in range(max(1, columns)):
        grid.setColumnStretch(col, 1)
    base_row_height = FEATURE_CARD_ROW_HEIGHT_4COL if columns >= 4 else FEATURE_CARD_ROW_HEIGHT_NARROW
    for row in range(row_count):
        grid.setRowMinimumHeight(row, base_row_height)
        grid.setRowStretch(row, 1 if fill_vertical else 0)
    layout.addLayout(grid, 1 if fill_vertical else 0)
    return frame


def compact_cards_panel(cards, columns=4, row_height=CAPTURE_CARD_ROW_HEIGHT):
    columns = max(1, int(columns))
    gap = COMPACT_CARD_GAP
    row_count = max(1, (len(cards) + columns - 1) // columns)
    frame, layout = feature_panel_card(fill_vertical=False)
    layout.setContentsMargins(0, 0, 0, 0)
    layout.setSpacing(0)
    frame.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
    frame.setStyleSheet("QFrame#CardPanelCard { background: transparent; border: 0; }")
    grid = QGridLayout()
    grid.setContentsMargins(0, 0, 0, 0)
    grid.setHorizontalSpacing(gap)
    grid.setVerticalSpacing(gap)
    panel_height = compact_panel_height(row_count, row_height, gap)
    frame.setMinimumHeight(panel_height)
    frame.setMaximumHeight(panel_height)
    for idx, (icon, color, title, desc, slot) in enumerate(cards):
        row, col = idx // columns, idx % columns
        card = ClickableCard(title, desc, icon, color, slot, compact=True)
        card.setMinimumHeight(row_height)
        card.setMaximumHeight(row_height)
        card.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        grid.addWidget(card, row, col)
    for col in range(columns):
        grid.setColumnStretch(col, 1)
    for row in range(row_count):
        grid.setRowMinimumHeight(row, row_height)
        grid.setRowStretch(row, 0)
    layout.addLayout(grid)
    return frame


def capture_cards_panel(cards):
    return compact_cards_panel(cards, columns=4, row_height=CAPTURE_CARD_ROW_HEIGHT)


def monitor_panel(owner, compact: bool = False):
    mon_panel, mon_layout = panel_card()
    if compact:
        mon_panel.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        # The monitor panel is content-driven.  It starts at one-row height and
        # grows only when the detected monitor buttons actually wrap.
        mon_panel.setMinimumHeight(COMPACT_MONITOR_PANEL_MIN_HEIGHT)
        mon_panel.setMaximumHeight(COMPACT_MONITOR_PANEL_MAX_HEIGHT)
        mon_layout.setContentsMargins(11, 6, 11, 7)
        mon_layout.setSpacing(5)
    top = QHBoxLayout()
    top.setSpacing(8)
    title_icon = QLabel()
    title_icon.setObjectName("MonitorPanelIcon")
    title_icon.setPixmap(make_ui_pixmap("monitor", 20, "#1768e8"))
    title_icon.setFixedSize(22, 22)
    title_icon.setAlignment(Qt.AlignCenter)
    top.addWidget(title_icon)
    title = QLabel("모니터 선택")
    title.setObjectName("SectionTitle")
    top.addWidget(title)
    owner.monitor_count_label = QLabel("감지된 모니터: 확인 중")
    owner.monitor_count_label.setObjectName("TinyHint")
    top.addWidget(owner.monitor_count_label)
    top.addStretch(1)
    refresh_btn = QPushButton("↻")
    refresh_btn.setObjectName("BannerIconButton")
    refresh_btn.setToolTip("모니터 다시 검색")
    refresh_btn.setCursor(Qt.PointingHandCursor)
    refresh_btn.clicked.connect(owner.refresh_monitors)
    top.addWidget(refresh_btn)
    mon_layout.addLayout(top)
    owner.monitor_buttons_grid = AdaptiveMonitorButtonGrid(mon_panel)
    mon_layout.addWidget(owner.monitor_buttons_grid)
    owner.monitor_panel_widget = mon_panel
    return mon_panel


def scrollable_page(page: QWidget, *, content_packed: bool = False):
    area = QScrollArea()
    area.setObjectName("PageScrollArea")
    area.setWidgetResizable(True)
    area.setFrameShape(QFrame.NoFrame)
    area.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
    area.setVerticalScrollBarPolicy(Qt.ScrollBarAsNeeded)
    area.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
    vertical_policy = QSizePolicy.Minimum if content_packed else QSizePolicy.Expanding
    page.setSizePolicy(QSizePolicy.Expanding, vertical_policy)
    area.setWidget(page)
    return area


def recent_preview_panel(owner, title="최근 캡처/저장", limit_hint="최근 20개 항목을 미리보기로 표시합니다."):
    panel, layout = panel_card(fill_vertical=True)
    top = QHBoxLayout()
    t = QLabel(title)
    t.setObjectName("SectionTitle")
    top.addWidget(t)
    top.addStretch(1)
    folder_btn = QPushButton("저장 폴더 열기")
    folder_btn.setObjectName("SecondaryButton")
    folder_btn.setCursor(Qt.PointingHandCursor)
    folder_btn.clicked.connect(owner.open_save_folder)
    top.addWidget(folder_btn)
    layout.addLayout(top)
    hint = QLabel(limit_hint)
    hint.setObjectName("TinyHint")
    layout.addWidget(hint)

    filter_row = QHBoxLayout()
    filter_row.setSpacing(7)
    owner.recent_search_input = QLineEdit()
    owner.recent_search_input.setPlaceholderText("파일명·경로 검색")
    owner.recent_search_input.setClearButtonEnabled(True)
    owner.recent_search_input.textChanged.connect(owner.refresh_recent_filter)
    filter_row.addWidget(owner.recent_search_input, 1)
    owner.recent_filter_combo = QComboBox()
    owner.recent_filter_combo.addItems(["전체", "저장 파일", "메모리 캡처"])
    owner.recent_filter_combo.currentTextChanged.connect(owner.refresh_recent_filter)
    filter_row.addWidget(owner.recent_filter_combo)
    remove_selected = QPushButton("선택 목록 제거")
    remove_selected.setObjectName("SecondaryButton")
    remove_selected.setToolTip("파일 자체는 삭제하지 않고 최근 목록에서만 제거합니다.")
    remove_selected.clicked.connect(owner.remove_selected_recent_items)
    filter_row.addWidget(remove_selected)
    save_selected = QPushButton("메모리 선택 저장")
    save_selected.setObjectName("SecondaryButton")
    save_selected.clicked.connect(owner.save_selected_recent_items)
    filter_row.addWidget(save_selected)
    layout.addLayout(filter_row)

    lst = QListWidget()
    lst.setObjectName("RecentList")
    lst.setStyleSheet(RECENT_LIST_STYLE)
    lst.setSpacing(5)
    lst.setSelectionMode(QListWidget.SelectionMode.ExtendedSelection)
    lst.setMinimumHeight(380)
    lst.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
    lst.setContextMenuPolicy(Qt.CustomContextMenu)
    lst.customContextMenuRequested.connect(owner.show_recent_context_menu)
    lst.itemDoubleClicked.connect(owner.open_recent_item)
    layout.addWidget(lst, 1)
    return panel, lst


__all__ = [
    "cards_panel", "capture_cards_panel", "compact_cards_panel",
    "feature_panel_card", "monitor_panel", "nav_button", "panel_card",
    "recent_preview_panel", "scrollable_page", "section_header",
    "ResponsiveMonitorButton", "AdaptiveMonitorButtonGrid",
]
