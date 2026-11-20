from __future__ import annotations

"""Stable public facade for Sunrise Capture core services.

Implementations live in focused modules under ``sunrise_capture.modules``.
Existing imports remain supported without keeping a monolithic implementation.
"""

from .modules.core.app_resources import (
    app_data_dir, app_icon, default_capture_dir, ensure_dirs, resource_candidates,
    resource_path, show_user_manual_dialog, user_manual_path,
)
from .modules.core.diagnostics import (
    collect_diagnostics, excepthook, public_product_identity,
    redact_existing_user_visible_records, save_diagnostics_file,
)
from .modules.core.logging_service import (
    diagnostics_path, error_log_path, log_error, log_info, log_path, logs_dir,
    redact_sensitive_public_text,
)
from .modules.core.hotkeys import parse_hotkey
from .modules.core.settings_model import Settings
from .modules.core.settings_safety import sanitize_settings_payload
from .modules.core.settings_store import (
    backup_broken_settings, ensure_valid_save_dir, load_settings, save_settings, settings_file,
)
from .modules.core.windows_dpi import set_process_dpi_awareness
from .modules.platform_windows.screen_capture import (
    active_window_rect, crop_global_rect, grab_monitor, grab_virtual_screen,
    monitor_for_rect, monitors,
)
from .modules.platform_windows.startup import (
    acquire_single_instance, create_startup_shortcut, is_startup_registered,
    remove_startup_shortcuts, startup_shortcut_candidates,
    startup_target_for_current_process, user_startup_shortcut_path,
)
from .modules.storage.image_convert import pil_to_pixmap, pil_to_qimage, pixmap_to_pil, qimage_to_pil
from .modules.storage.image_store import (
    add_border_to_image, next_filename, save_as_dialog, save_pil_image, save_pil_image_jpg_direct,
)
from .modules.ui.message_boxes import TopmostMessageBoxEventFilter, install_topmost_message_box_filter
from .modules.ui.style import apply_global_button_style



__all__ = [
    "app_data_dir", "app_icon", "default_capture_dir", "ensure_dirs",
    "resource_candidates", "resource_path", "show_user_manual_dialog", "user_manual_path",
    "collect_diagnostics", "excepthook", "public_product_identity",
    "redact_existing_user_visible_records", "save_diagnostics_file",
    "diagnostics_path", "error_log_path", "log_error", "log_info", "log_path", "logs_dir",
    "redact_sensitive_public_text", "parse_hotkey", "Settings", "sanitize_settings_payload",
    "backup_broken_settings", "ensure_valid_save_dir", "load_settings", "save_settings", "settings_file",
    "set_process_dpi_awareness", "active_window_rect", "crop_global_rect", "grab_monitor",
    "grab_virtual_screen", "monitor_for_rect", "monitors", "acquire_single_instance",
    "create_startup_shortcut", "is_startup_registered", "remove_startup_shortcuts",
    "startup_shortcut_candidates", "startup_target_for_current_process", "user_startup_shortcut_path",
    "pil_to_pixmap", "pil_to_qimage", "pixmap_to_pil", "qimage_to_pil", "add_border_to_image",
    "next_filename", "save_as_dialog", "save_pil_image", "save_pil_image_jpg_direct",
    "TopmostMessageBoxEventFilter", "install_topmost_message_box_filter", "apply_global_button_style",
]
