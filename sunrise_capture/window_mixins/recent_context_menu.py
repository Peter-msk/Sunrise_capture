from __future__ import annotations

import os
import re
import subprocess
from pathlib import Path

from PIL import Image
from PySide6.QtCore import QRect, Qt
from PySide6.QtGui import QGuiApplication, QPixmap
from PySide6.QtWidgets import QApplication, QInputDialog, QListWidget, QMenu, QMessageBox

from .._shared import APP_DISPLAY_NAME
from ..core import log_error, pil_to_pixmap


class RecentContextMenuMixin:
    def show_recent_context_menu(self, pos):
        """최근 항목에 대한 우클릭 작업을 제공합니다."""
        src = self.sender() if isinstance(self.sender(), QListWidget) else getattr(self, 'recent_visual_list', None)
        if src is None:
            return
        item = src.itemAt(pos)
        if item is None:
            return

        data = item.data(Qt.UserRole)
        if not isinstance(data, dict):
            return

        menu = QMenu(self)

        if data.get('type') == 'path':
            path = Path(data.get('path', ''))
            open_act = menu.addAction("파일 열기")
            folder_act = menu.addAction("폴더에서 보기")
            copy_file_act = menu.addAction("이미지 클립보드 복사")
            copy_path_act = menu.addAction("경로 복사")
            edit_act = menu.addAction("편집")
            rename_act = menu.addAction("파일명 변경")
            flow_act = menu.addAction("다시 플로우 표시")
            menu.addSeparator()
            delete_file_act = menu.addAction("파일 삭제")
            remove_act = menu.addAction("목록에서만 제거")

            chosen = menu.exec(src.mapToGlobal(pos))
            if chosen is None:
                return

            if chosen == open_act:
                if path.exists():
                    os.startfile(str(path))
            elif chosen == folder_act:
                if path.exists():
                    try:
                        subprocess.Popen(["explorer", "/select,", str(path)])
                    except Exception:
                        os.startfile(str(path.parent))
            elif chosen == copy_file_act:
                if path.exists():
                    try:
                        QApplication.clipboard().setPixmap(QPixmap(str(path)))
                        self.notify("이미지를 클립보드에 복사했습니다.")
                    except Exception as e:
                        log_error(f"recent copy image failed: {e}")
            elif chosen == copy_path_act:
                QApplication.clipboard().setText(str(path))
                self.notify("파일 경로를 복사했습니다.")
            elif chosen == edit_act:
                if path.exists():
                    try:
                        pix = QPixmap(str(path))
                        if pix.isNull():
                            raise ValueError("이미지 파일을 읽을 수 없습니다.")
                        from ..floating_editor import EditorDialog

                        dlg = EditorDialog(pix, self)
                        dlg.accepted_image.connect(self._edited_done)
                        dlg.exec()
                    except Exception as e:
                        log_error(f"recent file edit failed: {e}")
                        QMessageBox.warning(self, APP_DISPLAY_NAME, f"파일을 편집기로 열지 못했습니다.\n{e}")
            elif chosen == rename_act:
                if path.exists():
                    name, ok = QInputDialog.getText(self, "파일명 변경", "새 파일명:", text=path.name)
                    if ok and name.strip():
                        safe = re.sub(r'[\\/:*?"<>|]+', "_", name.strip()).strip(" .")
                        if not Path(safe).suffix:
                            safe += path.suffix
                        new_path = path.with_name(safe)
                        try:
                            path.rename(new_path)
                            self.recent_paths = [new_path if str(p) == str(path) else p for p in self.recent_paths]
                            self._refresh_recent_views()
                        except Exception as e:
                            log_error(f"recent rename failed: {e}")
                            QMessageBox.warning(self, APP_DISPLAY_NAME, f"파일명을 변경하지 못했습니다.\n{e}")
            elif chosen == flow_act:
                if path.exists():
                    try:
                        img = Image.open(path).convert("RGBA")
                        self.remember_capture(img)
                        screen = QGuiApplication.primaryScreen()
                        geo = screen.availableGeometry()
                        rect = QRect(geo.x() + 100, geo.y() + 100, img.width, img.height)
                        self.show_floating(img, rect, "Recent File")
                    except Exception as e:
                        log_error(f"recent flow failed: {e}")
                        QMessageBox.warning(self, APP_DISPLAY_NAME, f"이미지를 다시 표시하지 못했습니다.\n{e}")
            elif chosen == delete_file_act:
                if path.exists():
                    reply = QMessageBox.question(
                        self,
                        APP_DISPLAY_NAME,
                        f"파일을 삭제하시겠습니까?\n\n{path}",
                        QMessageBox.Yes | QMessageBox.No,
                        QMessageBox.No,
                    )
                    if reply == QMessageBox.Yes:
                        try:
                            path.unlink()
                            self.recent_paths = [p for p in self.recent_paths if str(p) != str(path)]
                            self._refresh_recent_views()
                        except Exception as e:
                            log_error(f"recent delete file failed: {e}")
                            QMessageBox.warning(self, APP_DISPLAY_NAME, f"파일을 삭제하지 못했습니다.\n{e}")
            elif chosen == remove_act:
                self.recent_paths = [p for p in self.recent_paths if str(p) != str(path)]
                self._refresh_recent_views()
            return

        if data.get('type') == 'memory':
            idx = int(data.get('index', 0))
            flow_act = menu.addAction("다시 플로우 표시")
            edit_act = menu.addAction("편집")
            copy_act = menu.addAction("이미지 클립보드 복사")
            save_act = menu.addAction("이미지 저장")
            remove_act = menu.addAction("목록에서 제거")

            chosen = menu.exec(src.mapToGlobal(pos))
            if not (0 <= idx < len(self.recent_images)):
                return
            if chosen == flow_act:
                img = self._recent_image_at(idx)
                if img is None:
                    QMessageBox.warning(self, APP_DISPLAY_NAME, "최근 캡처 원본을 불러오지 못했습니다.")
                    return
                try:
                    screen = QGuiApplication.primaryScreen()
                    geo = screen.availableGeometry()
                    rect = QRect(geo.x() + 100, geo.y() + 100, img.width, img.height)
                    self.show_floating(img, rect, "Recent Memory Capture")
                finally:
                    self._release_recent_image(idx, img)
            elif chosen == edit_act:
                img = self._recent_image_at(idx)
                if img is None:
                    QMessageBox.warning(self, APP_DISPLAY_NAME, "최근 캡처 원본을 불러오지 못했습니다.")
                    return
                try:
                    from ..floating_editor import EditorDialog

                    dlg = EditorDialog(pil_to_pixmap(img), self)
                    dlg.accepted_image.connect(self._edited_done)
                    dlg.exec()
                finally:
                    self._release_recent_image(idx, img)
            elif chosen == copy_act:
                img = self._recent_image_at(idx)
                if img is None:
                    QMessageBox.warning(self, APP_DISPLAY_NAME, "최근 캡처 원본을 불러오지 못했습니다.")
                    return
                try:
                    QApplication.clipboard().setPixmap(pil_to_pixmap(img))
                    self.notify("최근 캡처 이미지를 클립보드에 복사했습니다.")
                finally:
                    self._release_recent_image(idx, img)
            elif chosen == save_act:
                self._save_memory_recent(idx)
            elif chosen == remove_act:
                self._remove_recent_memory(idx)

__all__ = ["RecentContextMenuMixin"]
