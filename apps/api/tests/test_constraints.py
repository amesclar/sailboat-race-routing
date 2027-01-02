"""The constraint check: polygons, rounding sides, lines, and the refusals around them.

Every polygon here is synthetic and every position is invented for the test: this file proves the
geometry and the reporting, and says nothing about what is actually on the chart.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path

import pytest

from app.constraints import (
    ROUNDING_RADIUS_NM,
    CheckedAgainst,
    ConstraintRefusal,
    Finding,
    Line,
    Obstacle,
    ObstacleSet,
    Position,
    RoundMark,
    Validation,
    _segment_hits_ring,
    _segment_point,
    check,
    load_obstacle_set,
)
from app.land_mask import LandGrid

FIXTURES = Path(__file__).parent / "fixtures"
OBSTACLE_FILE = FIXTURES / "obstacles.json"

# One square per kind, all far from real water: the tests only need shapes to cross.
SHOAL = Obstacle(
    name="Synthetic shoal",
    kind="shoal",
    ring=((48.52, -122.86), (48.52, -122.84), (48.54, -122.84), (48.54, -122.86)),
)
RANGE = Obstacle(
    name="Synthetic range",
    kind="restricted",
    ring=((48.57, -122.83), (48.57, -122.81), (48.59, -122.81), (48.59, -122.83)),
)
ISLAND = Obstacle(
    name="Synthetic island",
    kind="land",
    ring=((48.60, -122.72), (48.60, -122.70), (48.62, -122.70), (48.62, -122.72)),
)
OBSTACLES = ObstacleSet(
    source="synthetic polygons for the tests",
    retrieved_at=datetime(2026, 12, 6, tzinfo=UTC),
    obstacles=(SHOAL, RANGE, ISLAND),
)

# A mark to round, and the two tracks that pass it correctly and incorrectly: 0.012 NM apart, which
# is inside the rounding radius, and the mark north of an eastbound track is to port.
MARK: Position = (48.60, -122.80)
PASSES_TO_PORT = [(48.5998, -122.85), (48.5998, -122.75)]
PASSES_TO_STARBOARD = [(48.6002, -122.85), (48.6002, -122.75)]

# A start line at 48.49 with the course to the north of it, and a finish line with the course north.
START_LINE = Line(ends=((48.49, -122.91), (48.49, -122.89)))
FINISH_LINE = Line(ends=((48.49, -122.76), (48.49, -122.74)))
COURSE_START: Position = (48.60, -122.90)
COURSE_FINISH: Position = (48.60, -122.80)


def _check(
    positions: list[Position],
    *,
    obstacles: ObstacleSet | None = OBSTACLES,
    mask: LandGrid | None = None,
    marks: tuple[RoundMark, ...] = (),
    start_line: Line | None = None,
    finish_line: Line | None = None,
) -> Validation:
    """Run the check with the fixture polygons unless a test says otherwise."""
    return check(
        positions,
        obstacles=obstacles,
        mask=mask,
        marks=marks,
        start_line=start_line,
        finish_line=finish_line,
    )


def _codes(validation: Validation) -> list[str]:
    """The finding codes in order, which is what most tests are about."""
    return [finding.code for finding in validation.findings]


def _line_codes(validation: Validation) -> list[str]:
    """Only the line findings: the marks in a line test carry no rounding, so they warn."""
    return [code for code in _codes(validation) if code.startswith("line")]


def _only(validation: Validation, code: str) -> Finding:
    """The one finding with this code, failing loudly when there are none or several."""
    matched = [finding for finding in validation.findings if finding.code == code]
    assert len(matched) == 1, f"expected one {code}, got {_codes(validation)}"
    return matched[0]


# --- polygons ---------------------------------------------------------------------------------


def test_a_route_across_land_is_blocked_at_the_crossing() -> None:
    """The finding says which island and where, so the map can mark the water it crossed."""
    validation = _check([(48.61, -122.75), (48.61, -122.68)])
    finding = _only(validation, "crosses_land")
    assert finding.level == "blocking"
    assert finding.subject == "Synthetic island"
    assert "crosses land at Synthetic island" in finding.message
    assert 48.60 <= finding.latitude <= 48.62
    assert -122.72 <= finding.longitude <= -122.70
    assert validation.ok is False


def test_a_route_across_a_shoal_has_its_own_code() -> None:
    """Land and shoal are both blocking, and both distinguishable on the screen."""
    _only(_check([(48.51, -122.85), (48.55, -122.85)]), "crosses_shoal")


def test_a_route_through_a_restricted_area_says_so() -> None:
    """A range the documents close is a different thing from a rock, and reads differently."""
    finding = _only(_check([(48.58, -122.85), (48.58, -122.80)]), "enters_restricted_area")
    assert finding.subject == "Synthetic range"


def test_a_route_that_begins_inside_a_polygon_is_blocked_there() -> None:
    """A route starting on land has already crossed the shoreline; hiding it would be worse."""
    finding = _only(_check([(48.53, -122.85), (48.53, -122.80)]), "crosses_shoal")
    assert finding.latitude == pytest.approx(48.53, abs=1e-9)
    assert finding.longitude == pytest.approx(-122.85, abs=1e-9)


# A shoal with an island cut out of it: the water inside the hole is not the shoal (SCRUM-956).
ATOLL = Obstacle(
    name="Synthetic atoll",
    kind="shoal",
    ring=((48.50, -122.90), (48.50, -122.86), (48.53, -122.86), (48.53, -122.90)),
    holes=(((48.51, -122.89), (48.51, -122.87), (48.52, -122.87), (48.52, -122.89)),),
)
HOLED = ObstacleSet(
    source="synthetic polygons for the tests",
    retrieved_at=datetime(2026, 12, 6, tzinfo=UTC),
    obstacles=(ATOLL,),
)


def test_a_route_inside_the_hole_of_a_shoal_is_clear() -> None:
    """The hole an island leaves in a depth area is water: a route inside it crosses nothing."""
    validation = _check([(48.515, -122.885), (48.515, -122.875)], obstacles=HOLED)

    assert validation.findings == ()
    assert validation.ok is True


def test_a_route_that_leaves_the_hole_for_the_shoal_is_blocked_there() -> None:
    """The hit is where the route leaves the island's ring, not the shoal's outer edge."""
    validation = _check([(48.515, -122.885), (48.515, -122.85)], obstacles=HOLED)
    finding = _only(validation, "crosses_shoal")

    assert finding.subject == "Synthetic atoll"
    assert finding.longitude == pytest.approx(-122.87, abs=1e-6)


def test_a_route_inside_the_second_hole_is_clear_too() -> None:
    """Every hole in an area is water, and the ones the route is not in are passed over."""
    two_holes = Obstacle(
        name="Synthetic twins",
        kind="shoal",
        ring=((48.50, -122.90), (48.50, -122.86), (48.53, -122.86), (48.53, -122.90)),
        holes=(
            ((48.51, -122.895), (48.51, -122.885), (48.515, -122.885), (48.515, -122.895)),
            ((48.51, -122.880), (48.51, -122.870), (48.515, -122.870), (48.515, -122.880)),
        ),
    )
    set_of = ObstacleSet(
        source=HOLED.source, retrieved_at=HOLED.retrieved_at, obstacles=(two_holes,)
    )

    validation = _check([(48.512, -122.878), (48.512, -122.872)], obstacles=set_of)

    assert validation.findings == ()


def test_a_route_through_the_ring_outside_the_hole_is_blocked() -> None:
    """Water in the ring but outside the hole is still water the boat may not enter."""
    _only(_check([(48.505, -122.895), (48.505, -122.865)], obstacles=HOLED), "crosses_shoal")


def test_a_hole_must_be_inside_its_own_ring() -> None:
    """A hole the ring does not enclose is refused by name, not tested as if it cut something."""
    with pytest.raises(ConstraintRefusal, match="hole 1 reaches outside"):
        Obstacle(
            name="Broken atoll",
            kind="shoal",
            ring=((48.50, -122.90), (48.50, -122.86), (48.53, -122.86), (48.53, -122.90)),
            holes=(((48.60, -122.89), (48.60, -122.87), (48.61, -122.87), (48.61, -122.89)),),
        )


def test_a_hole_that_crosses_itself_is_refused_by_name() -> None:
    """A hole is a ring like any other, and one that crosses itself has no decidable inside."""
    with pytest.raises(ConstraintRefusal, match="hole 1 crosses itself"):
        Obstacle(
            name="Broken atoll",
            kind="shoal",
            ring=((48.50, -122.90), (48.50, -122.86), (48.53, -122.86), (48.53, -122.90)),
            holes=(((48.51, -122.89), (48.52, -122.87), (48.52, -122.89), (48.51, -122.87)),),
        )


def test_a_hole_with_too_few_corners_is_refused_by_name() -> None:
    """Two corners cannot enclose water, and the refusal says which hole is at fault."""
    with pytest.raises(ConstraintRefusal, match="hole 1 needs at least three points"):
        Obstacle(
            name="Broken atoll",
            kind="shoal",
            ring=((48.50, -122.90), (48.50, -122.86), (48.53, -122.86), (48.53, -122.90)),
            holes=(((48.51, -122.89), (48.51, -122.87)),),
        )


def test_a_route_clear_of_every_polygon_has_no_obstacle_finding() -> None:
    """Open water, south of all three shapes: nothing to report."""
    validation = _check([(48.45, -122.90), (48.46, -122.90)])
    assert validation.findings == ()
    assert validation.ok is True
    assert validation.checked_against == CheckedAgainst(
        source=OBSTACLES.source, retrieved_at=OBSTACLES.retrieved_at
    )


def test_a_segment_collinear_with_an_edge_far_away_does_not_count_as_a_crossing() -> None:
    """A track on the same latitude as an edge, miles west of it, is not inside anything."""
    assert _check([(48.52, -122.95), (48.52, -122.93)]).findings == ()


# --- rounding sides ---------------------------------------------------------------------------


def test_a_mark_left_to_port_on_the_port_side_passes() -> None:
    """The mark north of an eastbound track is to port, so 'leave to port' is satisfied."""
    marks = (RoundMark(name="Green 3", position=MARK, rounding="port"),)
    assert _check(PASSES_TO_PORT, marks=marks).findings == ()


def test_a_mark_rounded_the_other_way_is_a_review_line_that_does_not_block() -> None:
    """A side the chart disagrees with is for a person to review, not a reason to stop a plan."""
    marks = (RoundMark(name="Green 3", position=MARK, rounding="starboard"),)
    validation = _check(PASSES_TO_PORT, marks=marks)
    finding = _only(validation, "rounding_side_mismatch")
    assert finding.level == "warning"
    assert finding.subject == "Green 3"
    assert finding.message == "Please review Green 3 — the rounding side does not match the chart"
    assert "the route passes to port" in finding.evidence
    assert validation.ok is True


def test_a_mark_left_to_starboard_on_the_starboard_side_passes() -> None:
    """The same track mirrored, and the same rule satisfied from the other side."""
    marks = (RoundMark(name="Green 3", position=MARK, rounding="starboard"),)
    assert _check(PASSES_TO_STARBOARD, marks=marks).findings == ()


def test_a_mark_the_route_never_comes_near_is_not_rounded() -> None:
    """Three miles off the mark is not a rounding, whatever the route is called."""
    marks = (RoundMark(name="Green 3", position=MARK, rounding="port"),)
    finding = _only(_check([(48.55, -122.85), (48.55, -122.75)], marks=marks), "mark_not_rounded")
    assert f"{ROUNDING_RADIUS_NM:g} NM" in finding.message


def test_a_route_straight_through_the_mark_is_the_wrong_side() -> None:
    """Collinear with the mark is neither port nor starboard, and the review line says so."""
    marks = (RoundMark(name="Green 3", position=MARK, rounding="port"),)
    finding = _only(
        _check([(48.60, -122.85), (48.60, -122.75)], marks=marks), "rounding_side_mismatch"
    )
    assert "straight through it" in finding.evidence


@pytest.mark.parametrize("rounding", [None, "none"])
def test_a_mark_with_no_stated_side_is_not_a_finding(rounding: str | None) -> None:
    """Most marks in a race state no side, so one costs no finding and no row (SCRUM-1033)."""
    marks = (RoundMark(name="Green 3", position=MARK, rounding=rounding),)
    validation = _check(PASSES_TO_PORT, marks=marks)
    assert validation.findings == ()
    assert validation.ok is True


def test_a_mark_outside_the_course_keeps_its_own_name() -> None:
    """A mark the course does not number has no label, so its own name is kept, not dropped."""
    marks = (RoundMark(name="Green 3", position=MARK, rounding="starboard"),)
    finding = _only(_check(PASSES_TO_PORT, marks=marks), "rounding_side_mismatch")
    assert "Please review Green 3" in finding.message


def test_a_labelled_mark_is_named_by_its_number() -> None:
    """A mark in the course reads `M02` in the review line; its own name stays the subject."""
    marks = (RoundMark(name="Green 3", position=MARK, rounding="starboard", label="M02"),)
    finding = _only(_check(PASSES_TO_PORT, marks=marks), "rounding_side_mismatch")
    assert finding.subject == "Green 3"
    assert finding.message.startswith("Please review M02 —")
    assert finding.anchor.id == "M02"


def test_a_repeated_position_is_a_zero_length_segment() -> None:
    """A route with the same point twice has no heading, and the distance still has an answer."""
    marks = (RoundMark(name="Green 3", position=MARK, rounding="port"),)
    validation = _check([(48.5998, -122.85), (48.5998, -122.85), (48.5998, -122.75)], marks=marks)
    assert validation.findings == ()


# --- lines ------------------------------------------------------------------------------------


def test_a_start_line_crossed_toward_the_course_passes() -> None:
    """Starting south of the line with the first mark north is the ordinary case."""
    validation = _check(
        [(48.48, -122.90), (48.52, -122.90)],
        marks=(RoundMark(name="Start", position=COURSE_START),),
        start_line=START_LINE,
    )
    assert _line_codes(validation) == []


def test_a_point_exactly_on_the_line_does_not_count_as_a_crossing_yet() -> None:
    """A route that touches the line and then crosses it has crossed it once, not twice."""
    validation = _check(
        [(48.48, -122.90), (48.49, -122.90), (48.52, -122.90)],
        marks=(RoundMark(name="Start", position=COURSE_START),),
        start_line=START_LINE,
    )
    assert _line_codes(validation) == []


def test_a_start_line_crossed_away_from_the_course_is_blocking() -> None:
    """The track runs south over the line the race crosses northward."""
    finding = _only(
        _check(
            [(48.52, -122.90), (48.48, -122.90)],
            marks=(RoundMark(name="Start", position=COURSE_START),),
            start_line=START_LINE,
        ),
        "line_crossed_backwards",
    )
    assert finding.subject == "start line"


def test_a_start_line_that_is_never_crossed_is_blocking() -> None:
    """A route that stays south of the line has not started at all."""
    finding = _only(
        _check(
            [(48.47, -122.90), (48.48, -122.90)],
            marks=(RoundMark(name="Start", position=COURSE_START),),
            start_line=START_LINE,
        ),
        "line_not_crossed",
    )
    assert finding.subject == "start line"


def test_a_route_that_begins_past_the_start_line_is_blocking() -> None:
    """Every point north of the line: the crossing is not in this route, and saying so is honest."""
    finding = _only(
        _check(
            [(48.52, -122.90), (48.53, -122.90)],
            marks=(RoundMark(name="Start", position=COURSE_START),),
            start_line=START_LINE,
        ),
        "line_already_passed",
    )
    assert "begins past the start line" in finding.message


def test_a_route_along_the_line_never_crosses_it() -> None:
    """Every point on the line: the boat is sitting on it, and that is not a crossing."""
    finding = _only(
        _check(
            [(48.49, -122.90), (48.49, -122.895)],
            marks=(RoundMark(name="Start", position=COURSE_START),),
            start_line=START_LINE,
        ),
        "line_not_crossed",
    )
    assert "lies on the start line" in finding.message


def test_a_finish_line_crossed_away_from_the_course_passes() -> None:
    """The last mark is north, so the finish is crossed from north to south."""
    validation = _check(
        [(48.52, -122.75), (48.48, -122.75)],
        marks=(RoundMark(name="Finish", position=COURSE_FINISH),),
        finish_line=FINISH_LINE,
    )
    assert _line_codes(validation) == []


def test_a_finish_line_crossed_toward_the_course_is_blocking() -> None:
    """The track is sailed the wrong way through the finish."""
    finding = _only(
        _check(
            [(48.48, -122.75), (48.52, -122.75)],
            marks=(RoundMark(name="Finish", position=COURSE_FINISH),),
            finish_line=FINISH_LINE,
        ),
        "line_crossed_backwards",
    )
    assert finding.subject == "finish line"


def test_a_finish_line_never_crossed_is_blocking() -> None:
    """Stopping short of the line is not finishing, however close the last point is."""
    finding = _only(
        _check(
            [(48.52, -122.75), (48.53, -122.75)],
            marks=(RoundMark(name="Finish", position=COURSE_FINISH),),
            finish_line=FINISH_LINE,
        ),
        "line_not_crossed",
    )
    assert "never crosses the finish line" in finding.message


def test_a_route_that_begins_beyond_the_finish_line_is_blocking() -> None:
    """A route already south of the line has passed the finish before it started."""
    finding = _only(
        _check(
            [(48.47, -122.75), (48.48, -122.75)],
            marks=(RoundMark(name="Finish", position=COURSE_FINISH),),
            finish_line=FINISH_LINE,
        ),
        "line_already_passed",
    )
    assert "begins past the finish line" in finding.message


def test_a_line_with_no_course_cannot_be_judged() -> None:
    """Without a mark there is no racing side, so the check refuses to invent one."""
    validation = _check([(48.48, -122.90), (48.52, -122.90)], start_line=START_LINE)
    finding = _only(validation, "line_without_course")
    assert finding.subject == "start line"


def test_a_course_mark_on_the_line_is_refused() -> None:
    """A mark exactly on the line makes 'the racing side' meaningless, so the check stops."""
    with pytest.raises(ConstraintRefusal, match="lies on the line itself"):
        _check(
            [(48.48, -122.90), (48.52, -122.90)],
            marks=(RoundMark(name="Start", position=(48.49, -122.90)),),
            start_line=START_LINE,
        )


# --- the check as a whole ---------------------------------------------------------------------


def test_no_obstacle_file_is_a_warning_and_not_a_pass() -> None:
    """With nothing to check against, the answer must not look like clear water."""
    validation = _check([(48.45, -122.90), (48.46, -122.90)], obstacles=None)
    finding = _only(validation, "land_not_checked")
    assert finding.level == "warning"
    assert "CONSTRAINTS_PATH" in finding.message
    assert validation.checked_against is None
    assert validation.ok is True


def test_blocking_and_warning_findings_are_kept_apart() -> None:
    """A caller that shows warnings beside a blocked route needs them separated here."""
    marks = (RoundMark(name="Green 3", position=(48.53, -122.85), rounding="port"),)
    validation = _check([(48.51, -122.85), (48.55, -122.85)], marks=marks)
    assert [finding.code for finding in validation.blocking] == ["crosses_shoal"]
    assert [finding.code for finding in validation.warnings] == ["rounding_side_mismatch"]
    assert validation.ok is False
    assert validation.positions == 2


def test_a_route_with_one_point_is_refused() -> None:
    """With one point there is no segment, and 'clear' would be a claim about nothing."""
    with pytest.raises(ConstraintRefusal, match="at least two positions"):
        _check([(48.45, -122.90)])


def test_a_position_outside_the_world_is_refused() -> None:
    """A latitude of 95 is a bug in the caller, not a route to check."""
    with pytest.raises(ConstraintRefusal, match="latitude 95.0"):
        _check([(95.0, -122.90), (48.46, -122.90)])


def test_a_polygon_needs_a_name() -> None:
    """An unnamed shape cannot be reported at a place a person can act on."""
    with pytest.raises(ConstraintRefusal, match="needs a name"):
        Obstacle(name="  ", kind="land", ring=((0.0, 0.0), (0.0, 1.0), (1.0, 1.0)))


# --- the land grid ----------------------------------------------------------------------------


@dataclass(frozen=True)
class Rectangle:
    """A land source that calls one rectangle land, so the sampling is testable without the grid."""

    north: float
    south: float
    west: float
    east: float
    source: str = "invented land for the tests"
    retrieved_at: datetime = datetime(2026, 12, 7, tzinfo=UTC)

    def is_land(self, latitude: float, longitude: float) -> bool:
        """True inside the rectangle, which stands in for one cell of the real grid."""
        return self.south <= latitude <= self.north and self.west <= longitude <= self.east


# A rectangle a kilometre or so across, crossed by the route below from west to east.
RECTANGLE = Rectangle(north=48.62, south=48.60, west=-122.72, east=-122.70)


class OneSampleOfLand:
    """A land source that calls exactly one sample land: the corner-clip case."""

    source = "one sample of invented land"
    retrieved_at = datetime(2026, 12, 7, tzinfo=UTC)

    def __init__(self) -> None:
        self.calls = 0

    def is_land(self, latitude: float, longitude: float) -> bool:
        """Land for the second sample asked about, water for every other one."""
        self.calls += 1
        return self.calls == 2


def test_a_route_across_the_grid_is_blocked_and_names_the_grid() -> None:
    """A coarse grid still refuses an island, and says which grid called it land."""
    validation = _check([(48.61, -122.75), (48.61, -122.68)], obstacles=None, mask=RECTANGLE)
    finding = _only(validation, "crosses_land")
    assert finding.level == "blocking"
    assert finding.subject == "land"
    # One sentence in the row; the grid that called the cell land sits behind Why (SCRUM-908).
    assert finding.message == "The route crosses land."
    assert "invented land for the tests" in finding.evidence
    assert 48.60 <= finding.latitude <= 48.62
    assert -122.72 <= finding.longitude <= -122.70


def test_a_route_that_begins_in_a_land_cell_is_left_to_the_polygons() -> None:
    """A finish mark on the shoreline sits inside a coastal cell; refusing it would be wrong."""
    validation = _check([(48.61, -122.71), (48.61, -122.60)], obstacles=None, mask=RECTANGLE)
    assert "crosses_land" not in _codes(validation)


def test_a_route_that_ends_in_a_land_cell_is_left_to_the_polygons() -> None:
    """The same rule at the other end, so a start line on the shore is not a land crossing."""
    validation = _check([(48.61, -122.85), (48.61, -122.71)], obstacles=None, mask=RECTANGLE)
    assert "crosses_land" not in _codes(validation)


def test_one_sample_of_land_is_a_corner_clip_not_a_crossing() -> None:
    """The grid's own resolution, not the boat's course: one sample is not a transit."""
    validation = _check([(48.45, -122.90), (48.46, -122.90)], mask=OneSampleOfLand())
    assert "crosses_land" not in _codes(validation)


def test_only_the_mask_checks_land_and_says_shoals_were_not() -> None:
    """With no polygon file the grid answers for land, and the warnings say what it cannot see."""
    validation = _check([(48.45, -122.90), (48.46, -122.90)], obstacles=None, mask=RECTANGLE)
    assert _codes(validation) == ["shoals_not_checked"]
    assert validation.checked_against == CheckedAgainst(
        source=RECTANGLE.source, retrieved_at=RECTANGLE.retrieved_at
    )


def test_both_sources_are_named_in_the_answer() -> None:
    """Two sources, one answer: naming only one would overstate what the other is worth."""
    validation = _check([(48.45, -122.90), (48.46, -122.90)], mask=RECTANGLE)
    assert validation.checked_against == CheckedAgainst(
        source=f"{OBSTACLES.source} and {RECTANGLE.source}",
        retrieved_at=OBSTACLES.retrieved_at,
    )


# --- marks on land (SCRUM-1135) ---------------------------------------------------------------


LAND_ATOL = Obstacle(
    name="Synthetic land atoll",
    kind="land",
    ring=((48.60, -122.72), (48.60, -122.68), (48.64, -122.68), (48.64, -122.72)),
    holes=(((48.61, -122.71), (48.61, -122.69), (48.63, -122.69), (48.63, -122.71)),),
)
LAND_ATOL_SET = ObstacleSet(
    source="synthetic land polygons for the tests",
    retrieved_at=datetime(2026, 12, 6, tzinfo=UTC),
    obstacles=(LAND_ATOL,),
)


def test_a_mark_inside_the_land_grid_is_blocked_at_the_mark() -> None:
    """A mark the grid calls land is a blocking finding at the mark itself (SCRUM-1135)."""
    marks = (RoundMark(name="Green 3", position=(48.61, -122.71), label="M03"),)
    validation = _check(
        [(48.45, -122.90), (48.46, -122.90)], obstacles=None, mask=RECTANGLE, marks=marks
    )
    finding = _only(validation, "mark_on_land")
    assert finding.level == "blocking"
    assert finding.subject == "Green 3"
    assert finding.message == "M03 is on land."
    assert finding.latitude == pytest.approx(48.61, abs=1e-9)
    assert finding.longitude == pytest.approx(-122.71, abs=1e-9)
    assert RECTANGLE.source in finding.evidence
    assert "M03 (Green 3)" in finding.evidence
    assert finding.anchor.id == "M03"
    assert finding.anchor.kind == "mark"


def test_a_mark_inside_a_land_polygon_is_blocked_at_the_mark() -> None:
    """A mark inside a land polygon outside its holes is blocking, naming the polygon."""
    marks = (RoundMark(name="Green 3", position=(48.605, -122.715)),)
    validation = _check([(48.45, -122.90), (48.46, -122.90)], obstacles=LAND_ATOL_SET, marks=marks)
    finding = _only(validation, "mark_on_land")
    assert finding.subject == "Green 3"
    assert finding.message == "Green 3 is on land."
    assert "land polygon at Synthetic land atoll" in finding.evidence
    assert finding.anchor.id == "M01"


def test_a_mark_inside_a_hole_in_a_land_polygon_is_not_blocked() -> None:
    """Water inside a land polygon's hole is water: a mark there is not on land."""
    marks = (RoundMark(name="Green 3", position=(48.62, -122.70)),)
    validation = _check([(48.45, -122.90), (48.46, -122.90)], obstacles=LAND_ATOL_SET, marks=marks)
    assert "mark_on_land" not in _codes(validation)


