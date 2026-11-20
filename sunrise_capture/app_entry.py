from __future__ import annotations

import sys

from .qt_bootstrap import configure_qt_environment
from .modules.core.windows_dpi import set_process_dpi_awareness

configure_qt_environment()
set_process_dpi_awareness()

from PySide6.QtCore import QTimer, Qt
from PySide6.QtWidgets import QApplication, QLabel, QMessageBox

from ._shared import APP_DISPLAY_NAME, ORG_NAME
from .core import (
    acquire_single_instance,
    app_icon,
    apply_global_button_style,
    ensure_dirs,
    install_topmost_message_box_filter,
    log_error,
    redact_existing_user_visible_records,
    show_user_manual_dialog,
)



def run_self_test() -> int:
    """Run the heavyweight GUI contract test behind a QApplication bootstrap.

    Several contract modules define QWidget subclasses and may initialize Qt
    widget resources while they are imported.  The source/build self-test must
    therefore create QApplication *before* importing those modules.
    """
    ensure_dirs()

    app = QApplication.instance()
    owns_app = app is None
    if app is None:
        app = QApplication([sys.argv[0], "--self-test"])
        app.setApplicationName(APP_DISPLAY_NAME)
        app.setOrganizationName(ORG_NAME)

    # Import only after QApplication exists.  This ordering is a build contract.
    from .modules.selftest.app_selftest import run_self_test as _run_self_test

    try:
        return int(_run_self_test())
    finally:
        if owns_app:
            try:
                app.processEvents()
                app.quit()
            except Exception as exc:
                log_error(f"nonfatal self-test QApplication shutdown failed: {exc}")




def _show_control_policy_message(message: str) -> None:
    """Show a Control-owned notice without leaking layout changes into normal UI."""
    box = QMessageBox()
    box.setWindowTitle(APP_DISPLAY_NAME)
    box.setIcon(QMessageBox.Warning)
    box.setText(str(message or "").strip())
    box.setStandardButtons(QMessageBox.Ok)
    box.setTextInteractionFlags(Qt.TextSelectableByMouse)
    for label in box.findChildren(QLabel):
        label.setWordWrap(True)
        label.setMinimumWidth(360)
        label.setMaximumWidth(620)
    box.exec()


