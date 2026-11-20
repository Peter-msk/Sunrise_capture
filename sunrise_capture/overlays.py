from __future__ import annotations

"""Public overlay API backed by focused capture UI modules."""

from .modules.capture.area_overlay import ImmediateAreaCaptureOverlay
from .modules.capture.resize_overlay import MultiResizeTemplateOverlay
from .modules.capture.selection_overlay import CaptureSelectionOverlay
from .modules.capture.action_overlay import ActionButton, ActionOverlayBar

__all__ = [
    "ImmediateAreaCaptureOverlay", "MultiResizeTemplateOverlay",
    "CaptureSelectionOverlay", "ActionButton", "ActionOverlayBar",
]