def test_a_mark_called_land_by_both_sources_gives_one_finding() -> None:
    """The grid and a land polygon agree: one blocking row, with both sources behind Why."""
    marks = (RoundMark(name="Green 3", position=(48.605, -122.715), label="M03"),)
    validation = _check(
        [(48.45, -122.90), (48.46, -122.90)], obstacles=LAND_ATOL_SET, mask=RECTANGLE, marks=marks
    )
    finding = _only(validation, "mark_on_land")
    assert "land polygon at Synthetic land atoll" in finding.evidence
    assert RECTANGLE.source in finding.evidence
    assert finding.evidence.index("land polygon") < finding.evidence.index(RECTANGLE.source)


def test_a_mark_on_the_shoreline_gives_no_crosses_land_row() -> None:
    """A mark staked in the land cell is reported once, at the mark, not once per leg."""
    marks = (RoundMark(name="Green 3", position=(48.61, -122.71), label="M02"),)
    validation = _check(
        [(48.61, -122.75), (48.61, -122.71), (48.61, -122.68)],
        obstacles=None,
        mask=RECTANGLE,
        marks=marks,
    )
    assert "crosses_land" not in _codes(validation)
    finding = _only(validation, "mark_on_land")
    assert finding.anchor.id == "M02"


def test_a_course_with_every_mark_in_water_has_no_mark_on_land() -> None:
    """All marks in water: no mark_on_land row, and the check stays clear."""
    marks = (
        RoundMark(name="Start", position=(48.55, -122.80), label="M01"),
        RoundMark(name="Finish", position=(48.56, -122.79), label="M02"),
    )
    validation = _check(
        [(48.55, -122.80), (48.56, -122.79)],
        obstacles=LAND_ATOL_SET,
        mask=RECTANGLE,
        marks=marks,
    )
    assert "mark_on_land" not in _codes(validation)
    assert validation.ok is True


