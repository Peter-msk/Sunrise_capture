from __future__ import annotations

import json
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Iterable

from ..core.atomic_io import atomic_write_text


@dataclass(frozen=True)
class NormalizedRect:
    number: int
    x: float
    y: float
    width: float
    height: float
    visible: bool = True


@dataclass(frozen=True)
class MultiAreaTemplate:
    name: str
    rects: tuple[NormalizedRect, ...]


def _clamp_ratio(value: float) -> float:
    return max(-2.0, min(3.0, float(value)))


def normalize_rect(number: int, rect: tuple[int, int, int, int], virtual_bounds: tuple[int, int, int, int], *, visible: bool = True) -> NormalizedRect:
    left, top, width, height = (int(v) for v in virtual_bounds)
    x, y, w, h = (int(v) for v in rect)
    width = max(1, width)
    height = max(1, height)
    return NormalizedRect(
        number=max(1, int(number)),
        x=_clamp_ratio((x - left) / width),
        y=_clamp_ratio((y - top) / height),
        width=max(0.001, min(3.0, w / width)),
        height=max(0.001, min(3.0, h / height)),
        visible=bool(visible),
    )


def materialize_rect(item: NormalizedRect, virtual_bounds: tuple[int, int, int, int]) -> tuple[int, int, int, int]:
    left, top, width, height = (int(v) for v in virtual_bounds)
    width = max(1, width)
    height = max(1, height)
    x = left + round(item.x * width)
    y = top + round(item.y * height)
    w = max(80, round(item.width * width))
    h = max(60, round(item.height * height))
    return x, y, w, h


def load_templates(path: Path) -> dict[str, MultiAreaTemplate]:
    path = Path(path)
    if not path.is_file():
        return {}
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return {}
    result: dict[str, MultiAreaTemplate] = {}
    for entry in raw.get("templates", []) if isinstance(raw, dict) else []:
        if not isinstance(entry, dict):
            continue
        name = str(entry.get("name", "")).strip()
        if not name:
            continue
        rects: list[NormalizedRect] = []
        for rect in entry.get("rects", []):
            try:
                rects.append(NormalizedRect(
                    number=max(1, int(rect["number"])),
                    x=float(rect["x"]), y=float(rect["y"]),
                    width=max(0.001, float(rect["width"])),
                    height=max(0.001, float(rect["height"])),
                    visible=bool(rect.get("visible", True)),
                ))
            except Exception:
                continue
        if rects:
            result[name] = MultiAreaTemplate(name=name, rects=tuple(sorted(rects, key=lambda x: x.number)))
    return result


def save_templates(path: Path, templates: Iterable[MultiAreaTemplate]) -> None:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    payload = {
        "version": 1,
        "templates": [
            {"name": item.name, "rects": [asdict(rect) for rect in item.rects]}
            for item in sorted(templates, key=lambda item: item.name.casefold())
        ],
    }
    atomic_write_text(path, json.dumps(payload, ensure_ascii=False, indent=2))


def upsert_template(path: Path, template: MultiAreaTemplate) -> None:
    templates = load_templates(path)
    templates[template.name] = template
    save_templates(path, templates.values())


__all__ = [
    "MultiAreaTemplate", "NormalizedRect", "load_templates", "materialize_rect",
    "normalize_rect", "save_templates", "upsert_template",
]
