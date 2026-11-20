from __future__ import annotations

"""Update and notice behavior composed from focused mixins."""

from .window_mixins.notice import NoticeMixin
from .window_mixins.update_check import UpdateCheckMixin
from .window_mixins.update_common import UpdateCommonMixin
from .window_mixins.update_download import UpdateDownloadMixin
from .window_mixins.updater_launch import UpdaterLaunchMixin


class MainWindowUpdateMixin(
    UpdateCommonMixin,
    NoticeMixin,
    UpdateCheckMixin,
    UpdateDownloadMixin,
    UpdaterLaunchMixin,
):
    """Composition point for update and notice MainWindow behavior."""


__all__ = ["MainWindowUpdateMixin"]
