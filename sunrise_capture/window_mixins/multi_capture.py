from __future__ import annotations

import os
import traceback
from datetime import datetime
from pathlib import Path

from PySide6.QtCore import QRect, QTimer
from PySide6.QtWidgets import QMessageBox, QProgressDialog

from .._shared import APP_DISPLAY_NAME
from ..core import ensure_valid_save_dir, grab_virtual_screen, log_error
from ..modules.capture.jpeg_batch_worker import MultiJpegSaveThread
from ..modules.capture.output_resolution import normalize_output_resolution_percent


class MultiCaptureMixin:
    def _fixed_multi_capture_requested(self, capture_upto: int):
        boxes = sorted(list(getattr(self, 'multi_selectors', [])), key=lambda b: int(getattr(b, 'box_index', 0)))
        if not boxes:
            QMessageBox.information(self, APP_DISPLAY_NAME, '먼저 [영역 생성]으로 캡처 영역들을 만들어 주세요.')
            return

        capture_upto = max(1, min(20, int(capture_upto)))
        visible_boxes = []
        for box in boxes:
            try:
                if box.isVisible():
                    visible_boxes.append(box)
            except Exception:
                pass
        target_boxes = [box for box in visible_boxes if int(getattr(box, 'box_index', 0)) <= capture_upto]
        if not target_boxes:
            QMessageBox.information(self, APP_DISPLAY_NAME, f'{capture_upto}번 이하에 저장할 표시 상태의 다중 영역이 없습니다.')
            return

        self._multi_capture_visible_numbers = [int(getattr(box, 'box_index', 0)) for box in visible_boxes]
        self._multi_capture_geometries = [(box.box_index, QRect(box.geometry())) for box in target_boxes]
        self._multi_capture_target_numbers = [box.box_index for box in target_boxes]
        self._temporarily_hidden_flows = []

        selector = getattr(self, 'fixed_selector', None)
        self._fixed_selector_geometry = QRect(selector.geometry()) if selector else QRect()
        if selector:
            selector.hide()

        for fw in list(self.floating_windows):
            try:
                if fw.isVisible():
                    fw.hide()
                    self._temporarily_hidden_flows.append(fw)
            except Exception:
                pass

        for box in boxes:
            try:
                if int(getattr(box, 'box_index', 0)) in getattr(self, '_multi_capture_visible_numbers', []):
                    box.hide()
            except Exception:
                pass

        QTimer.singleShot(160, lambda n=capture_upto: self._fixed_multi_capture_after_hide(n))

    def _fixed_multi_capture_after_hide(self, capture_upto: int):
        img = None
        try:
            active = getattr(self, "_multi_jpeg_worker", None)
            if active is not None and active.isRunning():
                raise RuntimeError("이미 다중 영역 JPG 저장 작업을 진행 중입니다.")

            img, monitor = grab_virtual_screen()
            quality = max(1, min(100, int(getattr(self.settings, "jpeg_quality", 92) or 92)))
            resolution_percent = normalize_output_resolution_percent(
                getattr(self.settings, "multi_capture_resolution_percent", 100)
            )
            out_dir = (
                ensure_valid_save_dir(self.settings)
                / "multi_area_captures"
                / datetime.now().strftime("%Y%m%d_%H%M%S_%f")
            )
            areas = [
                (
                    int(box_index),
                    (rect.x(), rect.y(), rect.width(), rect.height()),
                )
                for box_index, rect in getattr(self, "_multi_capture_geometries", [])
            ]
            if not areas:
                raise RuntimeError("저장할 다중 영역이 없습니다.")

            progress = QProgressDialog(
                "다중 영역 JPG를 저장할 준비를 하는 중입니다...",
                "취소",
                0,
                len(areas),
                self,
            )
            progress.setWindowTitle(f"{APP_DISPLAY_NAME} - 다중 영역 저장")
            progress.setMinimumDuration(0)
            progress.setAutoClose(False)
            progress.setAutoReset(False)
            progress.setValue(0)
            progress.show()

            worker = MultiJpegSaveThread(
                base_image=img,
                monitor=monitor,
                areas=areas,
                output_dir=out_dir,
                quality=quality,
                resolution_percent=resolution_percent,
                parent=self,
            )
            # Worker owns and closes the full virtual-screen image from here.
            img = None
            self._multi_jpeg_worker = worker
            self._multi_jpeg_progress = progress
            self._multi_jpeg_context = {
                "output_dir": out_dir,
                "quality": quality,
                "resolution_percent": resolution_percent,
                "target_numbers": list(getattr(self, "_multi_capture_target_numbers", [])),
            }
            progress.canceled.connect(worker.cancel)
            worker.progress.connect(self._multi_jpeg_progress_changed)
            worker.completed.connect(
                lambda outputs, w=worker, p=progress: self._multi_jpeg_completed(w, p, outputs)
            )
            worker.failed.connect(
                lambda message, w=worker, p=progress: self._multi_jpeg_failed(w, p, str(message))
            )
            worker.cancelled.connect(
                lambda w=worker, p=progress: self._multi_jpeg_cancelled(w, p)
            )
            worker.finished.connect(worker.deleteLater)
            worker.start()
        except Exception as e:
            if img is not None:
                try:
                    img.close()
                except Exception as close_exc:
                    log_error(f"multi selector source close failed: {close_exc}")
            log_error(f"multi selector capture setup failed: {e}\n{traceback.format_exc()}")
            QMessageBox.warning(self, APP_DISPLAY_NAME, f"다중 영역 캡처를 시작하지 못했습니다.\n{e}")
            self._restore_fixed_multi_after_capture()

    def _multi_jpeg_progress_changed(self, completed: int, total: int, box_index: int) -> None:
        progress = getattr(self, "_multi_jpeg_progress", None)
        if progress is None:
            return
        progress.setMaximum(max(1, int(total)))
        progress.setValue(max(0, int(completed)))
        progress.setLabelText(
            f"다중 영역 JPG 저장 중...\n\n"
            f"완료: {completed} / {total}\n"
            f"현재 영역: {box_index}번"
        )

    def _clear_multi_jpeg_worker(self, worker, progress) -> dict:
        context = dict(getattr(self, "_multi_jpeg_context", {}) or {})
        try:
            if worker is not None and worker.isRunning() and not worker.wait(5000):
                log_error("multi JPEG worker terminal join timed out")
        except Exception as exc:
            log_error(f"multi JPEG worker terminal join failed: {exc}")
        try:
            progress.close()
        except Exception as exc:
            log_error(f"multi JPEG progress close failed: {exc}")
        if getattr(self, "_multi_jpeg_worker", None) is worker:
            self._multi_jpeg_worker = None
        if getattr(self, "_multi_jpeg_progress", None) is progress:
            self._multi_jpeg_progress = None
        self._multi_jpeg_context = None
        return context

    def _multi_jpeg_completed(self, worker, progress, outputs) -> None:
        context = self._clear_multi_jpeg_worker(worker, progress)
        output_paths = [Path(path) for path in list(outputs or [])]
        add_recent_paths = getattr(self, "add_recent_paths", None)
        if callable(add_recent_paths):
            add_recent_paths(output_paths)
        else:
            for output in output_paths:
                self.add_recent_path(output)
        out_dir = Path(context.get("output_dir") or (output_paths[0].parent if output_paths else ""))
        quality = int(context.get("quality", 92))
        resolution_percent = int(context.get("resolution_percent", 100))
        target_numbers = list(context.get("target_numbers") or [])
        QMessageBox.information(
            self,
            APP_DISPLAY_NAME,
            f"다중 영역 캡처 {len(output_paths)}개를 번호 순서대로 저장했습니다.\n"
            f"대상 번호: {', '.join(str(n) for n in target_numbers)}\n"
            f"JPG 품질: {quality}\n"
            f"출력 해상도: {resolution_percent}%\n\n"
            f"저장 폴더:\n{out_dir}",
        )
        try:
            os.startfile(str(out_dir))
        except Exception:
            pass
        self._restore_fixed_multi_after_capture()

    def _multi_jpeg_failed(self, worker, progress, message: str) -> None:
        self._clear_multi_jpeg_worker(worker, progress)
        log_error(f"multi selector JPEG worker failed: {message}")
        QMessageBox.warning(self, APP_DISPLAY_NAME, f"다중 영역 JPG 저장 중 오류가 발생했습니다.\n{message}")
        self._restore_fixed_multi_after_capture()

    def _multi_jpeg_cancelled(self, worker, progress) -> None:
        self._clear_multi_jpeg_worker(worker, progress)
        self.notify("다중 영역 JPG 저장을 취소했습니다.")
        self._restore_fixed_multi_after_capture()

    def _restore_fixed_multi_after_capture(self) -> None:
        selector = getattr(self, "fixed_selector", None)
        boxes = list(getattr(self, "multi_selectors", []))
        for fw in getattr(self, "_temporarily_hidden_flows", []):
            try:
                fw.show()
                fw.raise_()
            except Exception:
                pass
        self._temporarily_hidden_flows = []

        if selector:
            try:
                if getattr(self, "_fixed_selector_geometry", QRect()).isValid():
                    selector.setGeometry(self._fixed_selector_geometry)
                selector.show()
                selector.raise_()
            except Exception as e:
                log_error(f"restore fixed selector after multi capture failed: {e}")

        restore_visible = set(getattr(self, "_multi_capture_visible_numbers", []))
        for box in boxes:
            try:
                if int(getattr(box, "box_index", 0)) in restore_visible:
                    box.show()
                    box.raise_()
                else:
                    box.hide()
            except Exception:
                pass
        self._sync_fixed_multi_controller_state()

__all__ = ["MultiCaptureMixin"]
