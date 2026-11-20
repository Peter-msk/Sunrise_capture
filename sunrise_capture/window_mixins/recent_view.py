from __future__ import annotations

import os
from datetime import datetime
from pathlib import Path
from typing import Optional

from PySide6.QtCore import QRect, QSize, QTimer, Qt
from PySide6.QtGui import QColor, QFont, QGuiApplication, QPainter, QPixmap
from PySide6.QtWidgets import QFrame, QHBoxLayout, QLabel, QListWidget, QListWidgetItem, QMessageBox, QVBoxLayout

from .._shared import APP_DISPLAY_NAME, RECENT_ITEMS_LIMIT
from ..core import log_error, save_pil_image


class RecentViewMixin:
    def _recent_preview_pixmap(self, path: Path, w: int = 112, h: int = 64) -> QPixmap:
        # Filtering previously decoded every image and rebuilt every item for
        # each keystroke.  Keep a small GUI-thread thumbnail cache keyed by
        # file identity; the cache is local to the Recent page.
        try:
            stat = path.stat()
            cache_key = (str(path), int(stat.st_mtime_ns), int(stat.st_size), int(w), int(h))
        except OSError:
            cache_key = (str(path), None, None, int(w), int(h))
        cache = getattr(self, "_recent_preview_cache", None)
        if cache is None:
            cache = {}
            self._recent_preview_cache = cache
        cached = cache.get(cache_key)
        if cached is not None:
            return cached
        canvas = QPixmap(w, h)
        canvas.fill(QColor('#eef2f7'))
        try:
            ext = path.suffix.lower()
            if ext in ('.png', '.jpg', '.jpeg', '.bmp', '.webp') and path.exists():
                pix = QPixmap(str(path))
                if not pix.isNull():
                    result = pix.scaled(w, h, Qt.KeepAspectRatio, Qt.SmoothTransformation)
                    self._remember_recent_preview(cache_key, result)
                    return result
        except Exception:
            pass
        painter = QPainter(canvas)
        painter.setPen(QColor('#475569'))
        painter.setFont(QFont('맑은 고딕', 10, QFont.Bold))
        ext_text = path.suffix.upper().replace('.', '') or 'FILE'
        painter.drawText(canvas.rect(), Qt.AlignCenter, ext_text)
        painter.end()
        self._remember_recent_preview(cache_key, canvas)
        return canvas

    def _remember_recent_preview(self, cache_key, pixmap: QPixmap) -> None:
        cache = self._recent_preview_cache
        cache[cache_key] = pixmap
        # The recent list has a strict item limit.  A slightly larger bound
        # avoids unbounded pixmap retention while keeping filter typing smooth.
        while len(cache) > max(32, RECENT_ITEMS_LIMIT * 3):
            cache.pop(next(iter(cache)))

    def _recent_memory_pixmap(self, index: int, w: int = 112, h: int = 64) -> QPixmap:
        canvas = QPixmap(w, h)
        canvas.fill(QColor('#eef2f7'))
        try:
            if 0 <= index < len(self.recent_pixmaps):
                pix = self.recent_pixmaps[index]
                if not pix.isNull():
                    return pix.scaled(w, h, Qt.KeepAspectRatio, Qt.SmoothTransformation)
        except Exception:
            pass
        painter = QPainter(canvas)
        painter.setPen(QColor('#475569'))
        painter.setFont(QFont('맑은 고딕', 10, QFont.Bold))
        painter.drawText(canvas.rect(), Qt.AlignCenter, 'CAPTURE')
        painter.end()
        return canvas

    def _make_recent_item_widget(self, item_type: str, path: Optional[Path] = None, memory_index: Optional[int] = None):
        frame = QFrame()
        frame.setObjectName('RecentItemCard')
        frame.setStyleSheet(
            "QFrame#RecentItemCard { background: #ffffff; border: 1px solid #e5e7eb; border-radius: 14px; }"
            "QFrame#RecentItemCard:hover { background: #f8fafc; border-color: #b8c2cc; }"
        )
        lay = QHBoxLayout(frame)
        lay.setContentsMargins(10, 9, 10, 9)
        lay.setSpacing(11)
        frame.setMinimumHeight(96)

        thumb = QLabel()
        thumb.setFixedSize(104, 62)
        if item_type == 'path' and path is not None:
            pix = self._recent_preview_pixmap(path, 102, 60)
        else:
            pix = self._recent_memory_pixmap(int(memory_index or 0), 102, 60)
        thumb.setPixmap(pix)
        thumb.setAlignment(Qt.AlignCenter)
        thumb.setStyleSheet('background: #eef2f7; border-radius: 10px;')
        lay.addWidget(thumb)

        info = QVBoxLayout()
        info.setSpacing(3)
        if item_type == 'path' and path is not None:
            title_text = path.name
            meta = []
            try:
                if path.exists():
                    meta.append(datetime.fromtimestamp(path.stat().st_mtime).strftime('%Y-%m-%d %H:%M'))
                    size = path.stat().st_size
                    if size >= 1024 * 1024:
                        meta.append(f'{size / (1024 * 1024):.1f} MB')
                    else:
                        meta.append(f'{size / 1024:.0f} KB')
            except Exception:
                pass
            meta_text = ' · '.join(meta) if meta else '저장된 파일'
            sub_text = str(path.parent)
        else:
            idx = int(memory_index or 0)
            title_text = f'메모리 캡처 #{idx + 1}'
            meta_text = '아직 파일로 저장되지 않은 최근 캡처'
            sub_text = '더블클릭: 플로우 표시 / 우클릭: 저장·편집·표시'

        name = QLabel(title_text)
        name.setStyleSheet('color: #0f172a; font-size: 8.4pt; font-weight: 800;')
        name.setWordWrap(True)
        meta_lbl = QLabel(meta_text)
        meta_lbl.setStyleSheet('color: #64748b; font-size: 7.4pt;')
        path_lbl = QLabel(sub_text)
        path_lbl.setStyleSheet('color: #94a3b8; font-size: 7.2pt;')
        path_lbl.setWordWrap(True)

        info.addWidget(name)
        info.addWidget(meta_lbl)
        info.addWidget(path_lbl)
        lay.addLayout(info, 1)
        return frame

    def _recent_filter_values(self) -> tuple[str, str]:
        query = ""
        mode = "전체"
        try:
            query = str(getattr(self, "recent_search_input", None).text() or "").strip().casefold()
        except Exception:
            pass
        try:
            mode = str(getattr(self, "recent_filter_combo", None).currentText() or "전체")
        except Exception:
            pass
        return query, mode

    def refresh_recent_filter(self, *_args):
        timer = getattr(self, "_recent_filter_timer", None)
        if timer is None:
            timer = QTimer(self)
            timer.setSingleShot(True)
            timer.timeout.connect(self._refresh_recent_views)
            self._recent_filter_timer = timer
        # Coalesce IME composition and ordinary rapid typing into one item
        # rebuild.  Explicit capture/save events still call the refresh method
        # directly and remain immediate.
        timer.start(140)

    def _populate_recent_widget(self, list_widget: QListWidget):
        if list_widget is None:
            return
        updates_enabled = list_widget.updatesEnabled()
        list_widget.setUpdatesEnabled(False)
        list_widget.blockSignals(True)
        try:
            self._populate_recent_widget_now(list_widget)
        finally:
            list_widget.blockSignals(False)
            list_widget.setUpdatesEnabled(updates_enabled)
            if updates_enabled:
                list_widget.viewport().update()

    def _populate_recent_widget_now(self, list_widget: QListWidget):
        list_widget.clear()

        count = 0
        used_paths = set()
        query, mode = self._recent_filter_values()

        for path in self.recent_paths:
            if count >= RECENT_ITEMS_LIMIT:
                break
            path = Path(path)
            key = str(path)
            if mode == "메모리 캡처":
                continue
            searchable = f"{path.name} {path.parent} {key}".casefold()
            if query and query not in searchable:
                continue
            if key in used_paths:
                continue
            used_paths.add(key)
            item = QListWidgetItem(key)
            item.setData(Qt.UserRole, {'type': 'path', 'path': key})
            item.setSizeHint(QSize(0, 106))
            item.setToolTip('더블클릭하면 파일을 엽니다. 우클릭하면 추가 작업을 사용할 수 있습니다.')
            list_widget.addItem(item)
            list_widget.setItemWidget(item, self._make_recent_item_widget('path', path=path))
            count += 1

        # 자동 저장을 꺼둔 상태에서도 최근 캡처 이미지를 시각적으로 확인할 수 있도록
        # 저장 경로가 없는 메모리 캡처를 남은 슬롯에 채웁니다.
        for idx in range(min(len(self.recent_pixmaps), RECENT_ITEMS_LIMIT)):
            if count >= RECENT_ITEMS_LIMIT:
                break
            if mode == "저장 파일":
                continue
            if query and query not in f"메모리 캡처 {idx + 1}".casefold():
                continue
            item = QListWidgetItem(f'__memory__:{idx}')
            item.setData(Qt.UserRole, {'type': 'memory', 'index': idx})
            item.setSizeHint(QSize(0, 106))
            item.setToolTip('더블클릭하면 플로우 이미지로 다시 표시합니다.')
            list_widget.addItem(item)
            list_widget.setItemWidget(item, self._make_recent_item_widget('memory', memory_index=idx))
            count += 1

        if count == 0:
            empty = QListWidgetItem('검색 조건에 맞는 최근 항목이 없습니다.' if (query or mode != '전체') else '최근 캡처/저장 항목이 없습니다.')
            empty.setFlags(empty.flags() & ~Qt.ItemIsSelectable)
            empty.setSizeHint(QSize(0, 56))
            list_widget.addItem(empty)

    def _refresh_recent_views(self):
        timer = getattr(self, "_recent_filter_timer", None)
        if timer is not None and timer.isActive():
            timer.stop()
        if hasattr(self, 'recent_visual_list'):
            self._populate_recent_widget(self.recent_visual_list)

    def _selected_recent_payloads(self) -> list[dict]:
        widget = getattr(self, "recent_visual_list", None)
        if widget is None:
            return []
        payloads = []
        for item in widget.selectedItems():
            data = item.data(Qt.UserRole)
            if isinstance(data, dict):
                payloads.append(dict(data))
        return payloads

    def remove_selected_recent_items(self):
        payloads = self._selected_recent_payloads()
        if not payloads:
            QMessageBox.information(self, APP_DISPLAY_NAME, "목록에서 제거할 항목을 먼저 선택해 주세요.")
            return
        path_keys = {str(item.get("path", "")) for item in payloads if item.get("type") == "path"}
        if path_keys:
            self.recent_paths = [p for p in self.recent_paths if str(p) not in path_keys]
        memory_indices = sorted(
            {int(item.get("index", -1)) for item in payloads if item.get("type") == "memory"},
            reverse=True,
        )
        for index in memory_indices:
            if index >= 0:
                self._remove_recent_memory(index, refresh=False)
        self._refresh_recent_views()
        self.notify(f"최근 항목 {len(payloads)}개를 목록에서 제거했습니다.")

    def save_selected_recent_items(self):
        payloads = self._selected_recent_payloads()
        memory_indices = sorted({int(item.get("index", -1)) for item in payloads if item.get("type") == "memory"})
        memory_indices = [index for index in memory_indices if index >= 0]
        if not memory_indices:
            QMessageBox.information(self, APP_DISPLAY_NAME, "저장할 메모리 캡처 항목을 먼저 선택해 주세요.")
            return
        saved_count = 0
        for index in memory_indices:
            img = self._recent_image_at(index)
            if img is None:
                continue
            try:
                saved = save_pil_image(img, self.settings, force=True, source="recent_batch")
                if saved:
                    saved_count += 1
                    self.add_recent_path(saved)
            finally:
                self._release_recent_image(index, img)
        if saved_count:
            QMessageBox.information(self, APP_DISPLAY_NAME, f"메모리 캡처 {saved_count}개를 저장했습니다.")

    def open_recent_item(self, item: QListWidgetItem):
        data = item.data(Qt.UserRole)
        if not isinstance(data, dict):
            return

        if data.get('type') == 'path':
            path = Path(data.get('path', ''))
            if path.exists():
                try:
                    os.startfile(str(path))
                except Exception as e:
                    log_error(f"open recent item failed: {e}")
                    QMessageBox.warning(self, APP_DISPLAY_NAME, f"파일을 열지 못했습니다.\n{e}")
            return

        if data.get('type') == 'memory':
            idx = int(data.get('index', 0))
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

    def _save_memory_recent(self, idx: int):
        img = self._recent_image_at(idx)
        if img is None:
            QMessageBox.warning(self, APP_DISPLAY_NAME, "최근 캡처 원본을 불러오지 못했습니다.")
            return
        try:
            saved = save_pil_image(img, self.settings, force=True, source="recent")
            if saved:
                self.add_recent_path(saved)
                QMessageBox.information(self, APP_DISPLAY_NAME, f"최근 캡처 이미지를 저장했습니다.\n\n{saved}")
        finally:
            self._release_recent_image(idx, img)

__all__ = ["RecentViewMixin"]
