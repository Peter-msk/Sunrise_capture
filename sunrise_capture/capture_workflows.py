from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class AreaWorkflowSpec:
    """UI contract for one independent area-based workflow.

    The selector geometry and the action toolbar are intentionally separate.
    This keeps the action button available even when the selected region is
    very narrow, while each launcher exposes only the controls relevant to the
    requested workflow.
    """

    key: str
    window_title: str
    toolbar_title: str
    action_label: str
    tooltip: str
    accent: str


AREA_WORKFLOWS: dict[str, AreaWorkflowSpec] = {
    "capture": AreaWorkflowSpec(
        key="capture",
        window_title="영역 지정 후 캡처",
        toolbar_title="반복 영역 캡처",
        action_label="캡처",
        tooltip="현재 지정 영역을 캡처하고 플로우 창으로 표시합니다.",
        accent="#2563eb",
    ),
    "jpg": AreaWorkflowSpec(
        key="jpg",
        window_title="JPG 바로 저장 - 영역 지정",
        toolbar_title="JPG 바로 저장",
        action_label="JPG 저장",
        tooltip="현재 지정 영역을 JPG 파일로 바로 저장합니다.",
        accent="#0f766e",
    ),
    "record": AreaWorkflowSpec(
        key="record",
        window_title="영역 녹화 - 영역 지정",
        toolbar_title="영역 녹화",
        action_label="녹화 시작",
        tooltip="현재 지정 영역의 녹화 품질을 선택한 뒤 녹화를 시작합니다.",
        accent="#dc2626",
    ),
    "multi": AreaWorkflowSpec(
        key="multi",
        window_title="다중 영역 캡처",
        toolbar_title="다중 영역 캡처",
        action_label="영역 생성",
        tooltip="여러 개의 독립 캡처 영역을 생성하고 번호 순서대로 저장합니다.",
        accent="#7c3aed",
    ),
}


def normalize_area_workflow_key(value: str) -> str:
    key = str(value or "capture").strip().lower()
    return key if key in AREA_WORKFLOWS else "capture"


def area_workflow_spec(value: str) -> AreaWorkflowSpec:
    return AREA_WORKFLOWS[normalize_area_workflow_key(value)]


__all__ = [
    "AreaWorkflowSpec",
    "AREA_WORKFLOWS",
    "normalize_area_workflow_key",
    "area_workflow_spec",
]
