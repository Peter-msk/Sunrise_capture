from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QDialog, QDialogButtonBox, QHBoxLayout, QLabel, QLineEdit,
    QListWidget, QListWidgetItem, QPushButton, QVBoxLayout,
)

from .modules.platform_windows.window_capture import WindowInfo, enumerate_visible_windows


class WindowCaptureDialog(QDialog):
    """Non-modal picker for capturing one explicitly selected visible window.

    Unlike the retired delay picker, it never captures the foreground window
    by accident and never blocks interaction with other applications.
    """

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("창 선택 캡처")
        self.setMinimumSize(520, 350)
        self.setWindowModality(Qt.NonModal)
        self.setModal(False)

        layout = QVBoxLayout(self)
        note = QLabel("캡처할 프로그램 창을 선택하세요. 지연시간 없이 선택한 창만 캡처합니다.")
        note.setWordWrap(True)
        layout.addWidget(note)

        search_row = QHBoxLayout()
        self.search_input = QLineEdit()
        self.search_input.setPlaceholderText("창 제목으로 검색")
        self.search_input.textChanged.connect(self._filter_windows)
        search_row.addWidget(self.search_input, 1)
        self.refresh_button = QPushButton("목록 새로고침")
        self.refresh_button.clicked.connect(self.refresh_windows)
        search_row.addWidget(self.refresh_button)
        layout.addLayout(search_row)

        self.window_list = QListWidget()
        self.window_list.itemSelectionChanged.connect(self._update_capture_button)
        self.window_list.itemDoubleClicked.connect(lambda _item: self._accept_selected())
        layout.addWidget(self.window_list, 1)

        self.status_label = QLabel("")
        self.status_label.setWordWrap(True)
        layout.addWidget(self.status_label)

        self.buttons = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        self.capture_button = self.buttons.button(QDialogButtonBox.Ok)
        self.capture_button.setText("선택한 창 캡처")
        self.buttons.button(QDialogButtonBox.Cancel).setText("취소")
        self.buttons.accepted.connect(self._accept_selected)
        self.buttons.rejected.connect(self.reject)
        layout.addWidget(self.buttons)
        self.refresh_windows()

    def refresh_windows(self) -> None:
        previous = self.selection()
        old_hwnd = int(previous.hwnd) if previous is not None else None
        self.window_list.clear()
        for info in enumerate_visible_windows():
            item = QListWidgetItem(info.title)
            item.setData(Qt.UserRole, info)
            item.setToolTip(info.title)
            self.window_list.addItem(item)
            if int(info.hwnd) == old_hwnd:
                self.window_list.setCurrentItem(item)
        self._filter_windows(self.search_input.text())

    def _filter_windows(self, query: str) -> None:
        text = str(query or "").strip().casefold()
        visible = 0
        for row in range(self.window_list.count()):
            item = self.window_list.item(row)
            match = text in item.text().casefold()
            item.setHidden(not match)
            if match:
                visible += 1
        current = self.window_list.currentItem()
        if current is not None and current.isHidden():
            self.window_list.clearSelection()
        self.status_label.setText(
            f"선택 가능한 창 {visible}개" if visible else "일치하는 창이 없습니다. 목록을 새로고침해 보세요."
        )
        self._update_capture_button()

    def _update_capture_button(self) -> None:
        self.capture_button.setEnabled(self.selection() is not None)

    def selection(self) -> WindowInfo | None:
        item = self.window_list.currentItem()
        if item is None or item.isHidden() or not item.isSelected():
            return None
        info = item.data(Qt.UserRole)
        return info if isinstance(info, WindowInfo) else None

    def _accept_selected(self) -> None:
        if self.selection() is not None:
            self.accept()


__all__ = ["WindowCaptureDialog"]
