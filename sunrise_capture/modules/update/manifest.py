from __future__ import annotations

"""Pure update-manifest normalization and product/package identity checks."""

from pathlib import Path
from typing import Any, Mapping

MAX_UPDATE_DOWNLOAD_BYTES = 1024 * 1024 * 1024  # 1 GiB


def normalize_update_manifest(
    data: Mapping[str, Any],
    *,
    expected_product_id: str,
    expected_package_kind: str = "installer",
    max_download_bytes: int = MAX_UPDATE_DOWNLOAD_BYTES,
) -> dict[str, Any]:
    if not isinstance(data, Mapping):
        raise ValueError("latest.json root must be object")

    version = str(data.get("latest_version") or data.get("version") or "").strip()
    product_id = str(data.get("app_id") or data.get("product_id") or "").strip()
    package_kind = str(data.get("package_kind") or expected_package_kind).strip().lower()
    download_url = str(data.get("download_url") or data.get("url") or "").strip()
    download_file_name = str(data.get("download_file_name") or "").strip()
    release_url = str(data.get("release_url") or download_url or "").strip()
    sha256 = str(data.get("sha256") or "").strip().lower()
    release_notes = str(data.get("release_notes") or data.get("notes") or "").strip()
    notice_url = str(data.get("notice_url") or data.get("notice_info_url") or "").strip()

    try:
        file_size_bytes = max(0, int(data.get("file_size_bytes") or 0))
    except (TypeError, ValueError) as exc:
        raise ValueError("latest.json의 file_size_bytes 값이 올바른 정수가 아닙니다.") from exc

    if not version:
        raise ValueError("latest.json에 version 또는 latest_version 값이 없습니다.")
    if not product_id:
        raise ValueError("latest.json에 app_id 또는 product_id 값이 없습니다.")
    if product_id != expected_product_id:
        raise ValueError(
            "업데이트 제품 식별자가 현재 프로그램과 일치하지 않습니다. "
            f"expected={expected_product_id}, actual={product_id}"
        )
    if not str(data.get("package_kind") or "").strip():
        raise ValueError("latest.json에 package_kind 값이 없습니다.")
    if package_kind != expected_package_kind:
        raise ValueError(
            f"현재 프로그램은 package_kind={expected_package_kind} 업데이트만 허용합니다. "
            f"actual={package_kind}"
        )
    if download_file_name and Path(download_file_name).name != download_file_name:
        raise ValueError("download_file_name에는 폴더 경로를 포함할 수 없습니다.")
    if file_size_bytes > max_download_bytes:
        raise ValueError(
            "업데이트 설치파일의 게시 크기가 안전 상한을 초과합니다. "
            f"size={file_size_bytes}, limit={max_download_bytes}"
        )

    return {
        "version": version,
        "product_id": product_id,
        "package_kind": package_kind,
        "download_url": download_url,
        "download_file_name": download_file_name,
        "file_size_bytes": file_size_bytes,
        "release_url": release_url,
        "sha256": sha256,
        "release_notes": release_notes,
        "notice_url": notice_url,
    }


def normalize_notice_manifest(
    data: Mapping[str, Any],
    *,
    expected_product_id: str,
) -> dict[str, Any]:
    """Normalize the notice-safe subset of latest.json.

    Notice retrieval must remain compatible with older published manifests that
    predate ``package_kind`` and installer integrity fields.  Product identity is
    still enforced whenever the document declares one, but update-only fields are
    never consumed by the notice flow.
    """
    if not isinstance(data, Mapping):
        raise ValueError("latest.json root must be object")

    version = str(data.get("latest_version") or data.get("version") or "").strip()
    product_id = str(data.get("app_id") or data.get("product_id") or "").strip()
    if product_id and product_id != expected_product_id:
        raise ValueError(
            "공지 제품 식별자가 현재 프로그램과 일치하지 않습니다. "
            f"expected={expected_product_id}, actual={product_id}"
        )

    return {
        "version": version,
        "product_id": product_id or expected_product_id,
        "package_kind": str(data.get("package_kind") or "").strip().lower(),
        "release_notes": str(data.get("release_notes") or data.get("notes") or "").strip(),
        "notice_url": str(data.get("notice_url") or data.get("notice_info_url") or "").strip(),
    }


__all__ = ["MAX_UPDATE_DOWNLOAD_BYTES", "normalize_notice_manifest", "normalize_update_manifest"]
