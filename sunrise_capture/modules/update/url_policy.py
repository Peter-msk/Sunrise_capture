from __future__ import annotations

import re
from urllib.parse import urlparse

_LOCAL_HOSTS = {"localhost", "127.0.0.1"}


def is_allowed_update_url(url: str) -> bool:
    text = str(url or "").strip()
    if not text:
        return False
    if re.match(r"^(www\.|github\.com/|peter-msk\.github\.io/)", text, re.IGNORECASE):
        return False
    try:
        parsed = urlparse(text)
        scheme = (parsed.scheme or "").lower()
        host = (parsed.hostname or "").lower()
    except Exception:
        return False
    if parsed.username is not None or parsed.password is not None or parsed.fragment:
        return False
    if scheme == "https" and bool(host):
        return True
    if scheme == "http" and host in _LOCAL_HOSTS:
        return True
    return False


def is_allowed_final_update_url(source_url: str, final_url: str) -> bool:
    """Validate a redirect target without weakening the source URL policy."""
    if not is_allowed_update_url(source_url) or not is_allowed_update_url(final_url):
        return False
    try:
        source = urlparse(str(source_url or ""))
        final = urlparse(str(final_url or ""))
    except Exception:
        return False
    if source.scheme.lower() == "https" and final.scheme.lower() != "https":
        return False
    source_host = (source.hostname or "").lower()
    final_host = (final.hostname or "").lower()
    if source_host not in _LOCAL_HOSTS and final_host in _LOCAL_HOSTS:
        return False
    return True

def safe_update_url_error_text(label: str, url: str) -> str:
    url = str(url or "").strip()
    if re.match(r"^(www\.|github\.com/|peter-msk\.github\.io/)", url, re.IGNORECASE):
        return f"{label} 값이 https:// 없이 시작합니다. 전체 HTTPS 주소로 작성해야 합니다: {url}"
    return f"{label}은 전체 HTTPS 주소여야 합니다. 테스트용 localhost/127.0.0.1만 HTTP를 허용합니다: {url}"
