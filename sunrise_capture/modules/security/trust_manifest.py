from __future__ import annotations

from ...version import APP_VERSION

TRUST_PACKAGE_FILES = (
    "README_SECURITY_TRUST_PACKAGE.txt",
    "01_PROGRAM_OVERVIEW.txt",
    "02_SIGNING_CERTIFICATE_INFO.txt",
    "03_FILE_HASHES.txt",
    "04_NETWORK_ENDPOINTS.txt",
    "05_INSTALL_PATHS.txt",
    "06_BEHAVIOR_DESCRIPTION.txt",
    "07_UPDATE_POLICY.txt",
    "08_RELEASE_HISTORY.txt",
    "09_SETTINGS_PERSISTENCE_SECURITY.txt",
    "SIGNATURE_VERIFY_RESULT.txt",
    f"SECURITY_ALLOWLIST_REQUEST_v{APP_VERSION}.txt",
    "SECURITY_ALLOWLIST_REQUEST_PRODUCT_FAMILY.txt",
    "10_PRODUCT_IDENTITY.txt",
    "sunrise_capture_product_manifest.json",
    "SunriseCapture_SelfSigned_CodeSigning.cer",
    "release_info.json",
)

SECURITY_CONTACT_EMAIL = "ceo.k.sunrise@gmail.com"
SIGNING_CERT_SUBJECT = "CN=Sunrise Capture Self-Signed Code Signing"
