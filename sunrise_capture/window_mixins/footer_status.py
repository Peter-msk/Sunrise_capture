from __future__ import annotations

from datetime import datetime
from pathlib import Path

from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QMessageBox

from .._shared import APP_DISPLAY_NAME, APP_VERSION
from ..core import ensure_valid_save_dir, log_error, save_settings


class FooterStatusMixin:
    def _footer_tip_messages(self):
        return [
            ("▣", "영역 캡처", "필요한 영역을 자유롭게 지정하여 원하는 부분을 빠르고 정확하게 캡처할 수 있습니다."),
            ("↻", "영역 지정 후 캡처", "고정 영역을 유지한 채 같은 위치를 반복해서 캡처할 수 있습니다."),
            ("JPG", "JPG 바로 저장", "선택 영역을 별도 편집 과정 없이 JPG 파일로 즉시 저장합니다."),
            ("▦", "다중 영역 캡처", "여러 개의 독립 영역을 지정하고 번호 순서대로 한 번에 저장합니다."),
            ("● REC", "영역 녹화", "원하는 영역과 녹화 품질을 선택해 화면 움직임을 영상으로 기록합니다."),
            ("↕", "스크롤 캡처", "선택창을 다른 모니터로 옮기고 고정·스크롤 영역을 나눈 뒤 반복해서 사용할 수 있습니다."),
            ("⚙", "설정/문의", "설명서, 로그, 진단 정보, 상태 초기화와 문의 기능을 한곳에서 제공합니다."),
        ]

    def _render_footer_tip(self):
        items = getattr(self, "_footer_tip_items", None) or []
        if not items:
            return
        index = int(getattr(self, "_footer_tip_index", 0)) % len(items)
        icon, title, desc = items[index]
        if hasattr(self, "footer_feature_icon"):
            # The footer uses the same semantic vector icon as the feature card.
            # It is repainted to the fixed 58x58 slot, so long labels such as
            # REC/JPG can never be inserted at their original unscaled size.
            self.footer_feature_icon.set_feature(title, "#df2031" if title == "영역 녹화" else "#1768e8")
        if hasattr(self, "footer_feature_title"):
            self.footer_feature_title.setText(title)
        if hasattr(self, "footer_feature_desc"):
            self.footer_feature_desc.setText(desc)
        if hasattr(self, "footer_tip_dots"):
            dots = []
            for item_index in range(len(items)):
                if item_index == index:
                    dots.append('<span style="color:#1768e8;">●</span>')
                else:
                    dots.append('<span style="color:#9daabd;">●</span>')
            self.footer_tip_dots.setText("&nbsp;&nbsp;".join(dots))

    def _setup_footer_tip_rotator(self):
        self._footer_tip_items = self._footer_tip_messages()
        self._footer_tip_index = 0
        self._render_footer_tip()
        self.footer_tip_timer = QTimer(self)
        self.footer_tip_timer.timeout.connect(self._advance_footer_tip)
        self.footer_tip_timer.start(7000)

    def _advance_footer_tip(self):
        items = getattr(self, "_footer_tip_items", None) or []
        if len(items) < 2:
            return
        self._footer_tip_index = (int(getattr(self, "_footer_tip_index", 0)) + 1) % len(items)
        self._render_footer_tip()

    def _refresh_storage_status(self):
        try:
            folder = ensure_valid_save_dir(self.settings)
            if hasattr(self, "save_folder_label"):
                self.save_folder_label.setText(f"저장 폴더   {folder}")
                self.save_folder_label.setToolTip(str(folder))
            if hasattr(self, "last_saved_label"):
                recent = None
                for candidate in getattr(self, "recent_paths", []) or []:
                    candidate = Path(candidate)
                    if candidate.exists():
                        recent = candidate
                        break
                if recent is None:
                    self.last_saved_label.setText("마지막 저장: 없음")
                else:
                    saved_at = datetime.fromtimestamp(recent.stat().st_mtime).strftime("%Y-%m-%d %H:%M:%S")
                    self.last_saved_label.setText(f"마지막 저장: {saved_at}")
                    self.last_saved_label.setToolTip(str(recent))
        except Exception as exc:
            log_error(f"storage footer refresh failed: {exc}")

    def _update_notice_lines_for_current_version(self):
        return [
            f"Sunrise Capture {APP_VERSION} 공지·스크롤 복구·입력 안정화",
            "공지사항 조회는 package_kind가 없는 구형 latest.json과 호환되며, 설치 업데이트 검증은 기존 보안 기준을 유지합니다.",
            "스크롤 도구막대가 선택·고정영역을 덮지 않도록 비중첩 배치하고, 대상 조작의 Windows 네이티브 입력 통과를 보강했습니다.",
            "자동 스크롤은 대상 창을 매 단계 다시 활성화하고 일시적인 무이동·정렬 실패를 재시도해 한 번만 움직이고 끝나는 현상을 줄였습니다.",
            "성공·취소·오류·부분 중지의 모든 종료 경로에서 세션을 명시적으로 해제하여 스크롤 캡처를 즉시 다시 실행할 수 있습니다.",
            "멀티모니터 이동·8방향 크기조절·고정영역 설정과 기존 편집·저장·빌드 보안 계약은 그대로 유지합니다.",
        ]

    def show_update_notice_if_needed(self):
        """새 앱 버전으로 업데이트된 뒤 최초 실행 시 변경 안내를 버전당 1회 표시합니다."""
        try:
            last_seen = str(getattr(self.settings, "last_update_notice_version", "") or "")
            if last_seen == APP_VERSION:
                return
            # 완전 첫 실행자는 간략 설명서가 먼저 뜨므로 업데이트 안내를 중복 표시하지 않습니다.
            if not getattr(self.settings, "first_run_help_shown", False):
                self.settings.last_update_notice_version = APP_VERSION
                save_settings(self.settings)
                return
            lines = self._update_notice_lines_for_current_version()
            title = lines[0] if lines else f"Sunrise Capture {APP_VERSION} 업데이트"
            body = "\n".join(f"• {line}" for line in lines[1:]) if len(lines) > 1 else "업데이트가 완료되었습니다."
            QMessageBox.information(self, APP_DISPLAY_NAME, f"{title}\n\n{body}")
            self.settings.last_update_notice_version = APP_VERSION
            save_settings(self.settings)
        except Exception as e:
            log_error(f"update notice dialog failed: {e}")

__all__ = ["FooterStatusMixin"]
