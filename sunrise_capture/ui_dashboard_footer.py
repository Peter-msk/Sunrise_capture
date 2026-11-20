from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QFrame, QHBoxLayout, QLabel, QPushButton, QVBoxLayout

from .ui_icons import FeatureIconLabel

def build_dashboard_footer(self, workspace_layout, content_layout) -> None:
    footer_frame = QFrame()
    footer_frame.setObjectName("FooterTipFrame")
    footer_frame.setMinimumHeight(82)
    footer_frame.setMaximumHeight(96)
    footer_layout = QHBoxLayout(footer_frame)
    footer_layout.setContentsMargins(14, 9, 14, 9)
    footer_layout.setSpacing(13)
    self.footer_feature_icon = FeatureIconLabel("영역 캡처", "#1768e8")
    self.footer_feature_icon.setObjectName("FooterFeatureIcon")
    self.footer_feature_icon.setFixedSize(58, 58)
    self.footer_feature_icon.setAlignment(Qt.AlignCenter)
    footer_layout.addWidget(self.footer_feature_icon, 0, Qt.AlignVCenter)
    footer_text = QVBoxLayout()
    footer_text.setSpacing(2)
    self.footer_feature_title = QLabel("영역 캡처")
    self.footer_feature_title.setObjectName("FooterFeatureTitle")
    self.footer_feature_desc = QLabel("필요한 영역을 자유롭게 지정하여 원하는 부분을 빠르고 정확하게 캡처할 수 있습니다.")
    self.footer_feature_desc.setObjectName("FooterFeatureDesc")
    self.footer_feature_desc.setWordWrap(True)
    footer_text.addWidget(self.footer_feature_title)
    footer_text.addWidget(self.footer_feature_desc)
    footer_layout.addLayout(footer_text, 1)
    self.footer_tip_dots = QLabel()
    self.footer_tip_dots.setObjectName("FooterProgressDots")
    self.footer_tip_dots.setAlignment(Qt.AlignCenter)
    self.footer_tip_dots.setMinimumWidth(126)
    footer_layout.addWidget(self.footer_tip_dots, 0, Qt.AlignVCenter)
    workspace_layout.addWidget(footer_frame)
    self.footer_tip_frame = footer_frame
    self.workspace_tail_stretch_index = workspace_layout.count()
    workspace_layout.addStretch(1)

    storage_footer = QFrame()
    storage_footer.setObjectName("StorageFooter")
    storage_layout = QHBoxLayout(storage_footer)
    storage_layout.setContentsMargins(8, 7, 2, 0)
    storage_layout.setSpacing(10)
    storage_icon = QLabel("□")
    storage_icon.setObjectName("StorageLabel")
    storage_layout.addWidget(storage_icon)
    self.save_folder_label = QLabel()
    self.save_folder_label.setObjectName("StorageLabel")
    self.save_folder_label.setTextInteractionFlags(Qt.TextSelectableByMouse)
    storage_layout.addWidget(self.save_folder_label, 1)
    divider = QLabel("│")
    divider.setObjectName("StorageLabel")
    storage_layout.addWidget(divider)
    self.last_saved_label = QLabel("마지막 저장: 없음")
    self.last_saved_label.setObjectName("StorageLabel")
    storage_layout.addWidget(self.last_saved_label)
    folder_open_btn = QPushButton("▭  폴더 열기")
    folder_open_btn.setObjectName("StorageButton")
    folder_open_btn.clicked.connect(self.open_save_folder)
    storage_layout.addWidget(folder_open_btn)
    content_layout.addWidget(storage_footer)



__all__ = ["build_dashboard_footer"]
