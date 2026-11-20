from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, Iterable, Mapping


@dataclass(frozen=True)
class CaptureProfile:
    name: str
    description: str
    values: Mapping[str, object]


_CAPTURE_PROFILES: Dict[str, CaptureProfile] = {
    "기본": CaptureProfile(
        "기본",
        "기존 Sunrise Capture 기본 동작을 유지합니다.",
        {
            "image_format": "PNG", "jpeg_quality": 92, "auto_copy": True,
            "auto_save": False, "auto_float": True, "quick_actions_enabled": True,
            "add_border": False, "multi_capture_resolution_percent": 100,
            "scroll_capture_resolution_percent": 100,
        },
    ),
    "보고서": CaptureProfile(
        "보고서",
        "보고서 삽입용으로 저장과 고해상도 출력을 우선합니다.",
        {
            "image_format": "PNG", "jpeg_quality": 95, "auto_copy": True,
            "auto_save": True, "auto_float": True, "quick_actions_enabled": True,
            "add_border": False, "multi_capture_resolution_percent": 150,
            "scroll_capture_resolution_percent": 150,
        },
    ),
    "웹 자료": CaptureProfile(
        "웹 자료",
        "웹페이지·스크롤 자료의 용량과 가독성 균형을 맞춥니다.",
        {
            "image_format": "JPG", "jpeg_quality": 94, "auto_copy": True,
            "auto_save": True, "auto_float": True, "quick_actions_enabled": True,
            "add_border": False, "multi_capture_resolution_percent": 125,
            "scroll_capture_resolution_percent": 125,
        },
    ),
    "빠른 공유": CaptureProfile(
        "빠른 공유",
        "클립보드 중심의 빠른 전달에 맞춘 최소 저장 흐름입니다.",
        {
            "image_format": "PNG", "jpeg_quality": 92, "auto_copy": True,
            "auto_save": False, "auto_float": False, "quick_actions_enabled": True,
            "add_border": False, "multi_capture_resolution_percent": 100,
            "scroll_capture_resolution_percent": 100,
        },
    ),
}


def capture_profile_names() -> Iterable[str]:
    return tuple(_CAPTURE_PROFILES)


def get_capture_profile(name: str) -> CaptureProfile:
    return _CAPTURE_PROFILES.get(str(name or "").strip(), _CAPTURE_PROFILES["기본"])


def apply_capture_profile(settings, name: str):
    profile = get_capture_profile(name)
    for key, value in profile.values.items():
        if hasattr(settings, key):
            setattr(settings, key, value)
    if hasattr(settings, "active_capture_profile"):
        settings.active_capture_profile = profile.name
    return settings


def capture_profile_description(name: str) -> str:
    return get_capture_profile(name).description


__all__ = [
    "CaptureProfile", "apply_capture_profile", "capture_profile_description",
    "capture_profile_names", "get_capture_profile",
]
