"""The pre-flight's data gaps (SCRUM-944): the legs a source does not cover, and how they are said.

Every recording here is invented for the test: the file proves the walk and its words, not what is
on any real water.
"""

from __future__ import annotations

from app.constraints import check
from app.gaps import GAP_SPACING_NM, find_gaps


class Recording:
    """A depth recording that covers one longitude band, like a recorded box does."""

    source = "a depth recording for the tests"

    def __init__(self, west: float = -123.2, east: float = -122.0) -> None:
        self.west = west
        self.east = east

    def covers(self, latitude: float, longitude: float) -> bool:
        return self.west <= longitude <= self.east


class GapInBand(Recording):
    """A recording with a hole between two latitudes: the water no box was recorded for."""

    def __init__(self, south: float, north: float) -> None:
        super().__init__()
        self.south = south
        self.north = north

    def covers(self, latitude: float, longitude: float) -> bool:
        return not (self.south <= latitude <= self.north)


class NoDepthRecorded(Recording):
    """A recording whose box holds water with no depth area recorded: unknown depth too."""

    def shallow(self, latitude: float, longitude: float) -> float | None:
        return None


def test_a_route_inside_the_recording_has_no_gap() -> None:
    positions = [(48.40, -122.80), (48.45, -122.75), (48.50, -122.70)]

    assert find_gaps(positions, depth=Recording()) == ()


def test_water_inside_the_box_with_no_depth_area_is_a_gap_warning_row() -> None:
    positions = [(48.40, -122.80), (48.45, -122.75)]

    gaps = find_gaps(positions, depth=NoDepthRecorded())
    assert len(gaps) == 1
    assert "no data along leg 1" in gaps[0].message
    assert "records no depth at this point" in gaps[0].evidence

    validation = check(positions, obstacles=None, depth=NoDepthRecorded())
    rows = [finding for finding in validation.warnings if finding.code == "depth_gap"]
    assert len(rows) == 1
    assert rows[0].level == "warning"
    # Unknown depth is a warning row, never a blocker (SCRUM-1419).
    assert validation.ok is True


def test_a_leg_the_recording_does_not_cover_is_named_with_its_leg_and_point() -> None:
    # The box ends at -122.6, so a route that crosses it leaves the recording.
    positions = [(48.40, -122.90), (48.40, -122.50)]

    gaps = find_gaps(positions, depth=Recording(west=-123.0, east=-122.6))

    assert len(gaps) == 1
    gap = gaps[0]
    assert gap.source == "depth"
    assert gap.leg == 1
    assert -122.6 <= gap.longitude <= -122.5
    assert gap.latitude == 48.40
    assert "leg 1" in gap.message
    assert "the depth recording has no data" in gap.message.lower()
    assert "a depth recording for the tests" in gap.evidence


def test_each_leg_gets_its_own_gap_and_a_covered_leg_gets_none() -> None:
    positions = [(48.30, -123.5), (48.30, -122.9), (48.30, -122.8)]

    gaps = find_gaps(positions, depth=Recording(west=-123.0, east=-122.0))

    assert [gap.leg for gap in gaps] == [1]


def test_a_hole_narrower_than_a_mile_is_found() -> None:
    # About 6 nm of leg with three tenths of a mile missing: only sampling finds that.
    positions = [(48.30, -122.50), (48.40, -122.50)]

    gaps = find_gaps(positions, depth=GapInBand(south=48.35, north=48.355))

    assert len(gaps) == 1
    assert 48.35 <= gaps[0].latitude <= 48.355
    assert GAP_SPACING_NM == 0.25


def test_a_gap_is_a_warning_and_the_route_is_still_reported() -> None:
    validation = check(
        [(48.30, -123.5), (48.30, -122.9)],
        obstacles=None,
        depth=Recording(west=-123.0, east=-122.0),
    )

    gaps = [finding for finding in validation.warnings if finding.code == "depth_gap"]
    assert len(gaps) == 1
    assert gaps[0].level == "warning"
    assert gaps[0].subject == "depth"
    assert "leg 1" in gaps[0].message
    # A gap never blocks a plan: nothing here stops the route.
    assert validation.ok is True


def test_without_a_recording_nothing_is_claimed_about_depth() -> None:
    validation = check(
        [(48.30, -123.5), (48.30, -122.9)],
        obstacles=None,
        depth=None,
    )

    # The check still says land was not looked at; it says nothing about depth.
    assert [finding.code for finding in validation.warnings if finding.code == "depth_gap"] == []
