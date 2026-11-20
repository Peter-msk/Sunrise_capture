from __future__ import annotations

from dataclasses import dataclass, field
from statistics import median
from PIL import Image

from .alignment import _choose_clean_seam_shift, estimate_vertical_shift
from .image_ops import _decode_image_part, _encode_image_part, _normalize_image
from .models import AlignmentError, StitchConfig, StitchDecision, StitchResult

@dataclass
class ScrollStitcher:
    """Incrementally joins scrolling-body frames.

    The first frame is stored in full.  Each later frame is aligned against the
    immediately previous frame; only the newly exposed bottom portion is added.
    """

    config: StitchConfig = field(default_factory=StitchConfig)
    _last_frame: Image.Image | None = field(default=None, init=False, repr=False)
    _parts: list[bytes] = field(default_factory=list, init=False, repr=False)
    _shifts: list[int] = field(default_factory=list, init=False, repr=False)
    _height: int = field(default=0, init=False)
    _width: int = field(default=0, init=False)

    def __post_init__(self) -> None:
        self.config.validate()

    @property
    def frame_count(self) -> int:
        return 0 if self._last_frame is None else 1 + len(self._shifts)

    @property
    def output_height(self) -> int:
        return self._height

    @property
    def expected_shift(self) -> int | None:
        if not self._shifts:
            return None
        recent = self._shifts[-6:]
        return int(round(median(recent)))

    def add_frame(self, frame: Image.Image) -> StitchResult:
        frame = _normalize_image(frame)
        if frame.width < 32 or frame.height < 64:
            raise ValueError("scroll frame is too small")

        if self._last_frame is None:
            self._last_frame = frame.copy()
            self._parts = [_encode_image_part(frame)]
            self._width = frame.width
            self._height = frame.height
            return StitchResult(
                decision=StitchDecision.FIRST,
                output_height=self._height,
                confidence=1.0,
                message="first frame accepted",
            )

        if frame.size != self._last_frame.size:
            raise AlignmentError(
                f"frame size changed: {self._last_frame.size} -> {frame.size}"
            )

        match = estimate_vertical_shift(
            self._last_frame,
            frame,
            self.config,
            expected_shift=self.expected_shift,
        )

        if match.unchanged:
            return StitchResult(
                decision=StitchDecision.END,
                shift=0,
                confidence=match.confidence,
                score=match.score,
                output_height=self._height,
                message="no additional scroll movement detected",
            )

        if match.confidence < self.config.minimum_confidence:
            return StitchResult(
                decision=StitchDecision.REJECTED,
                shift=match.shift,
                confidence=match.confidence,
                score=match.score,
                output_height=self._height,
                message="alignment confidence is below the safety threshold",
            )

        shift = _choose_clean_seam_shift(
            self._last_frame,
            frame,
            match.shift,
            self.config.seam_search_radius,
        )
        shift = max(1, min(frame.height, shift))
        new_height = self._height + shift
        if (
            new_height > self.config.max_output_height
            or self._width * new_height > self.config.max_output_pixels
        ):
            return StitchResult(
                decision=StitchDecision.END,
                shift=0,
                confidence=match.confidence,
                score=match.score,
                output_height=self._height,
                message="maximum output size reached",
            )

        new_part = frame.crop((0, frame.height - shift, frame.width, frame.height))
        self._parts.append(_encode_image_part(new_part))
        self._shifts.append(shift)
        self._last_frame = frame.copy()
        self._height = new_height
        return StitchResult(
            decision=StitchDecision.APPENDED,
            shift=shift,
            confidence=match.confidence,
            score=match.score,
            output_height=self._height,
            message="new scrolling content appended",
        )

    def build(self) -> Image.Image:
        if not self._parts:
            raise RuntimeError("no scroll frames were added")
        result = Image.new("RGB", (self._width, self._height), "white")
        y = 0
        for payload in self._parts:
            part = _decode_image_part(payload)
            result.paste(part, (0, y))
            y += part.height
            part.close()
        return result

    def close(self) -> None:
        """Release retained frame and compressed part buffers."""
        if self._last_frame is not None:
            self._last_frame.close()
        self._last_frame = None
        self._parts.clear()
        self._shifts.clear()
        self._height = 0
        self._width = 0

__all__ = ["ScrollStitcher"]
