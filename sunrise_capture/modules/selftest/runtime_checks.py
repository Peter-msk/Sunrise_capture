from __future__ import annotations

import importlib
from dataclasses import dataclass
from pathlib import Path

from typing import List

from ..._shared import APP_VERSION, CONTACT_EMAIL_DEFAULT, NOTICE_CHECK_INTERVAL_MINUTES_DEFAULT, SETTINGS_SCHEMA_VERSION, UPDATE_INFO_URL_DEFAULT, PRODUCT_ID, SECURITY_PROFILE, UPDATE_POLICY_ID, RUNTIME_POWERSHELL_POLICY, RUNTIME_REGISTRY_WRITE_POLICY
from .. import ARCHITECTURE_VERSION, LAYER_NAMES, SELFTEST_IMPORT_LAYERS, qualified_layer_module

REQUIRED_LAYER_MODULES = tuple(qualified_layer_module(name) for name in SELFTEST_IMPORT_LAYERS)

@dataclass
class ArchitectureCheckResult:
    ok: bool
    messages: List[str]

def run_architecture_selftest() -> ArchitectureCheckResult:
    messages: List[str] = []

    version_parts = str(APP_VERSION).split(".")
    if len(version_parts) != 3 or not all(part.isdigit() for part in version_parts):
        messages.append(f"APP_VERSION is not semantic version x.y.z: {APP_VERSION}")

    if PRODUCT_ID != "SUNRISE-CAPTURE-WIN-DESKTOP":
        messages.append("product identity mismatch")
    if SECURITY_PROFILE != "ENTERPRISE_SAFE_UPDATE_POLICY":
        messages.append("security profile mismatch")
    if UPDATE_POLICY_ID != "NO_POWERSHELL_NO_RUNTIME_REGISTRY":
        messages.append("update policy mismatch")
    if RUNTIME_POWERSHELL_POLICY != "DISABLED" or RUNTIME_REGISTRY_WRITE_POLICY != "DISABLED":
        messages.append("runtime enterprise policy mismatch")

    if CONTACT_EMAIL_DEFAULT != "ceo.k.sunrise@gmail.com":
        messages.append("contact email mismatch")

    if int(NOTICE_CHECK_INTERVAL_MINUTES_DEFAULT) != 60:
        messages.append("notice default interval is not 60 minutes")

    if int(SETTINGS_SCHEMA_VERSION) < 2:
        messages.append("settings schema version is not migration-safe")

    if ARCHITECTURE_VERSION != APP_VERSION:
        messages.append(
            f"architecture version mismatch: architecture={ARCHITECTURE_VERSION}, app={APP_VERSION}"
        )
    if len(LAYER_NAMES) != len(set(LAYER_NAMES)):
        messages.append("duplicate names in canonical layer inventory")
    unknown_selftest_layers = sorted(set(SELFTEST_IMPORT_LAYERS) - set(LAYER_NAMES))
    if unknown_selftest_layers:
        messages.append(
            "self-test layer inventory contains unknown layers: "
            + ", ".join(unknown_selftest_layers)
        )

    for mod_name in REQUIRED_LAYER_MODULES:
        try:
            importlib.import_module(mod_name)
        except Exception as exc:
            messages.append(f"module import failed: {mod_name}: {exc}")

    try:
        from ..update import is_allowed_update_url, is_valid_sha256, notice_signature, version_tuple
        if not is_allowed_update_url("https://github.com/Peter-msk/Sunrise_capture/releases/download/v4.2.2/SunriseCapture_Setup.exe"):
            messages.append("valid GitHub HTTPS update URL rejected")
        if is_allowed_update_url("www.github.com/Peter-msk/Sunrise_capture"):
            messages.append("bare www URL accepted")
        if not is_valid_sha256("a" * 64):
            messages.append("valid SHA256 rejected")
        if is_valid_sha256("not-a-sha"):
            messages.append("invalid SHA256 accepted")
        if version_tuple("1.0.1") <= version_tuple("1.0.0"):
            messages.append("version comparison failed")
        if not notice_signature("공지", source="notice", version=APP_VERSION).startswith("sha256:"):
            messages.append("notice signature failed")
    except Exception as exc:
        messages.append(f"update layer self-test failed: {exc}")

    try:
        from ..core import Settings, sanitize_settings_payload
        bad_payload = {
            "settings_schema_version": 0,
            "update_info_url": "www.github.com/Peter-msk/Sunrise_capture/latest.json",
            "notice_info_url": "github.com/Peter-msk/Sunrise_capture/notice.txt",
            "image_format": "EXE",
            "jpeg_quality": 999,
            "notice_check_interval_minutes": 1,
            "file_prefix": "bad/name:*?",
            "unknown_command": "unsafe-command-placeholder",
        }
        sanitized, changed, notes = sanitize_settings_payload(bad_payload)
        if not changed:
            messages.append("unsafe settings payload did not trigger migration")
        if sanitized.update_info_url != UPDATE_INFO_URL_DEFAULT:
            messages.append("unsafe update_info_url was not reset")
        if sanitized.image_format not in {"PNG", "JPG"}:
            messages.append("unsafe image_format was not normalized")
        if sanitized.notice_check_interval_minutes < 15:
            messages.append("notice interval lower bound failed")
        if not hasattr(Settings(), "settings_schema_version"):
            messages.append("Settings.settings_schema_version missing")
    except Exception as exc:
        messages.append(f"settings safety self-test failed: {exc}")

    try:
        # built EXE self-test must not depend on bundled .py source files.
        # PyInstaller onedir builds normally ship bytecode/modules, not the original
        # main_window_update.py/main_window_misc.py files. Earlier builds tried to
        # read those source files and could fail the built EXE self-test with exit
        # code 39 even when the runtime was valid.
        forbidden_ps = "power" + "shell.exe"
        forbidden_helper = "SunriseCapture_Update" + "_Launcher.ps1"
        forbidden_registry_api = "win" + "reg"

        def _collect_runtime_tokens(obj, seen=None):
            if seen is None:
                seen = set()
            if id(obj) in seen:
                return set()
            seen.add(id(obj))
            tokens = set()
            code_obj = getattr(obj, "__code__", obj)
            if hasattr(code_obj, "co_names"):
                tokens.update(str(x) for x in (getattr(code_obj, "co_names", ()) or ()))
                for const in (getattr(code_obj, "co_consts", ()) or ()):
                    if isinstance(const, str):
                        tokens.add(const)
                    elif hasattr(const, "co_names"):
                        tokens.update(_collect_runtime_tokens(const, seen))
            return tokens

        def _collect_module_tokens(module):
            tokens = set()
            for name, value in vars(module).items():
                tokens.add(str(name))
                if isinstance(value, str):
                    tokens.add(value)
                elif hasattr(value, "__code__"):
                    tokens.update(_collect_runtime_tokens(value))
                elif isinstance(value, type):
                    for attr in vars(value).values():
                        if hasattr(attr, "__code__"):
                            tokens.update(_collect_runtime_tokens(attr))
            return tokens

        try:
            from ... import main_window_update as update_module
            from ... import main_window_misc as misc_module
            from ... import _shared as shared_module
            update_tokens = _collect_module_tokens(update_module)
            misc_tokens = _collect_module_tokens(misc_module)
            shared_tokens = _collect_module_tokens(shared_module)
        except Exception as token_exc:
            messages.append(f"enterprise policy runtime module inspection failed: {token_exc}")
            update_tokens = misc_tokens = shared_tokens = set()

        update_joined = "\n".join(str(t) for t in update_tokens)
        misc_shared_tokens = set(misc_tokens) | set(shared_tokens)

        if forbidden_ps in update_joined or forbidden_helper in update_joined:
            messages.append("enterprise policy violation: runtime PowerShell updater helper remains")
        if forbidden_registry_api in misc_shared_tokens or "winreg" in misc_shared_tokens:
            messages.append("enterprise policy violation: runtime registry startup code remains")

        # Source-tree runs can still perform the stricter text scan. Built EXE runs
        # skip missing source files and rely on the runtime token scan above.
        package_root = Path(__file__).resolve().parents[2]
        source_files = [
            package_root / "main_window_update.py",
            package_root / "main_window_misc.py",
            package_root / "_shared.py",
        ]
        if all(path.exists() for path in source_files):
            update_text = source_files[0].read_text(encoding="utf-8", errors="replace")
            misc_text = source_files[1].read_text(encoding="utf-8", errors="replace")
            shared_text = source_files[2].read_text(encoding="utf-8", errors="replace")
            if forbidden_ps in update_text or forbidden_helper in update_text:
                messages.append("enterprise policy violation: runtime PowerShell updater helper remains")
            forbidden_registry_dot = "win" + "reg."
            if forbidden_registry_dot in misc_text or forbidden_registry_dot in shared_text:
                messages.append("enterprise policy violation: runtime registry startup code remains")
            forbidden_registry_import = "import " + "winreg"
            if forbidden_registry_import in shared_text:
                messages.append("enterprise policy violation: winreg import remains in shared runtime")
    except Exception as exc:
        messages.append(f"enterprise policy self-test failed: {exc}")

    try:
        from ..security import TRUST_PACKAGE_FILES, ALLOWED_NETWORK_ENDPOINTS, SIGNING_CERT_SUBJECT
        required = {
            "README_SECURITY_TRUST_PACKAGE.txt",
            "01_PROGRAM_OVERVIEW.txt",
            "02_SIGNING_CERTIFICATE_INFO.txt",
            "03_FILE_HASHES.txt",
            "04_NETWORK_ENDPOINTS.txt",
            f"SECURITY_ALLOWLIST_REQUEST_v{APP_VERSION}.txt",
            "SECURITY_ALLOWLIST_REQUEST_PRODUCT_FAMILY.txt",
            "10_PRODUCT_IDENTITY.txt",
            "sunrise_capture_product_manifest.json",
            "09_SETTINGS_PERSISTENCE_SECURITY.txt",
        }
        missing = sorted(required.difference(set(TRUST_PACKAGE_FILES)))
        if missing:
            messages.append("trust package manifest missing: " + ", ".join(missing))
        if not any("latest.json" in endpoint for endpoint in ALLOWED_NETWORK_ENDPOINTS):
            messages.append("network policy latest.json endpoint missing")
        if "Self-Signed" not in SIGNING_CERT_SUBJECT:
            messages.append("signing cert subject mismatch")
    except Exception as exc:
        messages.append(f"security layer self-test failed: {exc}")

    return ArchitectureCheckResult(ok=not messages, messages=messages)

__all__ = ["ArchitectureCheckResult", "REQUIRED_LAYER_MODULES", "run_architecture_selftest"]
