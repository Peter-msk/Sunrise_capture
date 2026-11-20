from __future__ import annotations

"""Runtime UI/UX quality checks that avoid brittle implementation locks.

The release gate validates user-visible invariants (usable layouts, click-safe
containers, coherent size ranges and scroll safety) rather than requiring one
exact pixel value.  Exact layout constants remain owned by ``layout_metrics``
and may evolve without turning a valid UI adjustment into a build failure.
"""

from dataclasses import dataclass

from PySide6.QtWidgets import QApplication, QWidget

from ...ui_dashboard_components import (
    ResponsiveMonitorButton,
    capture_cards_panel,
    cards_panel,
    monitor_panel,
    scrollable_page,
)
from ...ui_dashboard_style import DASHBOARD_STYLE


@dataclass(frozen=True)
class UiQualityReport:
    errors: tuple[str, ...]
    warnings: tuple[str, ...]

    @property
    def ok(self) -> bool:
        return not self.errors


def _valid_height_range(minimum: int, maximum: int) -> bool:
    return minimum > 0 and maximum >= minimum


def run_ui_quality_contract() -> UiQualityReport:
    errors: list[str] = []
    warnings: list[str] = []
    if QApplication.instance() is None:
        return UiQualityReport(("QApplication is required before UI quality checks",), ())

    probes: list[QWidget] = []
    try:
        four_column = cards_panel([], columns=4, fill_vertical=False)
        three_column = cards_panel([], columns=3, fill_vertical=False)
        probes.extend((four_column, three_column))

        if four_column.objectName() != "CardPanelCard":
            errors.append("feature-card panel semantic object name is missing")
        contrast_style = f"{DASHBOARD_STYLE}\n{four_column.styleSheet()}"
        if not all(token in contrast_style for token in ("QFrame#CardPanelCard", "background", "border")):
            errors.append("feature-card panel contrast container style is incomplete")

        four_grid = four_column.layout().itemAt(0).layout() if four_column.layout() else None
        three_grid = three_column.layout().itemAt(0).layout() if three_column.layout() else None
        if four_grid is None or three_grid is None:
            errors.append("responsive feature-card grid layout is missing")
        else:
            four_height = int(four_grid.rowMinimumHeight(0))
            three_height = int(three_grid.rowMinimumHeight(0))
            if four_height <= 0 or three_height <= 0:
                errors.append("responsive feature-card rows must have a positive usable height")
            if four_height > three_height:
                warnings.append(
                    f"wide four-column card height ({four_height}px) exceeds narrow-layout height ({three_height}px)"
                )
            for label, value in (("four-column", four_height), ("narrow", three_height)):
                if not 96 <= value <= 260:
                    warnings.append(f"{label} feature-card height is outside the recommended 96-260px range: {value}px")

        def _noop() -> None:
            return None

        compact_cards = [("capture", "#1768e8", f"T{index}", "D", _noop) for index in range(8)]
        compact = capture_cards_panel(compact_cards)
        probes.append(compact)
        compact_min = int(compact.minimumHeight())
        compact_max = int(compact.maximumHeight())
        if not _valid_height_range(compact_min, compact_max):
            errors.append(
                f"compact feature-card panel has an invalid height range: {compact_min}-{compact_max}px"
            )
        elif compact_max > 640:
            warnings.append(f"compact feature-card panel is unusually tall: {compact_max}px")

        class _MonitorOwner:
            def refresh_monitors(self) -> None:
                return None

        monitor_owner = _MonitorOwner()
        monitor = monitor_panel(monitor_owner, compact=True)
        probes.append(monitor)
        monitor_min = int(monitor.minimumHeight())
        monitor_max = int(monitor.maximumHeight())
        if not _valid_height_range(monitor_min, monitor_max):
            errors.append(f"compact monitor panel has an invalid height range: {monitor_min}-{monitor_max}px")
        elif not (72 <= monitor_min <= monitor_max <= 360):
            warnings.append(
                f"compact monitor panel height is outside the recommended 72-360px range: {monitor_min}-{monitor_max}px"
            )

        grid = getattr(monitor_owner, "monitor_buttons_grid", None)
        if grid is None:
            errors.append("adaptive monitor button grid is missing")
        else:
            grid.resize(800, 1)
            four_buttons = [ResponsiveMonitorButton(f"D{index}", "1920 × 1080") for index in range(4)]
            grid.replace_buttons(four_buttons)
            QApplication.processEvents()
            one_row_height = int(grid.minimumHeight())
            five_buttons = [ResponsiveMonitorButton(f"D{index}", "1920 × 1080") for index in range(5)]
            grid.replace_buttons(five_buttons)
            QApplication.processEvents()
            wrapped_height = int(grid.minimumHeight())
            if one_row_height <= 0 or wrapped_height <= one_row_height:
                errors.append(
                    "monitor button panel must use only real rows and grow when actual buttons wrap"
                )
            if grid.minimumHeight() != grid.maximumHeight():
                errors.append("monitor button grid must expose its exact content height")

        page = scrollable_page(QWidget())
        probes.append(page)
        if page.objectName() != "PageScrollArea":
            errors.append("page scroll safety container is missing")
        if not page.widgetResizable():
            errors.append("page scroll safety container must resize its content")

        return UiQualityReport(tuple(errors), tuple(warnings))
    finally:
        for probe in reversed(probes):
            try:
                probe.deleteLater()
            except Exception:
                pass


__all__ = ["UiQualityReport", "run_ui_quality_contract"]
