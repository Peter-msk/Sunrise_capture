from __future__ import annotations

"""Public floating-image and annotation editor exports."""

from .modules.capture.floating_image import FloatingCaptureImage
from .modules.editor.canvas import AnnotationCanvas
from .modules.editor.dialog import EditorDialog

__all__ = ["FloatingCaptureImage", "AnnotationCanvas", "EditorDialog"]
