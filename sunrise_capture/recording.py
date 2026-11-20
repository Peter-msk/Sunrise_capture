from __future__ import annotations

"""Public recording API.

Implementation is split into focused quality, controller, control-widget and worker modules.
"""

from .modules.recording.quality import (
    RECORDING_QUALITY_PRESETS,
    RecordingQualityDialog,
    fit_recording_size,
    get_recording_quality_preset,
    recording_quality_summary,
)
from .modules.recording.controller import ScreenRecorder
from .modules.recording.control_widget import RecordingControlWidget

__all__ = [
    "RECORDING_QUALITY_PRESETS",
    "RecordingQualityDialog",
    "fit_recording_size",
    "get_recording_quality_preset",
    "recording_quality_summary",
    "ScreenRecorder",
    "RecordingControlWidget",
]
