from __future__ import annotations

from statistics import median
from typing import Sequence

from PIL import Image, ImageChops, ImageStat

from .image_ops import _normalize_image, _quick_difference
from .models import AlignmentError, MatchResult, StitchConfig, _Descriptor

def estimate_vertical_shift(
    previous: Image.Image,
    current: Image.Image,
    config: StitchConfig | None = None,
    *,
    expected_shift: int | None = None,
) -> MatchResult:
    """Estimate how many pixels the page moved upward.

    If content moved upward by ``d`` pixels, ``previous[d:]`` should align with
    ``current[:height-d]``.  The fixed header must already be removed before
    calling this function.
    """

    config = config or StitchConfig()
    config.validate()
    previous = _normalize_image(previous)
    current = _normalize_image(current)
    if previous.size != current.size:
        raise ValueError("images must have identical dimensions")

    unchanged_score = _quick_difference(previous, current, config.descriptor_width)
    if unchanged_score <= config.unchanged_score:
        confidence = max(0.0, 1.0 - unchanged_score / max(1.0, config.unchanged_score))
        return MatchResult(
            shift=0,
            overlap=previous.height,
            score=unchanged_score,
            confidence=confidence,
            unchanged=True,
            candidate_count=1,
        )

    prev_desc = _build_descriptor(previous, config)
    curr_desc = _build_descriptor(current, config)
    scaled_h = min(prev_desc.scaled_height, curr_desc.scaled_height)

    min_shift_native = max(
        config.min_shift_px,
        int(round(previous.height * config.min_shift_ratio)),
    )
    max_shift_native = min(
        previous.height - 8,
        int(round(previous.height * config.max_shift_ratio)),
    )
    if min_shift_native >= max_shift_native:
        raise AlignmentError("scroll frame has no usable overlap range")

    min_shift = max(1, int(round(min_shift_native * prev_desc.scale_y)))
    max_shift = min(scaled_h - 4, int(round(max_shift_native * prev_desc.scale_y)))
    if min_shift >= max_shift:
        raise AlignmentError("scaled overlap range is invalid")

    if expected_shift is not None and expected_shift > 0:
        expected_scaled = int(round(expected_shift * prev_desc.scale_y))
    else:
        # A four-notch browser wheel movement normally exposes roughly 30-65%
        # of a viewport.  This soft prior resolves repeated table-row patterns
        # without preventing smaller legitimate moves.
        expected_scaled = int(round(scaled_h * 0.58))

    coarse_step = max(1, scaled_h // 260)
    candidates: list[tuple[float, int]] = []
    for shift in range(min_shift, max_shift + 1, coarse_step):
        score = _descriptor_alignment_score(
            prev_desc.rows,
            curr_desc.rows,
            shift,
            config,
        )
        candidates.append((score, shift))

    candidates.sort(key=lambda item: item[0])
    if not candidates:
        raise AlignmentError("no alignment candidates")

    # Validate multiple descriptor candidates at native resolution.  Repeated
    # table rows can produce several excellent row-pattern matches; the actual
    # text and icons are retained by the native-resolution validation.
    seed_shifts: set[int] = set()
    for _score, scaled_shift in candidates[: min(36, len(candidates))]:
        for delta in range(-max(2, coarse_step), max(2, coarse_step) + 1):
            refined_scaled = scaled_shift + delta
            if min_shift <= refined_scaled <= max_shift:
                seed_shifts.add(refined_scaled)
    if expected_scaled is not None:
        for delta in range(-max(6, coarse_step * 3), max(6, coarse_step * 3) + 1):
            candidate = expected_scaled + delta
            if min_shift <= candidate <= max_shift:
                seed_shifts.add(candidate)

    refined: list[tuple[float, float, int]] = []
    for scaled_shift in sorted(seed_shifts):
        descriptor_score = _descriptor_alignment_score(
            prev_desc.rows,
            curr_desc.rows,
            scaled_shift,
            config,
        )
        native_center = int(round(scaled_shift / prev_desc.scale_y))
        native_radius = max(3, int(round(1.5 / max(0.05, prev_desc.scale_y))))
        for native_shift in range(
            max(min_shift_native, native_center - native_radius),
            min(max_shift_native, native_center + native_radius) + 1,
        ):
            visual_score = _validate_native_alignment(previous, current, native_shift)
            combined_score = descriptor_score * 0.05 + visual_score * 0.95
            combined_score = _apply_expected_shift_penalty(
                combined_score,
                int(round(native_shift * prev_desc.scale_y)),
                expected_scaled,
                config.expected_shift_tolerance,
            )
            combined_score += abs(native_shift - native_center) * 0.002
            refined.append((combined_score, visual_score, native_shift))

    refined.sort(key=lambda item: (item[0], item[1], -item[2]))
    if not refined:
        raise AlignmentError("no refined alignment candidates")
    combined_score, visual_score, native_shift = refined[0]
    descriptor_score = max(0.0, (combined_score - visual_score * 0.95) / 0.05)

    second_score = refined[1][0] if len(refined) > 1 else combined_score + 1.0
    uniqueness = max(0.0, min(1.0, (second_score - combined_score) / 8.0))
    base_confidence = max(0.0, 1.0 - combined_score / config.max_match_score)
    confidence = max(0.0, min(1.0, base_confidence * 0.88 + uniqueness * 0.12))

    return MatchResult(
        shift=native_shift,
        overlap=previous.height - native_shift,
        score=combined_score,
        confidence=confidence,
        unchanged=False,
        candidate_count=len(candidates) + len(refined),
    )

def _build_descriptor(image: Image.Image, config: StitchConfig) -> _Descriptor:
    width = min(config.descriptor_width, image.width)
    height = max(16, int(round(image.height * width / image.width)))
    gray = image.convert("L").resize((width, height), Image.Resampling.BILINEAR)
    data = memoryview(gray.tobytes())
    bins = config.descriptor_bins
    margin = max(1, width // 40)
    usable_width = max(bins, width - margin * 2)
    bin_width = max(1, usable_width // bins)
    rows: list[tuple[int, ...]] = []

    previous_means: list[int] | None = None
    for y in range(height):
        base = y * width
        means: list[int] = []
        for index in range(bins):
            start = margin + index * bin_width
            end = margin + (index + 1) * bin_width if index < bins - 1 else width - margin
            end = max(start + 1, min(width, end))
            segment = data[base + start : base + end]
            means.append(int(sum(segment) / len(segment)))
        if previous_means is None:
            gradients = [0] * bins
        else:
            gradients = [abs(value - previous_means[i]) for i, value in enumerate(means)]
        rows.append(tuple(means + gradients))
        previous_means = means

    return _Descriptor(
        rows=rows,
        source_height=image.height,
        scaled_height=height,
        scale_y=height / image.height,
    )

def _descriptor_alignment_score(
    previous_rows: Sequence[tuple[int, ...]],
    current_rows: Sequence[tuple[int, ...]],
    shift: int,
    config: StitchConfig,
) -> float:
    overlap = min(len(previous_rows) - shift, len(current_rows))
    if overlap < 6:
        return 255.0
    sample_step = max(1, overlap // config.coarse_row_samples)
    row_errors: list[float] = []
    for row_index in range(0, overlap, sample_step):
        prev_row = previous_rows[shift + row_index]
        curr_row = current_rows[row_index]
        error = sum(abs(a - b) for a, b in zip(prev_row, curr_row)) / len(prev_row)
        row_errors.append(error)

    if not row_errors:
        return 255.0
    row_errors.sort()
    trim = int(len(row_errors) * config.trim_ratio)
    if trim > 0 and len(row_errors) > trim * 2 + 2:
        row_errors = row_errors[trim:-trim]
    return sum(row_errors) / len(row_errors)

def _apply_expected_shift_penalty(
    score: float,
    shift: int,
    expected_shift: int | None,
    tolerance_ratio: float,
) -> float:
    if expected_shift is None or expected_shift <= 0:
        return score
    distance_ratio = abs(shift - expected_shift) / max(1.0, expected_shift)
    penalty = distance_ratio * 1.25
    if distance_ratio > tolerance_ratio:
        penalty += min(14.0, (distance_ratio - tolerance_ratio) * 8.0)
    return score + penalty

def _validate_native_alignment(
    previous: Image.Image,
    current: Image.Image,
    shift: int,
) -> float:
    overlap = previous.height - shift
    if overlap <= 4:
        return 255.0

    width = previous.width
    target_w = min(360, max(96, width))
    target_h = max(18, int(overlap * target_w / max(1, width)))
    prev_full = previous.crop((0, shift, width, previous.height)).convert("L")
    curr_full = current.crop((0, 0, width, overlap)).convert("L")
    prev_full = prev_full.resize((target_w, target_h), Image.Resampling.BILINEAR)
    curr_full = curr_full.resize((target_w, target_h), Image.Resampling.BILINEAR)
    full_score = float(
        ImageStat.Stat(ImageChops.difference(prev_full, curr_full)).mean[0]
    )

    # Also inspect three independent vertical bands.  The full-width score keeps
    # different row text distinguishable; the band median limits the influence
    # of one animated advertisement or floating button.
    bands = (
        (int(width * 0.04), int(width * 0.34)),
        (int(width * 0.35), int(width * 0.66)),
        (int(width * 0.67), int(width * 0.96)),
    )
    scores: list[float] = []
    sample_h = min(420, overlap)
    sample_top = max(0, (overlap - sample_h) // 2)
    for left, right in bands:
        if right <= left:
            continue
        prev_crop = previous.crop(
            (left, shift + sample_top, right, shift + sample_top + sample_h)
        ).convert("L")
        curr_crop = current.crop(
            (left, sample_top, right, sample_top + sample_h)
        ).convert("L")
        band_w = min(160, max(40, right - left))
        band_h = max(14, int(sample_h * band_w / max(1, right - left)))
        prev_crop = prev_crop.resize((band_w, band_h), Image.Resampling.BILINEAR)
        curr_crop = curr_crop.resize((band_w, band_h), Image.Resampling.BILINEAR)
        scores.append(
            float(ImageStat.Stat(ImageChops.difference(prev_crop, curr_crop)).mean[0])
        )

    band_score = float(median(scores)) if scores else full_score
    # Floating chat buttons, video controls and advertisements are commonly
    # confined to one side of a web page.  Give the median of the three bands
    # more weight than the full-width score so one animated side band cannot
    # pull repeated table rows onto the wrong seam.
    return full_score * 0.35 + band_score * 0.65

def _choose_clean_seam_shift(
    previous: Image.Image,
    current: Image.Image,
    estimated_shift: int,
    radius: int,
) -> int:
    """Refine the shift near the best candidate using overlap agreement."""

    if radius <= 0:
        return estimated_shift
    best_shift = estimated_shift
    best_score = float("inf")
    for shift in range(
        max(1, estimated_shift - radius),
        min(previous.height - 2, estimated_shift + radius) + 1,
    ):
        score = _validate_native_alignment(previous, current, shift)
        score += abs(shift - estimated_shift) * 0.10
        if score < best_score:
            best_score = score
            best_shift = shift
    return best_shift

__all__ = ["estimate_vertical_shift"]
