from __future__ import annotations

import platform
import urllib.parse
import urllib.request
from datetime import datetime
from pathlib import Path
from typing import Optional

from PySide6.QtCore import QUrl
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import (
    QApplication, QCheckBox, QComboBox, QDialog, QFileDialog, QFormLayout, QHBoxLayout, QLabel,
    QLineEdit, QMessageBox, QPushButton, QTextEdit, QVBoxLayout,
)

from .._shared import APP_DISPLAY_NAME, APP_VERSION, CONTACT_EMAIL_DEFAULT, PRODUCT_ID, SECURITY_PROFILE
from ..core import app_icon, ensure_valid_save_dir, log_error, logs_dir, settings_file
from ..modules.core.atomic_io import atomic_write_text


class SupportMixin:
    def _build_contact_subject(self) -> str:
        return f"[Sunrise Capture 문의] v{APP_VERSION}"

    def _build_contact_body(self, inquiry_type: str = "사용 문의", feature: str = "", details: str = "", steps: str = "", include_diagnostics: bool = True) -> str:
        lines = [
            "안녕하세요. Sunrise Capture 문의드립니다.",
            "",
            f"문의 유형: {inquiry_type}",
            f"사용 중인 앱 버전: {APP_VERSION}",
            f"Product ID: {PRODUCT_ID}",
            f"Security Profile: {SECURITY_PROFILE}",
            f"문의 기능: {feature.strip() or '-'}",
            "",
            "문의 내용:",
            details.strip() or "-",
            "",
            "재현 순서:",
            steps.strip() or "-",
        ]
        if include_diagnostics:
            try:
                lines.extend([
                    "",
                    "진단 정보:",
                    f"- Windows/OS: {platform.platform()}",
                    f"- 설정 파일: {settings_file()}",
                    f"- 로그 폴더: {logs_dir()}",
                    f"- 저장 폴더: {ensure_valid_save_dir(self.settings)}",
                ])
            except Exception as e:
                lines.extend(["", f"진단 정보 수집 실패: {e}"])
        lines.extend([
            "",
            f"회신 받을 문의 메일: {CONTACT_EMAIL_DEFAULT}",
        ])
        return "\n".join(lines)

    def _open_contact_mailto(self, subject: str, body: str) -> bool:
        try:
            safe_body = body[:1800]
            url = QUrl(
                "mailto:" + CONTACT_EMAIL_DEFAULT
                + "?subject=" + urllib.parse.quote(subject)
                + "&body=" + urllib.parse.quote(safe_body)
            )
            return bool(QDesktopServices.openUrl(url))
        except Exception as e:
            log_error(f"open contact mailto failed: {e}")
            return False

    def _save_contact_eml(self, subject: str, body: str) -> Optional[Path]:
        try:
            default_name = f"SunriseCapture_Inquiry_{datetime.now().strftime('%Y%m%d_%H%M%S')}.eml"
            default_path = ensure_valid_save_dir(self.settings) / default_name
            filename, _ = QFileDialog.getSaveFileName(
                self,
                "문의 메일 파일 저장",
                str(default_path),
                "Email Message (*.eml);;Text File (*.txt)"
            )
            if not filename:
                return None
            path = Path(filename)
            if path.suffix.lower() == ".txt":
                atomic_write_text(path, body)
            else:
                eml = (
                    f"To: {CONTACT_EMAIL_DEFAULT}\n"
                    f"Subject: {subject}\n"
                    "MIME-Version: 1.0\n"
                    "Content-Type: text/plain; charset=utf-8\n"
                    "Content-Transfer-Encoding: 8bit\n"
                    "\n"
                    f"{body}\n"
                )
                atomic_write_text(path, eml)
            return path
        except Exception as e:
            log_error(f"save contact eml failed: {e}")
            QMessageBox.warning(self, APP_DISPLAY_NAME, f"문의 파일을 저장하지 못했습니다.\n{e}")
            return None

    def open_contact_form(self):
        """Open an in-app inquiry composer instead of immediately launching a browser/mail handler."""
        try:
            dlg = QDialog(self)
            dlg.setWindowTitle("Sunrise Capture - 문의 작성")
            dlg.setWindowIcon(app_icon())
            dlg.resize(660, 560)

            layout = QVBoxLayout(dlg)
            intro = QLabel(
                "문의 내용을 프로그램 안에서 작성한 뒤 클립보드로 복사하거나 EML 파일로 저장할 수 있습니다. "
                "보안상 SMTP 계정/토큰을 프로그램에 내장하지 않으므로, 직접 전송은 사용자의 메일 앱 또는 웹메일에서 진행합니다."
            )
            intro.setWordWrap(True)
            intro.setObjectName("PageBanner")
            layout.addWidget(intro)

            form = QFormLayout()
            inquiry_type = QComboBox()
            inquiry_type.addItems(["오류 제보", "기능 요청", "사용 문의", "기타"])
            feature = QLineEdit()
            feature.setPlaceholderText("예: 영역 캡처, 단축키, 업데이트, 문의사항")
            details = QTextEdit()
            details.setPlaceholderText("문의 내용을 입력하세요.")
            details.setMinimumHeight(130)
            steps = QTextEdit()
            steps.setPlaceholderText("오류라면 재현 순서를 적어주세요. 예: 1) 앱 실행 2) 영역 캡처 클릭 3) ...")
            steps.setMinimumHeight(90)
            include_diag = QCheckBox("앱 버전, OS, 설정 파일, 로그 폴더, 저장 폴더 정보를 문의 내용에 포함")
            include_diag.setChecked(True)
            form.addRow("문의 유형", inquiry_type)
            form.addRow("관련 기능", feature)
            form.addRow("문의 내용", details)
            form.addRow("재현 순서", steps)
            form.addRow(include_diag)
            layout.addLayout(form)

            preview = QTextEdit()
            preview.setReadOnly(True)
            preview.setMinimumHeight(110)
            layout.addWidget(preview)

            def current_subject_body():
                subject = self._build_contact_subject()
                body = self._build_contact_body(
                    inquiry_type.currentText(),
                    feature.text(),
                    details.toPlainText(),
                    steps.toPlainText(),
                    include_diag.isChecked(),
                )
                return subject, body

            def refresh_preview():
                subject, body = current_subject_body()
                preview.setPlainText(f"받는 사람: {CONTACT_EMAIL_DEFAULT}\n제목: {subject}\n\n{body}")

            def copy_message():
                subject, body = current_subject_body()
                QApplication.clipboard().setText(f"받는 사람: {CONTACT_EMAIL_DEFAULT}\n제목: {subject}\n\n{body}")
                QMessageBox.information(dlg, APP_DISPLAY_NAME, "문의 내용을 클립보드에 복사했습니다.\n메일 앱 또는 웹메일에 붙여넣어 보내주세요.")

            def save_eml():
                subject, body = current_subject_body()
                path = self._save_contact_eml(subject, body)
                if path:
                    QMessageBox.information(dlg, APP_DISPLAY_NAME, f"문의 파일을 저장했습니다.\n\n{path}")

            def open_mail_app():
                subject, body = current_subject_body()
                if not self._open_contact_mailto(subject, body):
                    QApplication.clipboard().setText(f"받는 사람: {CONTACT_EMAIL_DEFAULT}\n제목: {subject}\n\n{body}")
                    QMessageBox.information(dlg, APP_DISPLAY_NAME, "기본 메일 앱을 열지 못해 문의 내용을 클립보드에 복사했습니다.")

            for widget in (inquiry_type, feature, details, steps, include_diag):
                try:
                    if isinstance(widget, QComboBox):
                        widget.currentTextChanged.connect(refresh_preview)
                    elif isinstance(widget, QLineEdit):
                        widget.textChanged.connect(refresh_preview)
                    elif isinstance(widget, QTextEdit):
                        widget.textChanged.connect(refresh_preview)
                    elif isinstance(widget, QCheckBox):
                        widget.stateChanged.connect(refresh_preview)
                except Exception:
                    pass
            refresh_preview()

            btn_row = QHBoxLayout()
            copy_btn = QPushButton("문의 내용 복사")
            copy_btn.clicked.connect(copy_message)
            eml_btn = QPushButton("EML 파일 저장")
            eml_btn.clicked.connect(save_eml)
            mail_btn = QPushButton("기본 메일 앱 열기")
            mail_btn.clicked.connect(open_mail_app)
            close_btn = QPushButton("닫기")
            close_btn.clicked.connect(dlg.accept)
            btn_row.addWidget(copy_btn)
            btn_row.addWidget(eml_btn)
            btn_row.addWidget(mail_btn)
            btn_row.addStretch(1)
            btn_row.addWidget(close_btn)
            layout.addLayout(btn_row)
            dlg.exec()
        except Exception as e:
            log_error(f"open contact form failed: {e}")
            QMessageBox.warning(self, APP_DISPLAY_NAME, f"문의 작성창을 열지 못했습니다.\n이메일 주소: {CONTACT_EMAIL_DEFAULT}\n\n{e}")

    def copy_contact_email(self):
        try:
            QApplication.clipboard().setText(CONTACT_EMAIL_DEFAULT)
            try:
                self.notify("문의 이메일 주소를 클립보드에 복사했습니다.")
            except Exception:
                pass
            QMessageBox.information(self, APP_DISPLAY_NAME, f"문의 이메일 주소를 복사했습니다.\n\n{CONTACT_EMAIL_DEFAULT}")
        except Exception as e:
            log_error(f"copy contact email failed: {e}")
            QMessageBox.warning(self, APP_DISPLAY_NAME, f"이메일 주소를 복사하지 못했습니다.\n{e}")

__all__ = ["SupportMixin"]
