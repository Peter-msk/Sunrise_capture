from __future__ import annotations

from pathlib import Path
from typing import Optional
from PIL import Image
from PySide6.QtCore import QPoint, QRect, Qt, Signal
from PySide6.QtGui import QColor, QGuiApplication, QImage, QPainter, QPen, QPixmap
from PySide6.QtWidgets import QApplication, QMenu, QWidget
from ...core import Settings, log_error, monitor_for_rect, pil_to_pixmap, pixmap_to_pil, save_as_dialog, save_pil_image
from ...overlays import ActionOverlayBar


class FloatingCaptureImage(QWidget):
    closed = Signal(object)
    image_changed = Signal(object)

    def __init__(self, img: Image.Image, global_rect: QRect, settings: Settings, main_window):
        super().__init__()
        self.settings = settings
        self.main_window = main_window
        self.img = img.convert("RGBA")
        self.pixmap = pil_to_pixmap(self.img)
        self.global_rect = QRect(global_rect)
        self.monitor = monitor_for_rect(global_rect)
        self.scale = 1.0
        self.always_on_top = True
        self.dragging = False
        self.drag_started = False
        self.drag_offset = QPoint()
        self.press_global = QPoint()
        self.action_bar: Optional[ActionOverlayBar] = None
        self.selected = False

        self.setWindowTitle("Sunrise Capture Image")
        self.setWindowFlags(Qt.Window | Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.Tool)
        self.setMouseTracking(True)
        self.setGeometry(global_rect)
        self.setMinimumSize(40, 30)

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.drawPixmap(self.rect(), self.pixmap)

        # 실제 화면과 플로우 캡처 이미지를 구분하기 위한 붉은색 외곽선.
        # 이 외곽선은 화면 표시용 paintEvent에서만 그리므로 저장/복사 이미지에는 포함되지 않습니다.
        painter.setBrush(Qt.NoBrush)
        painter.setPen(QPen(QColor("#ff1744"), 2))
        painter.drawRect(self.rect().adjusted(1, 1, -2, -2))

    def _sync_current_monitor(self):
        """Synchronize global geometry and monitor from the flow image's current position."""
        try:
            rect = self.frameGeometry()
            if not rect.isValid() or rect.width() <= 0 or rect.height() <= 0:
                rect = self.geometry()
            self.global_rect = QRect(rect)
            self.monitor = monitor_for_rect(rect)
            return self.monitor
        except Exception as e:
            log_error(f"FloatingCaptureImage monitor sync failed: {e}")
            return self.monitor

    def show_action_bar(self, anchor_global: QPoint | None = None):
        self.selected = True
        monitor = self._sync_current_monitor()
        self.update()
        if self.action_bar is None:
            self.action_bar = ActionOverlayBar(monitor)
        anchor = QPoint(anchor_global) if anchor_global is not None else self.frameGeometry().center()
        self.action_bar.reposition_for_global_point(anchor, self.frameGeometry())
        self.action_bar.show()
        self.action_bar.raise_()

    def hide_action_bar(self):
        if self.action_bar:
            self.action_bar.hide()
        self.selected = False
        self.update()

    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton:
            self.show_action_bar(event.globalPosition().toPoint())
            self.dragging = True
            self.drag_started = False
            self.press_global = event.globalPosition().toPoint()
            self.drag_offset = self.press_global - self.frameGeometry().topLeft()
            self.grabMouse()
            event.accept()
        elif event.button() == Qt.RightButton:
            self.show_context_menu(event.globalPosition().toPoint())

    def mouseMoveEvent(self, event):
        if not self.dragging:
            return
        gp = event.globalPosition().toPoint()
        if (gp - self.press_global).manhattanLength() > 3:
            self.drag_started = True
        if self.drag_started:
            self.move(gp - self.drag_offset)
            self._sync_current_monitor()
            if self.action_bar:
                # 액션바는 이동 중인 플로우 사각형이 아니라 현재 포인터가 속한
                # 물리 모니터에 고정합니다. 플로우가 화면 최상단/모니터 경계에
                # 걸쳐도 virtual desktop 중앙으로 튀지 않습니다.
                self.action_bar.reposition_for_global_point(gp, self.frameGeometry())
                self.action_bar.raise_()
                self.action_bar.highlight_at(gp)
        event.accept()

    def mouseReleaseEvent(self, event):
        if event.button() == Qt.LeftButton:
            gp = event.globalPosition().toPoint()
            action = None
            if self.action_bar:
                action = self.action_bar.highlight_at(gp)
            try:
                self.releaseMouse()
            except Exception:
                pass
            self.dragging = False

            if self.drag_started and action:
                self.perform_action(action)
            else:
                # 마우스를 누르고 있는 동안만 상단 액션바를 보여주고,
                # 클릭하지 않은 상태에서는 보이지 않도록 숨깁니다.
                self.hide_action_bar()
            event.accept()

    def wheelEvent(self, event):
        old_geo = self.geometry()
        if event.angleDelta().y() > 0:
            self.scale = min(4.0, self.scale * 1.08)
        else:
            self.scale = max(0.15, self.scale / 1.08)
        new_w = max(40, int(self.img.width * self.scale))
        new_h = max(30, int(self.img.height * self.scale))
        self.resize(new_w, new_h)
        self.move(old_geo.center() - QPoint(new_w // 2, new_h // 2))
        self._sync_current_monitor()
        self.update()

    def mouseDoubleClickEvent(self, event):
        if event.button() == Qt.LeftButton:
            self.reset_original_size()

    def reset_original_size(self):
        center = self.geometry().center()
        self.scale = 1.0
        self.resize(self.img.width, self.img.height)
        self.move(center - QPoint(self.width() // 2, self.height() // 2))
        self._sync_current_monitor()
        self.update()

    def set_flow_opacity(self, value: float):
        self.setWindowOpacity(max(0.2, min(1.0, float(value))))

    def toggle_always_on_top(self):
        self.always_on_top = not self.always_on_top
        geo = self.geometry()
        flags = self.windowFlags()
        if self.always_on_top:
            flags |= Qt.WindowStaysOnTopHint
        else:
            flags &= ~Qt.WindowStaysOnTopHint
        self.setWindowFlags(flags)
        self.setGeometry(geo)
        self.show()
        if self.always_on_top:
            self.raise_()

    def keyPressEvent(self, event):
        if event.key() == Qt.Key_Escape:
            self.hide_action_bar()

    def show_context_menu(self, global_pos: QPoint):
        menu = QMenu(self)
        edit_act = menu.addAction("편집 / 이미지 수정")
        copy_act = menu.addAction("복사하기")
        save_direct_act = menu.addAction("지정경로에 바로저장")
        save_as_act = menu.addAction("다른이름으로 저장")

        menu.addSeparator()
        original_size_act = menu.addAction("원본 크기로 복원")
        topmost_act = menu.addAction("항상 위 해제" if self.always_on_top else "항상 위 유지")

        opacity_menu = menu.addMenu("투명도")
        opacity_actions = {}
        for label, value in [("100%", 1.0), ("80%", 0.8), ("60%", 0.6), ("40%", 0.4)]:
            act = opacity_menu.addAction(label)
            act.setCheckable(True)
            act.setChecked(abs(self.windowOpacity() - value) < 0.02)
            opacity_actions[act] = value

        menu.addSeparator()
        close_act = menu.addAction("닫기")
        flow_count = len(list(getattr(self.main_window, "floating_windows", []) or []))
        close_all_act = menu.addAction(f"모두 닫기 ({flow_count}개)")
        close_all_act.setEnabled(flow_count > 0)

        chosen = menu.exec(global_pos)
        if chosen == edit_act:
            self.edit_image()
        elif chosen == copy_act:
            self.copy_image()
        elif chosen == save_direct_act:
            self.save_direct()
        elif chosen == save_as_act:
            self.save_as()
        elif chosen == original_size_act:
            self.reset_original_size()
        elif chosen == topmost_act:
            self.toggle_always_on_top()
        elif chosen in opacity_actions:
            self.set_flow_opacity(opacity_actions[chosen])
        elif chosen == close_act:
            self.close()
        elif chosen == close_all_act:
            close_all = getattr(self.main_window, "close_all_floating_windows", None)
            if callable(close_all):
                close_all()
            else:
                self.close()

    def perform_action(self, action: str):
        if action == "delete":
            self.close()
            return
        elif action == "save_as":
            self.save_as()
        elif action == "save_direct":
            self.save_direct()

        if self.action_bar:
            self.action_bar.hide()

        # 저장은 현재 편집 결과를 파일과 클립보드에 반영하되,
        # 플로우 이미지는 기존 동작처럼 편집된 상태로 화면에 유지합니다.
        self.selected = False
        self.update()

    def _sync_clipboard_with_current_image(self) -> bool:
        """플로우에 현재 표시된 최종 편집본을 Windows 클립보드와 일치시킵니다."""
        try:
            if self.pixmap.isNull():
                return False
            clipboard = QApplication.clipboard()
            # QImage 경로가 외부 문서 프로그램과의 호환성이 더 좋지만,
            # 테스트 스텁이나 구형 런타임에서는 setPixmap만 제공될 수 있습니다.
            if hasattr(clipboard, "setImage"):
                clipboard.setImage(self.pixmap.toImage().convertToFormat(QImage.Format_ARGB32))
            else:
                clipboard.setPixmap(QPixmap(self.pixmap))
            try:
                QGuiApplication.processEvents()
            except Exception:
                pass
            return True
        except Exception as exc:
            log_error(f"flow clipboard sync failed: {exc}")
            return False

    def copy_image(self):
        if self._sync_clipboard_with_current_image():
            self.main_window.notify("클립보드에 복사했습니다.")
        else:
            self.main_window.notify("클립보드 복사에 실패했습니다.")

    def _finish_image_save(self, path: Path) -> bool:
        """저장 성공 후 최근 항목과 클립보드를 동일한 최종 편집본으로 갱신합니다."""
        self.main_window.add_recent_path(path)
        clipboard_synced = self._sync_clipboard_with_current_image()
        if clipboard_synced:
            self.main_window.notify(f"저장 및 클립보드 갱신 완료: {path.name}")
        else:
            self.main_window.notify(f"저장했습니다: {path.name} (클립보드 갱신 실패)")
        return True

    def save_direct(self):
        path = save_pil_image(self.img, self.settings, force=True, source="flow")
        if path:
            return self._finish_image_save(path)
        return False

    def save_as(self):
        path = save_as_dialog(self, self.img, self.settings.save_dir)
        if path:
            return self._finish_image_save(path)
        return False

    def edit_image(self):
        from ..editor.dialog import EditorDialog

        dlg = EditorDialog(self.pixmap, self)
        dlg.accepted_image.connect(self.apply_edited_pixmap)
        dlg.exec()

    def apply_edited_pixmap(self, pix: QPixmap):
        self.pixmap = QPixmap(pix)
        self.img = pixmap_to_pil(self.pixmap)
        self.resize(self.pixmap.size())
        self.update()
        # 편집창의 [적용] 직후부터 최초 캡처본이 아니라 현재 편집본이
        # 클립보드에 있어야 합니다. 저장 시에도 동일한 공통 동기화를
        # 다시 수행하므로 편집→저장 어느 순서에서도 결과가 일치합니다.
        clipboard_synced = self._sync_clipboard_with_current_image()
        if clipboard_synced:
            try:
                self.main_window.notify("편집 결과를 클립보드에 복사했습니다.")
            except Exception:
                pass
        self.image_changed.emit(self)

    def closeEvent(self, event):
        if self.action_bar:
            self.action_bar.close()
        self.closed.emit(self)
        super().closeEvent(event)

__all__ = ["FloatingCaptureImage"]
