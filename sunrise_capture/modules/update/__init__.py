from __future__ import annotations

"""Update layer: manifest, URL, version, notice-signature, and SHA256 checks."""

from .version_compare import version_tuple, version_display_text, is_newer_version
from .url_policy import is_allowed_final_update_url, is_allowed_update_url, safe_update_url_error_text
from .sha256_verify import sha256_file, is_valid_sha256, verify_sha256
from .notice_signature import normalize_notice_text_for_signature, notice_signature
from .manifest import MAX_UPDATE_DOWNLOAD_BYTES, normalize_update_manifest

__all__ = [
    "version_tuple", "version_display_text", "is_newer_version",
    "is_allowed_final_update_url", "is_allowed_update_url", "safe_update_url_error_text",
    "sha256_file", "is_valid_sha256", "verify_sha256",
    "normalize_notice_text_for_signature", "notice_signature",
    "MAX_UPDATE_DOWNLOAD_BYTES", "normalize_update_manifest",
]
