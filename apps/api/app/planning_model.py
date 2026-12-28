"""The planning model version and what changed between versions (SCRUM-1206).

Every saved plan pins the model version it was computed under. When the constant below moves, a
plan saved under an older version says so on screen: it names the areas that changed and asks the
crew to plan the route again. A plan saved before the version existed reads as version 1.
"""

from __future__ import annotations

from dataclasses import dataclass

PLANNING_MODEL_VERSION = 4


@dataclass(frozen=True)
class ModelChange:
    """One model version: when it arrived and the areas that changed with it."""

    version: int
    date: str
    areas: tuple[str, ...]


MODEL_CHANGELOG: tuple[ModelChange, ...] = (
    ModelChange(1, "2026-11-07", ("initial planning model",)),
    ModelChange(
        2,
        "2026-12-24",
        (
            "boat and sail age adjustment",
            "crew sail-change time",
            "sail-change margin from the boat",
        ),
    ),
    ModelChange(
        3,
        "2026-12-28",
        (
            "course marks and waypoints",
            "baseline and alternate depth plans",
        ),
    ),
    ModelChange(4, "2026-12-28", ("tack/gybe penalty",)),
)


def changed_areas(stored_version: int) -> tuple[str, ...]:
    """The areas that changed after a plan's stored model version, oldest change first."""
    areas: list[str] = []
    for change in MODEL_CHANGELOG:
        if change.version > stored_version:
            areas.extend(change.areas)
    return tuple(areas)


def mismatch_note(stored_version: int) -> str | None:
    """The sentence an opened plan shows when its model version is not the current one."""
    if stored_version == PLANNING_MODEL_VERSION:
        return None
    areas = changed_areas(stored_version)
    changed = f" Changed since then: {', '.join(areas)}." if areas else ""
    return (
        f"This plan was made with planning model version {stored_version}; the current model is "
        f"version {PLANNING_MODEL_VERSION}.{changed} Plan the route again to use the current model."
    )