# --- reading the polygon file -----------------------------------------------------------------


def _write(tmp_path: Path, payload: object) -> str:
    """A polygon file on disk with whatever the test wants in it."""
    path = tmp_path / "obstacles.json"
    path.write_text(json.dumps(payload), encoding="utf-8")
    return str(path)


def _payload() -> dict[str, object]:
    """The smallest valid polygon file."""
    return {
        "source": "synthetic",
        "retrieved_at": "2026-12-06T00:00:00Z",
        "obstacles": [
            {"name": "Block", "kind": "land", "ring": [[0.0, 0.0], [0.0, 1.0], [1.0, 1.0]]}
        ],
    }


def test_the_committed_fixture_loads_and_says_it_is_synthetic() -> None:
    """The only polygon file in the repository is labelled as invented, and it loads."""
    obstacles = load_obstacle_set(OBSTACLE_FILE)
    assert obstacles.source.startswith("synthetic polygons")
    assert [obstacle.kind for obstacle in obstacles.obstacles] == ["shoal", "restricted"]
    assert obstacles.retrieved_at == datetime(2026, 12, 6, tzinfo=UTC)


def test_a_complete_file_loads(tmp_path: Path) -> None:
    """The happy path, so the refusals below mean something."""
    obstacles = load_obstacle_set(_write(tmp_path, _payload()))
    assert obstacles.source == "synthetic"
    assert obstacles.obstacles[0].kind == "land"


