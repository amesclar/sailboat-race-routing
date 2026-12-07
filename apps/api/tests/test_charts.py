"""The chart tile table and the tile-bounds arithmetic (SCRUM-712)."""

from urllib.parse import parse_qs, urlparse

import pytest

from app import charts
from app.config import get_settings


def test_the_first_tile_covers_the_world() -> None:
    """Zoom 0 is one tile, and its box is the whole Web Mercator square in degrees."""
    west, south, east, north = charts.tile_bounds(0, 0, 0)
    assert (west, east) == (-180.0, 180.0)
    assert north == pytest.approx(85.0511, abs=1e-4)
    assert south == pytest.approx(-85.0511, abs=1e-4)


def test_the_quadrants_meet_at_the_prime_meridian_and_the_equator() -> None:
    """The grid is split on the axes, not near them: a half degree of error is a wrong chart."""
    west, south, east, north = charts.tile_bounds(1, 1, 0)
    assert (west, east) == (0.0, 180.0)
    assert south == 0.0
    assert north == pytest.approx(85.0511, abs=1e-4)


def test_a_tile_over_the_san_juans_is_the_chart_it_is_asked_at() -> None:
    """At zoom 10 a tile is about 0.35° of longitude and 0.23° of latitude at 48 N.

    The latitude is the inverse Mercator, which is why the box is not square in degrees: the same
    tile is shorter north to south the further it is from the equator.
    """
    west, south, east, north = charts.tile_bounds(10, 162, 353)
    assert west < -123.0 < east
    assert south < 48.5 < north
    assert east - west == pytest.approx(0.3516, abs=0.001)
    assert north - south == pytest.approx(0.2337, abs=0.01)


@pytest.mark.parametrize(
    ("z", "x", "y"),
    [(-1, 0, 0), (charts.MAX_ZOOM + 1, 0, 0), (1, 2, 0), (1, 0, 2)],
)
def test_a_tile_outside_the_grid_is_refused(z: int, x: int, y: int) -> None:
    with pytest.raises(charts.ChartError):
        charts.tile_bounds(z, x, y)


def test_the_chs_bbox_is_longitude_then_latitude() -> None:
    """`CRS:84` is `west,south,east,north`: the axis order the service needs to draw anything."""
    item = charts.source("chs_chart")
    url = charts.get_map_url(item, 10, 162, 353)
    assert url.startswith("https://egisp.dfo-mpo.gc.ca/")
    assert "version=1.3.0" in url
    assert "crs=CRS%3A84" in url
    assert "layers=0%2C1%2C2%2C3%2C4%2C5%2C6%2C7%2C8%2C9%2C10%2C11%2C12" in url
    assert "width=256" in url
    assert "height=256" in url
    assert "format=image%2Fpng" in url
    query = parse_qs(urlparse(url).query)
    west, south, east, north = (float(value) for value in query["bbox"][0].split(","))
    assert west < -123.0 < east
    assert south < 48.5 < north
    assert west < east and south < north


def test_a_source_outside_the_table_is_refused_by_name() -> None:
    with pytest.raises(charts.ChartError, match="no chart source named 'google'.*chs_chart"):
        charts.source("google")


def test_the_tile_minute_has_a_default_and_a_setting(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("CHART_TILE_REQUESTS_PER_MINUTE", raising=False)
    assert get_settings().chart_tile_requests_per_minute == 600
    monkeypatch.setenv("CHART_TILE_REQUESTS_PER_MINUTE", "7")
    assert get_settings().chart_tile_requests_per_minute == 7
