from __future__ import annotations

from dataclasses import dataclass
from enum import Enum

from ...version import APP_VERSION

MODULE_VERSION = APP_VERSION
MODULE_RELEASE_CODE = "REPEATABLE_TARGETED_WHEEL_NOTICE_COMPAT_STABILIZED"

class StitchDecision(str, Enum):
    FIRST = "first"
    APPENDED = "appended"
    END = "end"
    REJECTED = "rejected"


class AlignmentError(RuntimeError):
    """Raised when two consecutive frames cannot be aligned safely."""


@dataclass(frozen=True)
class MatchResult:
    shift: int
    overlap: int
    score: float
    confidence: float
    unchanged: bool = False
    candidate_count: int = 0


@dataclass(frozen=True)
class StitchResult:
    decision: StitchDecision
    shift: int = 0
    confidence: float = 0.0
    score: float = 0.0
    output_height: int = 0
    message: str = ""


@dataclass
class StitchConfig:
    min_shift_px: int = 4
    min_shift_ratio: float = 0.10
    max_shift_ratio: float = 0.92
    descriptor_width: int = 216
    descriptor_bins: int = 9
    coarse_row_samples: int = 84
    trim_ratio: float = 0.18
    unchanged_score: float = 2.4
    max_match_score: float = 30.0
    minimum_confidence: float = 0.68
    expected_shift_tolerance: float = 0.38
    max_output_height: int = 80000
    max_output_pixels: int = 100_000_000
    seam_search_radius: int = 12

    def validate(self) -> None:
        if self.min_shift_px < 1:
            raise ValueError("min_shift_px must be >= 1")
        if not 0.0 < self.min_shift_ratio < 1.0:
            raise ValueError("min_shift_ratio must be between 0 and 1")
        if not 0.0 < self.max_shift_ratio <= 1.0:
            raise ValueError("max_shift_ratio must be between 0 and 1")
        if self.min_shift_ratio >= self.max_shift_ratio:
            raise ValueError("min_shift_ratio must be lower than max_shift_ratio")
        if self.descriptor_width < 64:
            raise ValueError("descriptor_width is too small")
        if self.descriptor_bins < 3:
            raise ValueError("descriptor_bins must be >= 3")
        if not 0.0 <= self.trim_ratio < 0.45:
            raise ValueError("trim_ratio must be in [0, 0.45)")
        if not 0.0 <= self.minimum_confidence <= 1.0:
            raise ValueError("minimum_confidence must be in [0, 1]")
        if self.max_output_height < 1000:
            raise ValueError("max_output_height is too small")
        if self.max_output_pixels < 1_000_000:
            raise ValueError("max_output_pixels is too small")


@dataclass
class _Descriptor:
    rows: list[tuple[int, ...]]
    source_height: int
    scaled_height: int
    scale_y: float

@dataclass(frozen=True)
class CaptureRegion:
    x: int
    y: int
    width: int
    height: int
    fixed_height: int
    screen_index: int
    screen_x: int
    screen_y: int
    screen_width: int
    screen_height: int
    screen_name: str = ""
    device_pixel_ratio: float = 1.0

    @property
    def scroll_height(self) -> int:
        return self.height - self.fixed_height

    def validate(self) -> None:
        if self.width < 120:
            raise ValueError("선택 영역의 너비가 너무 작습니다.")
        if self.height < 180:
            raise ValueError("선택 영역의 높이가 너무 작습니다.")
        if self.fixed_height < 0:
            raise ValueError("고정 영역 높이는 음수일 수 없습니다.")
        if self.scroll_height < 100:
            raise ValueError("스크롤 영역 높이는 최소 100px 이상이어야 합니다.")


@dataclass
class ScrollCaptureSettings:
    wheel_notches: int = 3
    initial_hide_delay_ms: int = 320
    after_scroll_delay_ms: int = 120
    settle_interval_ms: int = 90
    settle_timeout_ms: int = 1400
    stable_score: float = 2.8
    stable_rounds: int = 2
    max_frames: int = 120
    max_output_height: int = 80000
    max_output_pixels: int = 100_000_000
    max_capture_seconds: int = 240
    minimum_confidence: float = 0.68
    stop_after_rejected_frames: int = 3
    stop_after_unchanged_attempts: int = 3
    use_fixed_region: bool = False
    fixed_region_ratio: float = 0.18

    def validate(self) -> None:
        if not 1 <= self.wheel_notches <= 12:
            raise ValueError("wheel_notches must be between 1 and 12")
        if self.max_frames < 2:
            raise ValueError("max_frames must be >= 2")
        if self.max_output_height < 1000:
            raise ValueError("max_output_height is too small")
        if self.max_output_pixels < 1_000_000:
            raise ValueError("max_output_pixels is too small")
        if not 10 <= self.max_capture_seconds <= 3600:
            raise ValueError("max_capture_seconds must be between 10 and 3600")
        if not 40 <= self.settle_timeout_ms <= 10_000:
            raise ValueError("settle_timeout_ms must be between 40 and 10000")
        if not 10 <= self.settle_interval_ms <= self.settle_timeout_ms:
            raise ValueError("settle_interval_ms is invalid")
        if not 1 <= self.stable_rounds <= 10:
            raise ValueError("stable_rounds must be between 1 and 10")
        if not 1 <= self.stop_after_rejected_frames <= 5:
            raise ValueError("stop_after_rejected_frames must be between 1 and 5")
        if not 2 <= self.stop_after_unchanged_attempts <= 8:
            raise ValueError("stop_after_unchanged_attempts must be between 2 and 8")
        if not 0.0 <= self.minimum_confidence <= 1.0:
            raise ValueError("minimum_confidence must be between 0 and 1")
        if not isinstance(self.use_fixed_region, bool):
            raise ValueError("use_fixed_region must be a boolean")
        if not 0.02 <= float(self.fixed_region_ratio) <= 0.75:
            raise ValueError("fixed_region_ratio must be between 0.02 and 0.75")


@dataclass(frozen=True)
class CaptureMetadata:
    frame_count: int
    output_width: int
    output_height: int
    fixed_height: int
    scroll_viewport_height: int
    stopped_reason: str
    minimum_confidence: float
    elapsed_seconds: float
    region: dict
    module_version: str = MODULE_VERSION
    release_code: str = MODULE_RELEASE_CODE


__all__ = [
    "MODULE_VERSION", "MODULE_RELEASE_CODE", "AlignmentError", "CaptureMetadata",
    "CaptureRegion", "MatchResult", "ScrollCaptureSettings", "StitchConfig",
    "StitchDecision", "StitchResult",
]