def test_a_missing_file_is_refused(tmp_path: Path) -> None:
    """A configured path that does not exist is named, not swallowed."""
    with pytest.raises(ConstraintRefusal, match="could not be read"):
        load_obstacle_set(tmp_path / "missing.json")


def test_a_file_that_is_not_json_is_refused(tmp_path: Path) -> None:
    """A half-written file is a refusal with the parser's reason, not a traceback."""
    path = tmp_path / "obstacles.json"
    path.write_text("{not json", encoding="utf-8")
    with pytest.raises(ConstraintRefusal, match="is not JSON"):
        load_obstacle_set(path)


@pytest.mark.parametrize(
    ("payload", "message"),
    [
        ([], "must be a JSON object"),
        ({}, "source must be a non-empty string"),
        ({"source": "x"}, "retrieved_at must be a non-empty string"),
        (
            {"source": "x", "retrieved_at": "yesterday", "obstacles": [{"name": "a"}]},
            "not an ISO-8601 timestamp",
        ),
        (
            {"source": "x", "retrieved_at": "2026-12-06T00:00:00", "obstacles": []},
            "carries no time zone",
        ),
        ({"source": "x", "retrieved_at": "2026-12-06T00:00:00Z"}, "non-empty obstacles list"),
        (
            {"source": "x", "retrieved_at": "2026-12-06T00:00:00Z", "obstacles": []},
            "non-empty obstacles list",
        ),
        (
            {"source": "x", "retrieved_at": "2026-12-06T00:00:00Z", "obstacles": ["block"]},
            r"obstacles\[0\] is not an object",
        ),
    ],
)
def test_a_malformed_file_is_refused_by_field(
    tmp_path: Path, payload: object, message: str
) -> None:
    """Each shape of wrong file names the field that is wrong, which is the whole point."""
    with pytest.raises(ConstraintRefusal, match=message):
        load_obstacle_set(_write(tmp_path, payload))


