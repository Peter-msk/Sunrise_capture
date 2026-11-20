from __future__ import annotations

import hashlib

def normalize_notice_text_for_signature(text: str) -> str:
    lines = [line.rstrip() for line in str(text or "").replace("\r\n", "\n").replace("\r", "\n").split("\n")]
    return "\n".join(lines).strip()

def notice_signature(text: str, *, notice_id: str = "", source: str = "", version: str = "") -> str:
    notice_id = str(notice_id or "").strip()
    if notice_id:
        return "id:" + notice_id
    normalized = normalize_notice_text_for_signature(text)
    if not normalized:
        return ""
    payload = (str(source or "") + "\n" + str(version or "") + "\n" + normalized).encode("utf-8", errors="replace")
    return "sha256:" + hashlib.sha256(payload).hexdigest()
