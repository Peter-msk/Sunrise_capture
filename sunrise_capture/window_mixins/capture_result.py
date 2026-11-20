from __future__ import annotations

import os
import subprocess
from pathlib import Path
from typing import Optional

from PIL import Image
from PySide6.QtCore import QRect, QTimer, Qt
from PySide6.QtGui import QCursor, QGuiApplication, QPixmap
from PySide6.QtWidgets import QApplication, QDialog, QHBoxLayout, QLabel, QMessageBox, QPushButton, QVBoxLayout

from .._shared import APP_DISPLAY_NAME
from ..core import ensure_valid_save_dir, log_error, log_info, pil_to_pixmap, pixmap_to_pil, save_pil_image
from ..modules.capture.cache_worker import CaptureCacheTask
from ..modules.capture.clipboard_policy import clipboard_policy_message, should_auto_copy_capture
from ..modules.capture.memory_policy import is_large_capture, load_capture_cache


class CaptureResultMixin:
    def process_capture(
        self,
        img: Image.Image,
        global_rect: QRect,
        source: str = "capture",
        pin_to_screen: bool = False,
        *,
        release_source_after: bool = False,
    ):
        """Route one capture through save, clipboard, float, cache and quick actions.

        Large cache encoding is submitted only after all immediate consumers have
        finished reading the source image. The cache worker then owns and closes
        the image, preventing GUI-thread PNG stalls without retaining extra full
        resolution copies.
        """
        source_transferred = False
        try:
            saved = None
            if self.settings.auto_save:
                saved = save_pil_image(img, self.settings, force=False, source=source)
                if saved:
                    self.add_recent_path(saved)

            auto_copy_requested = bool(self.settings.auto_copy)
            auto_copy_allowed = auto_copy_requested and should_auto_copy_capture(img)
            clipboard_pixmap = pil_to_pixmap(img) if auto_copy_allowed else None
            if clipboard_pixmap is not None:
                QApplication.clipboard().setPixmap(clipboard_pixmap)
            elif auto_copy_requested:
                message = clipboard_policy_message(img)
                log_info(
                    "automatic clipboard copy skipped for oversized capture: "
                    f"size={img.width}x{img.height}, source={source}"
                )
                if message:
                    self.notify(message)

            # FloatingCaptureImage makes its own RGBA image, so the source can be
            # transferred to the cache worker after this call.
            if pin_to_screen or self.settings.auto_float:
                self.show_floating(img, global_rect, source)

            async_cache = saved is None and is_large_capture(img)
            remembered = self.remember_capture(
                img,
                require_full_pixmap=False,
                return_details=True,
                existing_cache_path=saved,
                async_cache=async_cache,
                take_image_ownership=async_cache,
            )
            source_transferred = bool(async_cache)

            if getattr(self.settings, "quick_actions_enabled", True):
                quick_image = None if (remembered.cache_path is not None or remembered.cache_task is not None) else img.copy()
                quick_pixmap = None if (remembered.cache_path is not None or remembered.cache_task is not None) else clipboard_pixmap
                QTimer.singleShot(
                    120,
                    lambda im=quick_image, px=quick_pixmap, cp=remembered.cache_path,
                    ct=remembered.cache_task, p=saved, src=source,
                    r=QRect(global_rect): self._show_capture_quick_actions(
                        im, px, p, src, r, cache_path=cp, cache_task=ct
                    ),
                )

            if pin_to_screen:
                self.notify("플로우 창으로 표시했습니다.")
            else:
                self.notify("캡처 완료")
        finally:
            if release_source_after and not source_transferred:
                try:
                    img.close()
                except Exception as exc:
                    log_error(f"capture source close failed: {exc}")

    def _show_capture_quick_actions(
        self,
        img: Optional[Image.Image],
        pix: Optional[QPixmap],
        saved: Optional[Path],
        source: str,
        global_rect: QRect,
        *,
        cache_path: Optional[Path] = None,
        cache_task: Optional[CaptureCacheTask] = None,
    ):
        """캡처 직후 저장/복사/편집/폴더 열기를 처리하는 빠른 작업 바."""
        loaded_image: Optional[Image.Image] = None
        owned_image = img
        cache_error: Optional[str] = None

        def resolve_cache_if_ready() -> bool:
            nonlocal cache_path, cache_error
            if owned_image is not None or cache_path is not None:
                return True
            if cache_task is None:
                return False
            if not cache_task.done:
                return False
            try:
                cache_path = cache_task.result(timeout=0.0)
                cache_error = None
                return cache_path is not None
            except Exception as exc:
                cache_error = str(exc)
                log_error(f"quick action async cache failed: {exc}")
                return False

        def ensure_image() -> Image.Image:
            nonlocal loaded_image
            if owned_image is not None:
                return owned_image
            if loaded_image is None:
                if not resolve_cache_if_ready():
                    if cache_error:
                        raise RuntimeError(f"캡처 원본 캐시 생성에 실패했습니다. {cache_error}")
                    raise RuntimeError("캡처 원본을 준비 중입니다. 잠시 후 다시 시도해 주세요.")
                if cache_path is None:
                    raise RuntimeError("캡처 원본을 찾을 수 없습니다.")
                loaded_image = load_capture_cache(cache_path)
            return loaded_image

        def ensure_pixmap() -> QPixmap:
            nonlocal pix
            if pix is None:
                pix = pil_to_pixmap(ensure_image())
            return pix

        try:
            dialog = QDialog(None)
            dialog.setWindowTitle("Sunrise Capture - 빠른 작업")
            dialog.setWindowFlags(Qt.Tool | Qt.WindowStaysOnTopHint)
            dialog.setAttribute(Qt.WA_DeleteOnClose, True)
            dialog.setModal(False)
            dialog.setObjectName("QuickActionDialog")
            dialog.setProperty("sunrise_click_safe_popup", True)
            dialog.setStyleSheet("""
                QDialog#QuickActionDialog { background: #ffffff; border: 1px solid #fdba74; border-radius: 12px; }
                QLabel#QuickActionTitle { color: #0f172a; font-size: 10pt; font-weight: 900; }
                QLabel#QuickActionHint { color: #64748b; font-size: 8pt; }
                QPushButton { min-height: 25px; padding: 4px 9px; border-radius: 8px; border: 1px solid #e2e8f0; background: #f8fafc; color: #334155; font-weight: 700; }
                QPushButton:hover { background: #fff7ed; border-color: #fdba74; color: #9a3412; }
            """)
            layout = QVBoxLayout(dialog)
            layout.setContentsMargins(12, 10, 12, 10)
            layout.setSpacing(7)

            title = QLabel("캡처 완료 - 빠른 작업")
            title.setObjectName("QuickActionTitle")
            layout.addWidget(title)
            hint = QLabel(str(saved) if saved else "아직 파일로 저장하지 않았습니다. 필요한 작업을 선택하세요.")
            hint.setObjectName("QuickActionHint")
            hint.setWordWrap(True)
            layout.addWidget(hint)

            row = QHBoxLayout()
            row.setSpacing(6)

            def add_btn(text, callback):
                btn = QPushButton(text)
                btn.setCursor(Qt.PointingHandCursor)
                btn.clicked.connect(callback)
                row.addWidget(btn)
                return btn

            def do_copy():
                QApplication.clipboard().setPixmap(ensure_pixmap())
                hint.setText("클립보드에 복사했습니다.")
                self.notify("클립보드에 복사했습니다.")

            def do_save():
                nonlocal saved
                path = save_pil_image(ensure_image(), self.settings, force=True, source=source)
                if path:
                    saved = path
                    self.add_recent_path(path)
                    hint.setText(f"저장했습니다: {path}")
                    self.notify(f"저장했습니다: {path.name}")

            def do_folder():
                try:
                    if saved and Path(saved).exists():
                        subprocess.Popen(["explorer", "/select,", str(saved)])
                    else:
                        os.startfile(str(ensure_valid_save_dir(self.settings)))
                except Exception as e:
                    log_error(f"quick action open folder failed: {e}")
                    QMessageBox.warning(self, APP_DISPLAY_NAME, f"폴더를 열지 못했습니다.\n{e}")

            def do_edit():
                from ..floating_editor import EditorDialog

                dlg = EditorDialog(ensure_pixmap(), self)
                dlg.accepted_image.connect(self._edited_done)
                dlg.exec()

            def do_float():
                rect = QRect(global_rect)
                if not rect.isValid() or rect.width() <= 0 or rect.height() <= 0:
                    screen = QGuiApplication.primaryScreen()
                    geo = screen.availableGeometry()
                    current = ensure_image()
                    rect = QRect(geo.x() + 100, geo.y() + 100, current.width, current.height)
                self.show_floating(ensure_image(), rect, "Quick Action Capture")
                dialog.close()

            image_action_buttons = [
                add_btn("복사", do_copy),
                add_btn("저장", do_save),
                add_btn("편집", do_edit),
                add_btn("플로우", do_float),
            ]
            add_btn("폴더", do_folder)
            add_btn("닫기", dialog.close)
            layout.addLayout(row)

            cache_poll_timer = QTimer(dialog)
            cache_poll_timer.setInterval(80)

            def update_cache_ready_state():
                ready = resolve_cache_if_ready()
                for action_button in image_action_buttons:
                    action_button.setEnabled(bool(ready))
                if ready:
                    cache_poll_timer.stop()
                    if not saved:
                        hint.setText("캡처 원본 준비가 완료되었습니다. 필요한 작업을 선택하세요.")
                elif cache_error:
                    cache_poll_timer.stop()
                    hint.setText(f"캡처 원본 준비 실패: {cache_error}")
                else:
                    hint.setText("고해상도 캡처 원본을 준비 중입니다. 준비되는 즉시 작업 버튼이 활성화됩니다.")

            if owned_image is None and cache_path is None and cache_task is not None:
                cache_poll_timer.timeout.connect(update_cache_ready_state)
                update_cache_ready_state()
                if not cache_task.done:
                    cache_poll_timer.start()

            try:
                screen = QGuiApplication.screenAt(QCursor.pos()) or QGuiApplication.primaryScreen()
                geo = screen.availableGeometry()
                dialog.adjustSize()
                dialog.resize(max(560, dialog.width()), max(104, dialog.height()))
                dialog.move(geo.right() - dialog.width() - 28, geo.bottom() - dialog.height() - 42)
            except Exception as exc:
                log_error(f"nonfatal main_window_capture.py:258: {exc}")
            boxes = getattr(self, "_quick_action_boxes", [])
            boxes.append(dialog)
            self._quick_action_boxes = boxes

            def cleanup(*_):
                try:
                    if dialog in self._quick_action_boxes:
                        self._quick_action_boxes.remove(dialog)
                except Exception as exc:
                    log_error(f"nonfatal main_window_capture.py:269: {exc}")
                for image_to_close in (owned_image, loaded_image):
                    if image_to_close is not None:
                        try:
                            image_to_close.close()
                        except Exception as exc:
                            log_error(f"nonfatal main_window_capture.py:275: {exc}")
            dialog.destroyed.connect(cleanup)
            dialog.show()
            dialog.raise_()
        except Exception as e:
            for image_to_close in (owned_image, loaded_image):
                if image_to_close is not None:
                    try:
                        image_to_close.close()
                    except Exception as exc:
                        log_error(f"nonfatal main_window_capture.py:285: {exc}")
            log_error(f"quick capture actions failed: {e}")

    def show_floating(self, img: Image.Image, global_rect: QRect, title: str = "Floating Capture"):
        from ..floating_editor import FloatingCaptureImage

        fw = FloatingCaptureImage(img, global_rect, self.settings, self)
        fw.closed.connect(self._floating_closed)
        fw.image_changed.connect(self._floating_changed)
        self.floating_windows.append(fw)
        fw.show()
        fw.raise_()

    def _floating_closed(self, fw):
        if fw in self.floating_windows:
            self.floating_windows.remove(fw)

    def close_all_floating_windows(self):
        """Close every open capture flow window in one user action."""
        windows = list(getattr(self, "floating_windows", []) or [])
        for window in windows:
            try:
                window.close()
            except RuntimeError:
                pass
            except Exception as exc:
                log_error(f"close all floating windows failed: {exc}")
        # ``closed`` signals normally remove each item.  Filter again so a
        # deleted native window can never leave a stale flow reference behind.
        self.floating_windows = [
            window for window in getattr(self, "floating_windows", [])
            if window not in windows
        ]
        if windows:
            self.notify(f"플로우 이미지 {len(windows)}개를 모두 닫았습니다.")

    def _floating_changed(self, fw):
        self.remember_capture(fw.img)

    def float_recent(self):
        if not self.recent_pixmaps:
            QMessageBox.information(self, APP_DISPLAY_NAME, "최근 캡처가 없습니다.")
            return
        img = self._recent_image_at(0)
        if img is None:
            QMessageBox.warning(self, APP_DISPLAY_NAME, "최근 캡처 원본을 불러오지 못했습니다.")
            return
        try:
            screen = QGuiApplication.primaryScreen()
            geo = screen.availableGeometry()
            rect = QRect(geo.x() + 100, geo.y() + 100, img.width, img.height)
            self.show_floating(img, rect, "Recent Capture")
        finally:
            self._release_recent_image(0, img)

    def _edited_done(self, pix: QPixmap):
        img = pixmap_to_pil(pix)
        self.remember_capture(img)
        if self.settings.auto_copy:
            QApplication.clipboard().setPixmap(pix)
        saved = save_pil_image(img, self.settings, force=False, source="edited")
        if saved:
            self.add_recent_path(saved)
        if self.settings.auto_float:
            screen = QGuiApplication.primaryScreen()
            geo = screen.availableGeometry()
            rect = QRect(geo.x() + 100, geo.y() + 100, img.width, img.height)
            self.show_floating(img, rect, "Edited Capture")


__all__ = ["CaptureResultMixin"]