def main():
    if any(arg.lower() in ("--self-test", "/self-test", "-self-test") for arg in sys.argv[1:]):
        sys.exit(run_self_test())

    if any(arg.lower() in ("--manual", "/manual", "-manual", "--manual-internal") for arg in sys.argv[1:]):
        ensure_dirs()
        redact_existing_user_visible_records()
        app = QApplication.instance() or QApplication(sys.argv)
        install_topmost_message_box_filter(app)
        apply_global_button_style(app)
        try:
            show_user_manual_dialog(None)
        except Exception as e:
            log_error(f"manual shortcut dialog failed: {e}")
            try:
                msg = QMessageBox()
                msg.setWindowTitle(APP_DISPLAY_NAME)
                msg.setIcon(QMessageBox.Warning)
                msg.setText(f"설명서 창을 열지 못했습니다.\n\n{e}")
                msg.setWindowFlag(Qt.WindowStaysOnTopHint, True)
                msg.exec()
            except Exception as exc:
                log_error(f"nonfatal app_entry.py:53: {exc}")
        return

    single_instance = acquire_single_instance()
    if single_instance is False:
        return

    ensure_dirs()
    redact_existing_user_visible_records()
    app = QApplication(sys.argv)
    install_topmost_message_box_filter(app)
    apply_global_button_style(app)
    app.setApplicationName(APP_DISPLAY_NAME)
    app.setWindowIcon(app_icon())
    app.setOrganizationName(ORG_NAME)
    app.setQuitOnLastWindowClosed(False)

    # Heavy GUI feature modules are imported only after runtime initialization.
    from .main_window import MainWindow

    w = MainWindow()
    w._single_instance_handle = single_instance

    # Sunrise Control is resolved before hotkeys, tray actions and normal UI
    # entry are enabled. The network read itself runs on a bounded QThread.
    from .modules.control.policy import ControlDecision
    from .modules.control.worker import ControlFetchThread

    explicit_show = any(arg.lower() in ("--show", "/show", "-show") for arg in sys.argv[1:])

    def apply_normal_visibility() -> None:
        tray_unavailable = not bool(getattr(w, "_tray_available", True))
        first_run = not bool(getattr(w.settings, "first_run_help_shown", False))
        if explicit_show or tray_unavailable or first_run:
            w.show()
            w.activateWindow()
        else:
            w.hide()

    def start_normal_runtime(decision: ControlDecision) -> None:
        w._control_update_policy = decision.update
        w._control_requires_update_now = bool(decision.update_required_now)
        w._control_message = decision.message

        if decision.update_required_now:
            # No normal business entry before the required updater path is resolved.
            w.check_for_updates(silent=True, auto_install=False)
            return

        w.activate_runtime_after_control()
        apply_normal_visibility()

        def post_control_startup() -> None:
            w.show_first_run_guide_if_needed()
            w.show_update_notice_if_needed()
            if decision.update != "block":
                # Mandatory startup discovery: if a newer version exists, the
                # dialog offers Update only; closing it exits the program.
                w.check_for_updates(silent=True, auto_install=False)

        QTimer.singleShot(500, post_control_startup)

    def finish_control(worker, decision_obj: object) -> None:
        if worker is not getattr(w, "_control_worker", None):
            return
        decision = decision_obj if isinstance(decision_obj, ControlDecision) else ControlDecision(
            source="fallback", operation="allow", update="block", minimum_version="",
            update_required_now=False, message="", control_revision=1,
            error_message="invalid control decision",
        )
        if decision.error_message:
            log_error("CONTROL_FETCH_FAIL")
            if decision.source == "cache":
                log_error(f"CONTROL_CACHE_USED revision={decision.control_revision}")
            else:
                log_error(f"CONTROL_FALLBACK_USED revision={decision.control_revision}")
        else:
            log_error(
                f"CONTROL_FETCH_OK source={decision.source} revision={decision.control_revision} "
                f"operation={decision.operation} update={decision.update}"
            )

        if decision.update_required_now:
            log_error(f"CONTROL_UPDATE_REQUIRED minimum_version={decision.minimum_version}")

        if decision.operation in {"maintenance", "block"}:
            log_error("CONTROL_MAINTENANCE" if decision.operation == "maintenance" else "CONTROL_BLOCK")
            default_message = (
                "현재 시스템 점검 중입니다. 잠시 후 다시 실행해 주세요."
                if decision.operation == "maintenance"
                else "현재 이 프로그램의 사용이 일시 중지되었습니다. 공지 또는 업데이트 안내를 확인해 주세요."
            )
            _show_control_policy_message(decision.message or default_message)
            QTimer.singleShot(0, w.quit_app)
            return

        start_normal_runtime(decision)

    def control_finished(worker) -> None:
        if getattr(w, "_control_worker", None) is worker:
            w._control_worker = None
        try:
            worker.deleteLater()
        except Exception as exc:
            log_error(f"Sunrise Control worker cleanup failed: {exc}")

    control_worker = ControlFetchThread(w)
    w._control_worker = control_worker
    control_worker.completed.connect(lambda decision, cw=control_worker: finish_control(cw, decision))
    control_worker.finished.connect(lambda cw=control_worker: control_finished(cw))
    try:
        control_worker.start()
    except Exception as exc:
        log_error(f"Sunrise Control worker start failed; fail-open fallback applied: {exc}")
        finish_control(
            control_worker,
            ControlDecision(
                source="fallback", operation="allow", update="block", minimum_version="",
                update_required_now=False, message="", control_revision=1, error_message=str(exc),
            ),
        )
        control_finished(control_worker)

    sys.exit(app.exec())

__all__ = ["main", "run_self_test"]