@pytest.mark.parametrize(
    ("obstacle", "message"),
    [
        ({"kind": "land", "ring": [[0.0, 0.0], [0.0, 1.0], [1.0, 1.0]]}, "name must be"),
        ({"name": "a", "kind": "mud", "ring": [[0.0, 0.0], [0.0, 1.0], [1.0, 1.0]]}, "kind"),
        ({"name": "a", "kind": "land", "ring": "square"}, "ring must be a list"),
        ({"name": "a", "kind": "land", "ring": [[0.0, 0.0], [1.0, 1.0]]}, "at least three points"),
        (
            {"name": "a", "kind": "land", "ring": [[95.0, 0.0], [0.0, 1.0], [1.0, 1.0]]},
            "latitude 95.0",
        ),
        (
            {"name": "a", "kind": "land", "ring": [[0.0, 0.0, 1.0], [0.0, 1.0], [1.0, 1.0]]},
            "must be \\[latitude, longitude\\]",
        ),
        (
            {"name": "a", "kind": "land", "ring": [[True, 0.0], [0.0, 1.0], [1.0, 1.0]]},
            "must be \\[latitude, longitude\\]",
        ),
    ],
)
def test_a_malformed_obstacle_is_refused_by_field(
    tmp_path: Path, obstacle: dict[str, object], message: str
) -> None:
    """A broken polygon names the obstacle index and what about it is wrong."""
    payload = _payload()
    payload["obstacles"] = [obstacle]
    with pytest.raises(ConstraintRefusal, match=message):
        load_obstacle_set(_write(tmp_path, payload))


