from __future__ import annotations

FILENAME_PATTERN_CUSTOM_VALUE = "__CUSTOM_FILENAME_PATTERN__"
FILENAME_PATTERN_PRESETS = [
    ("선택 안 함 (기본 자동 파일명)", ""),
    ("접두어 + 날짜 + 시간", "{prefix}_{date}_{time}"),
    ("날짜 + 시간", "{date}_{time}"),
    ("날짜 + 시간 + 번호", "{date}_{time}_{index}"),
    ("캡처종류 + 날짜 + 시간", "{mode}_{date}_{time}"),
    ("접두어 + 날짜 + 시간 + 캡처종류 + 번호", "{prefix}_{date}_{time}_{mode}_{index}"),
    ("프로그램명 + 날짜 + 시간", "{app}_{date}_{time}"),
    ("직접 입력", FILENAME_PATTERN_CUSTOM_VALUE),
]
FILENAME_PATTERN_LABEL_BY_VALUE = {value: label for label, value in FILENAME_PATTERN_PRESETS}

__all__ = ["FILENAME_PATTERN_CUSTOM_VALUE", "FILENAME_PATTERN_PRESETS", "FILENAME_PATTERN_LABEL_BY_VALUE"]
