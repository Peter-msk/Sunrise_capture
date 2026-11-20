from __future__ import annotations

from .window_mixins.multi_capture import MultiCaptureMixin
from .window_mixins.multi_resize import MultiResizeMixin
from .window_mixins.multi_templates import MultiTemplateMixin


class MainWindowMultiMixin(MultiTemplateMixin, MultiResizeMixin, MultiCaptureMixin):
    """Composition point for multi-area capture workflows."""


__all__ = ["MainWindowMultiMixin"]
