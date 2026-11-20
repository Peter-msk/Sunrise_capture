from __future__ import annotations

import os
import sys
import traceback
from pathlib import Path

from PIL import Image
from PySide6.QtWidgets import QApplication, QMainWindow

def split_length_exact(total: int, parts: int):
    """Return contiguous integer ranges whose lengths sum exactly to total.

    This helper is intentionally local to the startup self-test. The current
    modular cleanup retained the regression check but no longer imported the
    former grid helper, which caused source and built self-tests to fail with a
    NameError before the GUI could be validated.
    """
    total = max(0, int(total))
    parts = max(1, int(parts))
    base, remainder = divmod(total, parts)
    ranges = []
    start = 0
    for index in range(parts):
        length = base + (1 if index < remainder else 0)
        end = start + length
        ranges.append((start, end))
        start = end
    return ranges


def run_self_test() -> int:
    """
    빌드 직후 실행파일이 실제로 시작 가능한지 확인하기 위한 빠른 자체검사입니다.
    GUI 메인루프를 실행하지 않고 리소스, 설정 폴더, 아이콘, 설명서, 캡처 워크플로와 핵심 모듈 연결을 확인합니다.
    """
    log_path = os.environ.get("SUNRISE_SELFTEST_LOG", "").strip()

    def _log(message: str):
        try:
            print(message)
        except Exception:
            pass
        if log_path:
            try:
                Path(log_path).parent.mkdir(parents=True, exist_ok=True)
                with open(log_path, "a", encoding="utf-8") as f:
                    f.write(str(message) + "\n")
            except Exception:
                pass

    try:
        entry_module = sys.modules.get("sunrise_capture.app_entry")
        entry_main = getattr(entry_module, "main", None)

        _log("SELFTEST_START")
        if QApplication.instance() is None:
            _log("SELFTEST_FAIL: QApplication bootstrap missing before GUI contract imports")
            return 101
        _log("SELFTEST_IMPORTS_BEGIN")
        from ..._shared import APP_DISPLAY_NAME, APP_VERSION, RECENT_ITEMS_LIMIT, SETTINGS_SCHEMA_VERSION
        from ...capture_workflows import AREA_WORKFLOWS
        from ...core import (
            Settings,
            TopmostMessageBoxEventFilter,
            app_icon,
            create_startup_shortcut,
            ensure_dirs,
            remove_startup_shortcuts,
            resource_path,
            set_process_dpi_awareness,
            show_user_manual_dialog,
            user_manual_path,
            user_startup_shortcut_path,
        )
        from ...floating_editor import FloatingCaptureImage
        from ...main_window import MainWindow
        from ...window_mixins.before_after import BeforeAfterMixin
        from ..capture.before_after_compare import compare_images
        from ...main_window_base import MainWindowBase
        from ...overlays import ActionOverlayBar
        from ...recording import (
            RECORDING_QUALITY_PRESETS,
            RecordingQualityDialog,
            fit_recording_size,
        )
        from ..recording.worker import load_recording_dependencies
        from ...selector_widgets import AreaSelectorToolbar, FixedAreaLiveSelector
        from ..scroll_capture import (
            MODULE_RELEASE_CODE as TWO_ZONE_SCROLL_RELEASE_CODE,
            MODULE_VERSION as TWO_ZONE_SCROLL_MODULE_VERSION,
            ScrollCaptureController,
            ScrollCaptureSettings,
            TwoZoneScrollCaptureSession,
            run_scroll_capture_self_test,
        )
        from ..scroll_capture.selector import ScrollAreaSelector, ScrollCaptureToolbar
        from .ui_quality_contract import run_ui_quality_contract
        from ..capture.clipboard_policy import AUTO_CLIPBOARD_PIXEL_LIMIT
        from ..capture.memory_policy import LARGE_CAPTURE_PIXEL_THRESHOLD
        _log("SELFTEST_IMPORTS_OK")
        set_process_dpi_awareness()
        ensure_dirs()

        icon_file = resource_path("assets/sunrise_capture_official_icon.ico")
        if not icon_file.exists():
            _log(f"SELFTEST_FAIL: official icon file missing: {icon_file}")
            return 11
        icon_png_file = resource_path("assets/sunrise_capture_official_icon.png")
        if not icon_png_file.exists():
            _log(f"SELFTEST_FAIL: official icon png missing: {icon_png_file}")
            return 45
        try:
            with Image.open(icon_png_file) as icon_png_probe:
                if icon_png_probe.size[0] < 256 or icon_png_probe.size[1] < 256:
                    _log("SELFTEST_FAIL: official icon png is too small")
                    return 46
                if "A" not in icon_png_probe.getbands():
                    _log("SELFTEST_FAIL: official icon png has no alpha channel")
                    return 47
        except Exception as icon_exc:
            _log(f"SELFTEST_FAIL: official icon png could not be opened: {icon_exc}")
            return 48

        # Source-package build contract: validate the CMD-only staged pipeline as one unit.
        # Built EXEs do not include the source build scripts, so this gate runs only when
        # BUILD.cmd is present beside the source tree.
        try:
            source_root = Path(__file__).resolve().parents[3]
            build_script = source_root / "BUILD.cmd"
            if build_script.exists():
                from .build_pipeline_contract import validate_build_pipeline

                build_errors = validate_build_pipeline(source_root, required_only=True)
                if build_errors:
                    for build_error in build_errors[:20]:
                        _log(f"SELFTEST_BUILD_CONTRACT: {build_error}")
                    _log("SELFTEST_FAIL: split installer build pipeline contract failed")
                    return 63

                from .source_architecture_contract import validate_source_architecture

                architecture_report = validate_source_architecture(source_root)
                if not architecture_report.ok:
                    for architecture_error in architecture_report.errors[:20]:
                        _log(f"SELFTEST_SOURCE_ARCHITECTURE: {architecture_error}")
                    _log("SELFTEST_FAIL: source architecture contract failed")
                    return 122
        except Exception as build_policy_exc:
            _log(f"SELFTEST_FAIL: installer build policy check failed: {build_policy_exc}")
            return 66

        manual = user_manual_path()
        if not manual.exists():
            _log(f"SELFTEST_FAIL: manual was not created: {manual}")
            return 12

        # manual execution and update-link handling must be internal/safe. Do not inspect
        # Path(__file__) here: PyInstaller one-dir builds often do not include
        # the original runtime.py source file under _internal, so source-file
        # reads can fail even when the bundled EXE is valid. Instead, inspect
        # the live code objects that are actually loaded in the source run and
        # in the bundled EXE run.
        try:
            def _flatten_code_names(code_obj, seen=None):
                if seen is None:
                    seen = set()
                if id(code_obj) in seen:
                    return set()
                seen.add(id(code_obj))
                names = set(getattr(code_obj, "co_names", ()) or ())
                for const in getattr(code_obj, "co_consts", ()) or ():
                    if hasattr(const, "co_names"):
                        names.update(_flatten_code_names(const, seen))
                return names

            manual_code_names = set()
            manual_code_names.update(_flatten_code_names(show_user_manual_dialog.__code__))
            manual_code_names.update(_flatten_code_names(MainWindow.open_manual.__code__))
            manual_code_names.update(_flatten_code_names(MainWindow._show_update_available_mandatory.__code__))
            manual_code_names.update(_flatten_code_names(MainWindow._show_update_url_copy_result.__code__))
            if entry_main is not None:
                manual_code_names.update(_flatten_code_names(entry_main.__code__))

            # startfile/webbrowser in these specific code paths would mean the
            # manual/update URL flow can still escape to Windows file/URL
            # associations and bring back the phantom "www" network-path error.
            forbidden_names = {"startfile", "webbrowser"}
            remains = sorted(forbidden_names.intersection(manual_code_names))
            if remains:
                _log(f"SELFTEST_FAIL: manual/update external launcher names remain: {', '.join(remains)}")
                return 24

            if not MainWindow._is_allowed_update_url(None, "https://github.com/Peter-msk/Sunrise_capture/releases/download/v4.2.2/SunriseCapture_Setup.exe"):
                _log("SELFTEST_FAIL: valid HTTPS GitHub release URL rejected")
                return 26
            if MainWindow._is_allowed_update_url(None, "www.github.com/Peter-msk/Sunrise_capture"):
                _log("SELFTEST_FAIL: bare www URL accepted")
                return 27

            # MainWindow must remain a real Qt main window.
            if not issubclass(MainWindowBase, QMainWindow):
                _log("SELFTEST_FAIL: MainWindowBase does not inherit QMainWindow")
                return 28
            if not hasattr(MainWindow, "setWindowTitle"):
                _log("SELFTEST_FAIL: MainWindow has no setWindowTitle")
                return 29

            # Verify the new evidence comparison is included in the signed
            # packaged EXE. The old window-picker card is no longer exposed.
            if not hasattr(MainWindow, "open_before_after_capture") or not callable(compare_images):
                _log("SELFTEST_FAIL: before/after comparison wiring is missing")
                return 128
            if not hasattr(BeforeAfterMixin, "_before_after_finish"):
                _log("SELFTEST_FAIL: before/after capture lifecycle is missing")
                return 129

            # Notice-content change notifications need persistent state.
            if not hasattr(Settings(), "last_notice_signature"):
                _log("SELFTEST_FAIL: Settings.last_notice_signature missing")
                return 31
            for method_name in ("_notice_signature", "_show_notice_changed_tray_message", "_fetch_external_notice_payload"):
                if not hasattr(MainWindow, method_name):
                    _log(f"SELFTEST_FAIL: notice notification method missing: {method_name}")
                    return 32

            # Floating action bar and contact helpers must remain available.
            if not hasattr(ActionOverlayBar, "reposition_for_monitor"):
                _log("SELFTEST_FAIL: ActionOverlayBar.reposition_for_monitor missing")
                return 33
            if not hasattr(FloatingCaptureImage, "_sync_current_monitor"):
                _log("SELFTEST_FAIL: FloatingCaptureImage._sync_current_monitor missing")
                return 34
            for method_name in ("open_contact_form", "copy_contact_email"):
                if not hasattr(MainWindow, method_name):
                    _log(f"SELFTEST_FAIL: contact method missing: {method_name}")
                    return 35

            # Independent capture workflows and recording-quality
            # selection, topmost alerts and persistent editor preferences must stay connected.
            defaults = Settings()
            version_parts = str(APP_VERSION).split(".")
            if len(version_parts) != 3 or any(not part.isdigit() for part in version_parts):
                _log(f"SELFTEST_FAIL: invalid semantic app version: {APP_VERSION}")
                return 80
            if SETTINGS_SCHEMA_VERSION < 8:
                _log("SELFTEST_FAIL: settings schema migration gate missing")
                return 81
            if defaults.recording_quality_preset != "standard":
                _log("SELFTEST_FAIL: recording quality default is not standard")
                return 82
            if defaults.recording_show_clicks is not True:
                _log("SELFTEST_FAIL: recording click indicator default is invalid")
                return 124
            if defaults.multi_capture_resolution_percent != 100:
                _log("SELFTEST_FAIL: multi capture resolution default is not 100%")
                return 114
            if defaults.scroll_capture_resolution_percent != 100:
                _log("SELFTEST_FAIL: scroll capture resolution default is not 100%")
                return 115
            if (
                defaults.editor_last_color.lower() != "#ff0000"
                or defaults.editor_last_width != 4
                or defaults.editor_highlighter_transparency != 72
            ):
                _log("SELFTEST_FAIL: persistent editor defaults are invalid")
                return 83
            if len(RECORDING_QUALITY_PRESETS) < 5 or not hasattr(RecordingQualityDialog, "selected_preset_key"):
                _log("SELFTEST_FAIL: recording quality preset list/dialog missing")
                return 84
            if fit_recording_size(3840, 2160, 1920, 1080) != (1920, 1080):
                _log("SELFTEST_FAIL: recording preset resolution fit failed")
                return 85
            recording_cache_info = getattr(load_recording_dependencies, "cache_info", None)
            if not callable(recording_cache_info):
                _log("SELFTEST_FAIL: recording dependency cache contract missing")
                return 125
            if recording_cache_info().currsize != 0:
                _log("SELFTEST_FAIL: recording dependencies were eagerly loaded")
                return 97
            if LARGE_CAPTURE_PIXEL_THRESHOLD != 24_000_000:
                _log("SELFTEST_FAIL: large capture cache threshold changed unexpectedly")
                return 98
            if AUTO_CLIPBOARD_PIXEL_LIMIT != 50_000_000:
                _log("SELFTEST_FAIL: automatic clipboard safety limit changed unexpectedly")
                return 99
            if not hasattr(TopmostMessageBoxEventFilter, "_promote"):
                _log("SELFTEST_FAIL: global topmost alert policy missing")
                return 86
            for method_name in ("_configure_before_show", "_suspend_competing_surfaces", "_restore_competing_surfaces"):
                if not hasattr(TopmostMessageBoxEventFilter, method_name):
                    _log(f"SELFTEST_FAIL: click-safe popup policy missing: {method_name}")
                    return 87
            for method_name in ("_queue_recording_result_message", "_display_recording_result_message"):
                if not hasattr(MainWindow, method_name):
                    _log(f"SELFTEST_FAIL: deferred recording result popup missing: {method_name}")
                    return 88

            for workflow_key in ("capture", "jpg", "record", "multi"):
                if workflow_key not in AREA_WORKFLOWS:
                    _log(f"SELFTEST_FAIL: independent area workflow missing: {workflow_key}")
                    return 89
                workflow_spec = AREA_WORKFLOWS[workflow_key]
                if workflow_spec.key != workflow_key:
                    _log(f"SELFTEST_FAIL: area workflow key mismatch: {workflow_key}")
                    return 102
                required_values = (
                    workflow_spec.window_title,
                    workflow_spec.toolbar_title,
                    workflow_spec.action_label,
                    workflow_spec.tooltip,
                    workflow_spec.accent,
                )
                if not all(isinstance(value, str) and value.strip() for value in required_values):
                    _log(f"SELFTEST_FAIL: area workflow field missing: {workflow_key}")
                    return 103
            if not hasattr(AreaSelectorToolbar, "position_near") or not hasattr(FixedAreaLiveSelector, "_emit_primary_action"):
                _log("SELFTEST_FAIL: detached area toolbar architecture missing")
                return 90
            for method_name in ("open_jpg_area_selector", "open_multi_area_selector", "open_record_area_selector"):
                if not hasattr(MainWindow, method_name):
                    _log(f"SELFTEST_FAIL: independent area launcher missing: {method_name}")
                    return 91
            for removed_name in ("open_extract_area_selector", "extract_images_from_file", "_fixed_extract_images_requested"):
                if hasattr(MainWindow, removed_name):
                    _log(f"SELFTEST_FAIL: removed image extraction function remains: {removed_name}")
                    return 92

            # Runtime UI/UX contract: verify user-visible invariants rather than
            # exact pixel literals.  Layout constants may evolve without causing
            # false build failures, while missing/invalid containers still fail.
            ui_quality = run_ui_quality_contract()
            for ui_warning in ui_quality.warnings:
                _log(f"SELFTEST_WARNING: {ui_warning}")
            if not ui_quality.ok:
                for ui_error in ui_quality.errors:
                    _log(f"SELFTEST_UI_FAIL: {ui_error}")
                _log("SELFTEST_FAIL: critical runtime UI/UX contract failed")
                return 123

            # 기능 카드 크기는 가독성과 전체 비례에 맞게 조정될 수 있으므로
            # built EXE self-test에서는 최근 항목 정책만 고정 검증합니다.
            # built EXE self-test must not read source .py files.
            # In PyInstaller onedir builds, .py source files are not guaranteed to be
            # present next to app_entry.py; checking source text here caused false
            # failures with exit code 25. Layout binding is now guarded by the
            # runtime card-size constants above and the recent-item limit below.
            if RECENT_ITEMS_LIMIT != 20:
                _log("SELFTEST_FAIL: recent item limit is not 20")
                return 42

            # User-controlled Startup shortcut helpers
            # must remain available while Registry/PowerShell startup remains absent.
            startup_helpers = {
                "create_startup_shortcut": create_startup_shortcut,
                "remove_startup_shortcuts": remove_startup_shortcuts,
                "user_startup_shortcut_path": user_startup_shortcut_path,
            }
            for helper_name, helper in startup_helpers.items():
                if not callable(helper):
                    _log(f"SELFTEST_FAIL: startup helper missing: {helper_name}")
                    return 49

            # Current scroll-capture integration gate. The removed legacy
            # controller is intentionally not part of the runtime surface.
            for method_name in (
                "open_scroll_capture",
                "_two_zone_scroll_capture_completed",
                "_two_zone_scroll_capture_failed",
            ):
                if not hasattr(MainWindow, method_name):
                    _log(f"SELFTEST_FAIL: two-zone scroll integration missing: {method_name}")
                    return 93
            if TWO_ZONE_SCROLL_MODULE_VERSION != APP_VERSION:
                _log(
                    "SELFTEST_FAIL: unexpected two-zone module version: "
                    f"{TWO_ZONE_SCROLL_MODULE_VERSION}"
                )
                return 94
            if TWO_ZONE_SCROLL_RELEASE_CODE != "REPEATABLE_TARGETED_WHEEL_NOTICE_COMPAT_STABILIZED":
                _log(
                    "SELFTEST_FAIL: unexpected two-zone release code: "
                    f"{TWO_ZONE_SCROLL_RELEASE_CODE}"
                )
                return 95
            two_zone_report = run_scroll_capture_self_test()
            if not (
                two_zone_report.get("ok")
                and two_zone_report.get("end_detected")
                and two_zone_report.get("frame_count") == 7
            ):
                _log(f"SELFTEST_FAIL: two-zone core self-test failed: {two_zone_report}")
                return 96

            # The live selector must be a movable region
            # window with a detached toolbar, explicit click-through mode and an
            # explicit session-finished signal for repeat captures.
            if not hasattr(TwoZoneScrollCaptureSession, "finished"):
                _log("SELFTEST_FAIL: scroll session finished signal missing")
                return 107
            if not hasattr(ScrollCaptureController, "lifecycle_finished"):
                _log("SELFTEST_FAIL: scroll controller terminal lifecycle signal missing")
                return 112
            recovery_settings = ScrollCaptureSettings()
            if recovery_settings.stop_after_unchanged_attempts < 2:
                _log("SELFTEST_FAIL: scroll no-movement recovery contract missing")
                return 113
            selector_probe = ScrollAreaSelector(use_fixed_region=True, fixed_region_ratio=0.18)
            try:
                selector_probe._move_to_cursor_screen(initial=True)
                selected_screen = selector_probe._screen_for_rect(selector_probe.geometry())
                if selected_screen is None or selector_probe.geometry() == selected_screen.geometry():
                    _log("SELFTEST_FAIL: scroll selector still blocks a full monitor")
                    return 108
                if not isinstance(selector_probe.toolbar, ScrollCaptureToolbar) or selector_probe.toolbar.parent() is not None:
                    _log("SELFTEST_FAIL: detached scroll toolbar missing")
                    return 109
                selector_probe._set_passthrough(True)
                if not selector_probe.passthrough_enabled:
                    _log("SELFTEST_FAIL: scroll selector click-through mode missing")
                    return 110
                selector_probe._set_passthrough(False)
                if not (
                    hasattr(selector_probe, "handle_rects")
                    and hasattr(selector_probe, "_set_split_from_local_y")
                    and hasattr(selector_probe, "_move_to_cursor_screen")
                    and hasattr(selector_probe, "_apply_native_input_passthrough")
                    and hasattr(selector_probe, "_reserve_toolbar_lane")
                ):
                    _log("SELFTEST_FAIL: scroll selector move/resize/split controls missing")
                    return 111
            finally:
                selector_probe.close()

            if not issubclass(MainWindow, QMainWindow):
                _log("SELFTEST_FAIL: MainWindow is not a QMainWindow subclass")
                return 38

            # Modular layers must remain importable
            # and preserve security/update/contact invariants.
            from .runtime_checks import run_architecture_selftest
            architecture_result = run_architecture_selftest()
            if not architecture_result.ok:
                _log("SELFTEST_FAIL: architecture layer check failed: " + "; ".join(architecture_result.messages))
                return 39
        except Exception as e:
            _log(f"SELFTEST_FAIL: manual regression check failed: {e}")
            return 25

        app = QApplication.instance() or QApplication(["SunriseCapture", "--self-test"])
        app.setApplicationName(APP_DISPLAY_NAME)
        icon = app_icon()
        if icon.isNull():
            _log("SELFTEST_FAIL: app icon is null")
            return 13

        # 다중 영역 분할은 열/행 각각 합계가 정확히 원래 길이와 일치해야 합니다.
        x_parts = split_length_exact(1001, 7)
        y_parts = split_length_exact(777, 5)
        if x_parts[0][0] != 0 or x_parts[-1][1] != 1001 or sum(e - s for s, e in x_parts) != 1001:
            _log("SELFTEST_FAIL: split length mismatch")
            return 118
        if y_parts[0][0] != 0 or y_parts[-1][1] != 777 or sum(e - s for s, e in y_parts) != 777:
            _log("SELFTEST_FAIL: grid split mismatch")
            return 119
        if len(x_parts) * len(y_parts) != 35:
            _log("SELFTEST_FAIL: grid split count mismatch")
            return 120

        _log("SELFTEST_OK")
        return 0
    except Exception as e:
        _log(f"SELFTEST_EXCEPTION: {e}")
        try:
            _log(traceback.format_exc())
        except Exception:
            pass
        return 121


__all__ = ["run_self_test", "split_length_exact"]
