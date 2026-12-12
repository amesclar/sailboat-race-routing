"""The one great-circle distance, tested where it lives (SCRUM-991)."""

import math

import pytest

from app.geo import EARTH_RADIUS_NM, distance_nm


def test_a_point_is_no_distance_from_itself() -> None:
    assert distance_nm((48.5, -122.9), (48.5, -122.9)) == 0.0


def test_a_degree_of_arc_measures_its_angle_on_the_sphere() -> None:
    assert distance_nm((0.0, 0.0), (0.0, 1.0)) == pytest.approx(EARTH_RADIUS_NM * math.pi / 180.0)


def test_two_points_a_few_miles_apart_read_as_miles() -> None:
    assert 7.0 < distance_nm((48.5, -122.9), (48.6, -122.8)) < 7.4
