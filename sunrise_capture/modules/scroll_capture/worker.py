from __future__ import annotations

import os
import threading
import time
import traceback
from dataclasses import asdict

from PIL import Image

from .engine import ScrollStitcher, compose_fixed_and_scroll
from .models import CaptureMetadata, CaptureRegion, ScrollCaptureSettings, StitchConfig, StitchDecision
from .native_capture import grab_frame, native_fixed_height, to_native_region, wait_for_stable_frame
from .native_scroll import activate_scroll_target, move_cursor_to_scroll_center, send_wheel_down
from .qt_compat import QT_IMPORT_ERROR, QObject, Signal

if QT_IMPORT_ERROR is None:
    class ScrollCaptureWorker(QObject):
        progress = Signal(int, int, str)
        completed = Signal(object, object)
        failed = Signal(str, str)
        finished = Signal()

        def __init__(
            self,
            region: CaptureRegion,
            settings: ScrollCaptureSettings,
        ) -> None:
            super().__init__()
            self.region = region
            self.settings = settings
            self._stop_event = threading.Event()

        def request_stop(self) -> None:
            self._stop_event.set()

        def run(self) -> None:
            started = time.monotonic()
            try:
                self.settings.validate()
                self.region.validate()
                if os.name != "nt":
                    raise RuntimeError("실제 스크롤 캡처는 Windows에서만 실행할 수 있습니다.")
                try:
                    import mss
                except ModuleNotFoundError as exc:
                    raise RuntimeError(
                        "mss 모듈이 없습니다. requirements.txt에 mss>=9.0을 추가하세요."
                    ) from exc

                stitch_config = StitchConfig(
                    max_output_height=self.settings.max_output_height,
                    max_output_pixels=self.settings.max_output_pixels,
                    minimum_confidence=self.settings.minimum_confidence,
                    max_shift_ratio=0.88,
                )
                stitcher = ScrollStitcher(stitch_config)
                rejected = 0
                unchanged_attempts = 0
                stopped_reason = "completed"
                fixed_image: Image.Image | None = None
                minimum_confidence = 1.0

                with mss.MSS() as sct:
                    native_region = to_native_region(self.region, sct.monitors)
                    fixed_native_height = native_fixed_height(self.region, native_region)
                    move_cursor_to_scroll_center(native_region, fixed_native_height)
                    target_hwnd = activate_scroll_target(
                        native_region,
                        fixed_native_height,
                    )
                    first = grab_frame(sct, native_region)
                    if fixed_native_height > 0:
                        fixed_image = first.crop(
                            (0, 0, first.width, fixed_native_height)
                        ).copy()
                    scroll_frame = first.crop(
                        (0, fixed_native_height, first.width, first.height)
                    ).copy()
                    first.close()
                    stitcher.add_frame(scroll_frame)
                    scroll_frame.close()
                    self.progress.emit(
                        1,
                        stitcher.output_height,
                        "최초 화면을 캡처했습니다.",
                    )

                    for frame_no in range(2, self.settings.max_frames + 1):
                        if time.monotonic() - started >= self.settings.max_capture_seconds:
                            stopped_reason = "max_capture_seconds"
                            break
                        if self._stop_event.is_set():
                            stopped_reason = "user_stop"
                            break
                        target_hwnd = activate_scroll_target(
                            native_region,
                            fixed_native_height,
                            target_hwnd,
                        )
                        wheel_notches = 1 if (rejected or unchanged_attempts) else self.settings.wheel_notches
                        send_wheel_down(
                            wheel_notches,
                            target_hwnd=target_hwnd,
                            native_region=native_region,
                            fixed_height=fixed_native_height,
                            direct_to_target=bool(unchanged_attempts or rejected),
                        )
                        time.sleep(self.settings.after_scroll_delay_ms / 1000.0)
                        current_full = wait_for_stable_frame(
                            sct,
                            native_region,
                            fixed_native_height,
                            self.settings,
                            self._stop_event,
                        )
                        current = current_full.crop(
                            (0, fixed_native_height, current_full.width, current_full.height)
                        ).copy()
                        result = stitcher.add_frame(current)
                        current.close()
                        current_full.close()

                        if result.decision == StitchDecision.END:
                            if result.message == "no additional scroll movement detected":
                                unchanged_attempts += 1
                                if unchanged_attempts < self.settings.stop_after_unchanged_attempts:
                                    self.progress.emit(
                                        frame_no,
                                        stitcher.output_height,
                                        "스크롤 움직임이 없어 대상 창을 다시 활성화한 뒤 재시도합니다.",
                                    )
                                    continue
                            stopped_reason = result.message or "page_end"
                            self.progress.emit(
                                frame_no,
                                stitcher.output_height,
                                "연속 무이동을 확인해 페이지 끝으로 처리했습니다.",
                            )
                            break
                        if result.decision == StitchDecision.REJECTED:
                            rejected += 1
                            self.progress.emit(
                                frame_no,
                                stitcher.output_height,
                                "경계 신뢰도가 낮아 대상 재활성화 후 재시도합니다.",
                            )
                            if rejected >= self.settings.stop_after_rejected_frames:
                                stopped_reason = "alignment_rejected"
                                break
                            continue
                        rejected = 0
                        unchanged_attempts = 0
                        minimum_confidence = min(minimum_confidence, result.confidence)
                        self.progress.emit(
                            frame_no,
                            stitcher.output_height,
                            (
                                f"{frame_no}번째 화면 연결 · 이동 {result.shift}px · "
                                f"신뢰도 {result.confidence * 100:.1f}%"
                            ),
                        )
                    else:
                        stopped_reason = "max_frames"

                accepted_frame_count = stitcher.frame_count
                scroll_body = stitcher.build()
                if fixed_image is not None and (
                    fixed_image.width * (fixed_image.height + scroll_body.height)
                    > self.settings.max_output_pixels
                ):
                    scroll_body.close()
                    raise RuntimeError("최종 이미지가 안전한 최대 픽셀 수를 초과했습니다.")
                fixed_output_height = 0 if fixed_image is None else fixed_image.height
                scroll_viewport_height = native_region["height"] - fixed_native_height
                final_image = compose_fixed_and_scroll(fixed_image, scroll_body)
                scroll_body.close()
                if fixed_image is not None:
                    fixed_image.close()
                    fixed_image = None
                elapsed = time.monotonic() - started
                metadata = CaptureMetadata(
                    frame_count=accepted_frame_count,
                    output_width=final_image.width,
                    output_height=final_image.height,
                    fixed_height=fixed_output_height,
                    scroll_viewport_height=scroll_viewport_height,
                    stopped_reason=stopped_reason,
                    minimum_confidence=minimum_confidence,
                    elapsed_seconds=elapsed,
                    region=asdict(self.region),
                )
                stitcher.close()
                self.completed.emit(final_image, metadata)
            except Exception as exc:  # noqa: BLE001
                self.failed.emit(str(exc), traceback.format_exc())
            finally:
                try:
                    if "stitcher" in locals() and stitcher is not None:
                        stitcher.close()
                    if "fixed_image" in locals() and fixed_image is not None:
                        fixed_image.close()
                except Exception:
                    pass
                self.finished.emit()


else:
    class ScrollCaptureWorker:  # pragma: no cover
        def __init__(self, *_args, **_kwargs) -> None:
            raise RuntimeError(f"PySide6를 불러올 수 없습니다: {QT_IMPORT_ERROR}")

__all__ = ["ScrollCaptureWorker"]