def test_a_polygon_that_spans_the_antimeridian_is_refused() -> None:
    """A ring 360° wide has no inside the check can decide, so it is refused by name."""
    with pytest.raises(ConstraintRefusal, match="spans the antimeridian"):
        Obstacle(
            name="Dateline",
            kind="land",
            ring=((10.0, 179.0), (10.0, -179.0), (11.0, -179.0), (11.0, 179.0)),
        )


def test_a_polygon_that_crosses_itself_is_refused() -> None:
    """A bow tie has two insides; guessing one of them would be a claim nobody made."""
    with pytest.raises(ConstraintRefusal, match="crosses itself"):
        Obstacle(
            name="Bow tie",
            kind="land",
            ring=((0.0, 0.0), (0.0, 1.0), (1.0, 0.0), (1.0, 1.0)),
        )


def test_a_segment_collinear_with_a_polygon_edge_is_not_a_crossing() -> None:
    """Running along an edge enters nothing: the edge is handled by the tests either side."""
    assert _segment_point((0.0, -1.0), (0.0, 2.0), (0.0, 0.0), (0.0, 1.0)) is None


def test_a_segment_beside_a_ring_that_it_does_not_cross_hits_nothing() -> None:
    """The ring is tested and passed by, which is not an entry."""
    ring = ((48.52, -122.86), (48.52, -122.84), (48.54, -122.84), (48.54, -122.86))
    assert _segment_hits_ring((48.515, -122.87), (48.515, -122.83), ring) is None


def test_an_obstacle_near_the_route_that_it_does_not_cross_is_passed_by() -> None:
    """A long diagonal and a polygon inside its rectangle: the box meets, the ring does not."""
    obstacles = ObstacleSet(
        source="test",
        retrieved_at=datetime(2026, 12, 8, tzinfo=UTC),
        obstacles=(
            Obstacle(
                name="Away",
                kind="shoal",
                ring=((40.8, -122.2), (40.8, -122.1), (40.9, -122.1), (40.9, -122.2)),
            ),
        ),
    )
    validation = _check([(39.0, -123.0), (41.0, -121.0)], obstacles=obstacles)
    assert validation.findings == ()
