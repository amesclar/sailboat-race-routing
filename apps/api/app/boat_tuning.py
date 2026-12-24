"""Boat tuning values: the defaults, the bounds and one resolved set (SCRUM-1206).

A boat carries four numbers that price the crew and the boat's age: the adjustment factor on the
polar data, the sail-change margin, the crew's sail-change time and the tack/gybe time. A plan or
route request may override any of them for a what-if run; nothing overridden is written back to the
boat. One place holds the defaults, the bounds and the sentences, so the API, the saved plan and the
sheet cannot disagree about what a missing value reads as.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Any

from app.models import BoatProfile

ADJUSTMENT_FACTOR_DEFAULT = 1.00
ADJUSTMENT_FACTOR_MIN = 0.5
ADJUSTMENT_FACTOR_MAX = 1.5
CHANGE_MARGIN_DEFAULT = 0.02
SAIL_CHANGE_PENALTY_SECONDS_DEFAULT = 90
SAIL_CHANGE_PENALTY_SECONDS_MAX = 600
TACK_GYBE_PENALTY_SECONDS_DEFAULT = 15
TACK_GYBE_PENALTY_SECONDS_MAX = 180

# The UI labels, written once so the API's messages and the screen name a field the same way.
LABEL_ADJUSTMENT_FACTOR = "Boat and sail age adjustment"
LABEL_CHANGE_MARGIN = "Sail-change margin"
LABEL_SAIL_CHANGE_PENALTY = "Crew sail-change time"
LABEL_TACK_GYBE_PENALTY = "Tack/gybe time"


@dataclass(frozen=True)
class Tuning:
    """One resolved set of tuning values: the boat's own, with any request override applied."""

    adjustment_factor: float
    change_margin: float
    sail_change_penalty_seconds: int
    tack_gybe_penalty_seconds: int

    def as_dict(self) -> dict[str, float | int]:
        return {
            "adjustment_factor": self.adjustment_factor,
            "change_margin": self.change_margin,
            "sail_change_penalty_seconds": self.sail_change_penalty_seconds,
            "tack_gybe_penalty_seconds": self.tack_gybe_penalty_seconds,
        }


DEFAULT_TUNING = Tuning(
    adjustment_factor=ADJUSTMENT_FACTOR_DEFAULT,
    change_margin=CHANGE_MARGIN_DEFAULT,
    sail_change_penalty_seconds=SAIL_CHANGE_PENALTY_SECONDS_DEFAULT,
    tack_gybe_penalty_seconds=TACK_GYBE_PENALTY_SECONDS_DEFAULT,
)

# What a saved plan made before the tuning fields reads as (SCRUM-1206): the old polar was used as
# it stood, its margin was stored already, and no manoeuvre or sail-change time was charged.
OLD_PLAN_TUNING = Tuning(
    adjustment_factor=1.00,
    change_margin=CHANGE_MARGIN_DEFAULT,
    sail_change_penalty_seconds=0,
    tack_gybe_penalty_seconds=0,
)


def validate_tuning(tuning: Tuning) -> None:
    """Refuse a tuning value outside its bounds, naming the field in the crew's words."""
    factor = tuning.adjustment_factor
    if not math.isfinite(factor) or not ADJUSTMENT_FACTOR_MIN <= factor <= ADJUSTMENT_FACTOR_MAX:
        raise ValueError(
            f"{LABEL_ADJUSTMENT_FACTOR} must be between {ADJUSTMENT_FACTOR_MIN:g} and "
            f"{ADJUSTMENT_FACTOR_MAX:g}, not {factor!r}"
        )
    margin = tuning.change_margin
    if not math.isfinite(margin) or not 0 <= margin < 1:
        raise ValueError(f"change margin {margin} must be at least 0 and below 1")
    change_time = tuning.sail_change_penalty_seconds
    if not 0 <= change_time <= SAIL_CHANGE_PENALTY_SECONDS_MAX:
        raise ValueError(
            f"{LABEL_SAIL_CHANGE_PENALTY} must be between 0 and "
            f"{SAIL_CHANGE_PENALTY_SECONDS_MAX} seconds, not {change_time}"
        )
    tack_time = tuning.tack_gybe_penalty_seconds
    if not 0 <= tack_time <= TACK_GYBE_PENALTY_SECONDS_MAX:
        raise ValueError(
            f"{LABEL_TACK_GYBE_PENALTY} must be between 0 and "
            f"{TACK_GYBE_PENALTY_SECONDS_MAX} seconds, not {tack_time}"
        )


def boat_tuning(boat: BoatProfile) -> Tuning:
    """The boat's own four values."""
    return Tuning(
        adjustment_factor=float(boat.adjustment_factor),
        change_margin=float(boat.change_margin),
        sail_change_penalty_seconds=int(boat.sail_change_penalty_seconds),
        tack_gybe_penalty_seconds=int(boat.tack_gybe_penalty_seconds),
    )


def resolve_tuning(
    boat: BoatProfile,
    *,
    adjustment_factor: float | None = None,
    change_margin: float | None = None,
    sail_change_penalty_seconds: int | None = None,
    tack_gybe_penalty_seconds: int | None = None,
) -> Tuning:
    """The effective values: a request value when given, the boat's value when not."""
    own = boat_tuning(boat)
    effective = Tuning(
        adjustment_factor=(
            own.adjustment_factor if adjustment_factor is None else float(adjustment_factor)
        ),
        change_margin=own.change_margin if change_margin is None else float(change_margin),
        sail_change_penalty_seconds=(
            own.sail_change_penalty_seconds
            if sail_change_penalty_seconds is None
            else int(sail_change_penalty_seconds)
        ),
        tack_gybe_penalty_seconds=(
            own.tack_gybe_penalty_seconds
            if tack_gybe_penalty_seconds is None
            else int(tack_gybe_penalty_seconds)
        ),
    )
    validate_tuning(effective)
    return effective


def tuning_from_inputs(inputs: dict[str, Any]) -> Tuning:
    """A saved plan's pinned values, with the old read rule for fields a plan does not carry.

    A plan saved before SCRUM-1206 holds its margin under `change_margin` and nothing else: its
    polar speed was used as it stood and no penalty was charged, so it reads as adjustment 1.00 and
    penalties 0/0. Nothing stored is rewritten."""
    stored = inputs.get("tuning")
    raw: dict[str, Any] = stored if isinstance(stored, dict) else {}
    return Tuning(
        adjustment_factor=float(raw.get("adjustment_factor", OLD_PLAN_TUNING.adjustment_factor)),
        change_margin=float(
            raw.get("change_margin", inputs.get("change_margin", OLD_PLAN_TUNING.change_margin))
        ),
        sail_change_penalty_seconds=int(
            raw.get("sail_change_penalty_seconds", OLD_PLAN_TUNING.sail_change_penalty_seconds)
        ),
        tack_gybe_penalty_seconds=int(
            raw.get("tack_gybe_penalty_seconds", OLD_PLAN_TUNING.tack_gybe_penalty_seconds)
        ),
    )
