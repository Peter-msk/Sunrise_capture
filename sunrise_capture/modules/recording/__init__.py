"""Recording engine and UI implementation modules."""

from .controller import ScreenRecorder
from .control_widget import RecordingControlWidget
from .quality import (
    RECORDING_QUALITY_PRESETS,
    RecordingQualityDialog,
    fit_recording_size,
    get_recording_quality_preset,
    recording_quality_summary,
)
from .worker import RecordingCaptureThread, RecordingEncoderThread, load_recording_dependencies, open_video_writer

__all__ = [
    "ScreenRecorder", "RecordingControlWidget", "RECORDING_QUALITY_PRESETS",
    "RecordingQualityDialog", "fit_recording_size", "get_recording_quality_preset",
    "recording_quality_summary", "RecordingCaptureThread", "RecordingEncoderThread",
    "load_recording_dependencies", "open_video_writer",
]
