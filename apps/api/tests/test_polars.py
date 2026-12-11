"""Boat polars: the seed, the parser, the interpolation and the estimate."""

from __future__ import annotations

import io
import math

import pytest
from openpyxl import Workbook

from app.polars import (
    ESTIMATE_SOURCE,
    GENERIC_CONFIDENCE,
    GENERIC_J120_SOURCE,
    ORC_RATING,
    SEED_TWA,
    SEED_TWS,
    PolarImportError,
    PolarTable,
    estimate,
    generic_j120,
    parse_grid,
    parse_workbook,
    sample_csv,
)


def _seed_csv() -> str:
    """The seed table written the way a person would save it from a spreadsheet."""
    grid = {(twa, tws): speed for twa, tws, speed in generic_j120()}
    lines = ["TWA/TWS," + ",".join(f"{tws:g}" for tws in SEED_TWS)]
    lines += [
        f"{twa:g}," + ",".join(f"{grid[(twa, tws)]:g}" for tws in SEED_TWS) for twa in SEED_TWA
    ]
    return "\n".join(lines)


def _seed_table() -> PolarTable:
    return PolarTable.from_points(generic_j120())


def test_the_seed_is_labelled_generic_and_stops_at_20_knots() -> None:
    assert GENERIC_CONFIDENCE == "generic"
    assert ORC_RATING == 1.1772
    assert "windregatta.com" in GENERIC_J120_SOURCE
    assert "2026-12-05" in GENERIC_J120_SOURCE
    assert "24 kt column excluded" in GENERIC_J120_SOURCE
    assert 24 not in SEED_TWS
    assert 24 not in {tws for _, tws, _ in generic_j120()}


def test_the_imported_table_and_the_seed_agree_at_every_grid_point() -> None:
    imported = PolarTable.from_points(parse_grid(_seed_csv()))
    seed = _seed_table()
    assert imported.twa == seed.twa
    assert imported.tws == seed.tws
    for twa in SEED_TWA:
        for tws in SEED_TWS:
            assert imported.speed(twa, tws) == seed.speed(twa, tws)


def test_interpolation_is_bilinear_between_four_grid_points() -> None:
    # 67.5° sits midway between 60° and 75°; 9 kt midway between 8 and 10.
    corners = (7.08, 7.61, 7.22, 7.74)
    speed, outside = _seed_table().speed(67.5, 9.0)
    assert speed == pytest.approx(sum(corners) / 4)
    assert outside is False


def test_interpolation_follows_one_axis_at_a_time() -> None:
    table = _seed_table()
    along_speed, along_outside = table.speed(60.0, 9.0)
    assert along_speed == pytest.approx((7.08 + 7.61) / 2)
    assert along_outside is False
    angle_speed, angle_outside = table.speed(67.5, 8.0)
    assert angle_speed == pytest.approx((7.08 + 7.22) / 2)
    assert angle_outside is False


def test_wind_angles_outside_the_table_are_held_and_flagged() -> None:
    table = _seed_table()
    assert table.speed(52.0, 10.0)[0] == pytest.approx(7.43)
    assert table.speed(52.0, 10.0)[1] is False
    assert table.speed(150.0, 10.0)[0] == pytest.approx(6.86)
    assert table.speed(150.0, 10.0)[1] is False
    below = table.speed(0.0, 10.0)
    assert below[0] == pytest.approx(7.43)
    assert below[1] is True
    beyond = table.speed(180.0, 10.0)
    assert beyond[0] == pytest.approx(6.86)
    assert beyond[1] is True


def test_wind_speeds_outside_the_table_are_held_and_flagged() -> None:
    table = _seed_table()
    assert table.speed(90.0, 4.0)[0] == pytest.approx(4.59)
    assert table.speed(90.0, 4.0)[1] is False
    assert table.speed(90.0, 20.0)[0] == pytest.approx(9.00)
    assert table.speed(90.0, 20.0)[1] is False
    light = table.speed(90.0, 2.0)
    assert light[0] == pytest.approx(4.59)
    assert light[1] is True
    # 24 kt is the column the source cannot be trusted for: it is clamped to the 20 kt edge.
    heavy = table.speed(90.0, 24.0)
    assert heavy[0] == pytest.approx(9.00)
    assert heavy[1] is True


@pytest.mark.parametrize(("twa", "tws"), [(math.nan, 10.0), (90.0, math.inf), (90.0, -math.inf)])
def test_a_non_finite_query_is_refused(twa: float, tws: float) -> None:
    with pytest.raises(ValueError, match="finite"):
        _seed_table().speed(twa, tws)


@pytest.mark.parametrize(
    ("text", "message"),
    [
        ("TWA/TWS,4,6\n52,4.16,abc", r"row 2, column 3: 'abc' is not a number"),
        ("TWA/TWS,4,6\n52,4.16", r"row 2 has 2 cells; the header has 3"),
        ("TWA/TWS,4\n52,4.16\n60,4.49", "at least two wind speeds"),
        ("TWA/TWS,4,6\n52,4.16,5.76\n52,4.5,6.0", "same wind angle"),
        ("TWA/TWS,4,6\n200,4,5\n60,1,2", "outside 0–180"),
        ("TWA/TWS,4,6\n52,4.16,-1\n60,1,2", "negative"),
        ("TWA/TWS,4,4\n52,1,2\n60,1,2", "same wind speed twice"),
        ("", "the import is empty"),
        ("52,60\n", "the header needs"),
        ("TWA/TWS,0,6\n52,1,2\n60,1,2", "must be positive"),
        ("TWA/TWS,4,6\n52,4.16,5.76", "at least two wind angles"),
    ],
)
def test_a_malformed_csv_is_refused_with_the_cell_at_fault(text: str, message: str) -> None:
    with pytest.raises(PolarImportError, match=message):
        parse_grid(text)


def test_parses_semicolons_quoted_cells_comments_and_blank_lines() -> None:
    text = (
        "# exported from a spreadsheet\r\n"
        "\r\n"
        '"TWA/TWS";"4";"6"\r\n'
        '"52";"4.16";"5.76"\r\n'
        "\t\n"
        '"60";"4.49";"6.07"\r\n'
    )
    cells = parse_grid(text)
    assert len(cells) == 4
    speed, outside = PolarTable.from_points(cells).speed(60.0, 6.0)
    assert speed == pytest.approx(6.07)
    assert outside is False


def _workbook_bytes(rows: list[list[object]]) -> bytes:
    workbook = Workbook()
    sheet = workbook.active
    assert sheet is not None
    for row in rows:
        sheet.append(row)
    buffer = io.BytesIO()
    workbook.save(buffer)
    return buffer.getvalue()


def test_reads_the_first_sheet_of_a_workbook() -> None:
    grid = {(twa, tws): speed for twa, tws, speed in generic_j120()}
    rows: list[list[object]] = [["TWA/TWS", *SEED_TWS]]
    rows += [[twa, *(grid[(twa, tws)] for tws in SEED_TWS)] for twa in SEED_TWA]
    data = _workbook_bytes(rows)

    imported = PolarTable.from_points(parse_workbook(data))
    assert imported.speed(90.0, 12.0)[0] == _seed_table().speed(90.0, 12.0)[0]
    assert imported.speed(90.0, 12.0)[1] is False


def test_an_empty_workbook_is_refused() -> None:
    with pytest.raises(PolarImportError, match="empty"):
        parse_workbook(b"")
    with pytest.raises(PolarImportError, match="the workbook is empty"):
        parse_workbook(_workbook_bytes([]))


def test_a_worksheet_cell_that_is_not_a_number_is_named() -> None:
    empty_cell = _workbook_bytes([["TWA/TWS", 4, 6], [52, None, 5.76], [60, 4.49, 6.07]])
    with pytest.raises(PolarImportError, match=r"row 2, column 2: '' is not a number"):
        parse_workbook(empty_cell)

    boolean_cell = _workbook_bytes([["TWA/TWS", 4, 6], [52, True, 5.76], [60, 4.49, 6.07]])
    with pytest.raises(PolarImportError, match=r"row 2, column 2: 'True' is not a number"):
        parse_workbook(boolean_cell)


def test_a_file_that_is_not_a_workbook_is_refused() -> None:
    with pytest.raises(PolarImportError, match="could not be read"):
        parse_workbook(b"this is not a spreadsheet")


def test_a_grid_with_a_gap_is_refused() -> None:
    with pytest.raises(PolarImportError, match="full grid"):
        PolarTable.from_points([(52.0, 4.0, 4.16), (60.0, 4.0, 4.49), (52.0, 6.0, 5.76)])


def test_a_grid_with_a_duplicate_or_no_points_is_refused() -> None:
    with pytest.raises(PolarImportError, match="two speeds at"):
        PolarTable.from_points([(52.0, 4.0, 4.16), (52.0, 4.0, 4.5)])
    with pytest.raises(PolarImportError, match="no points"):
        PolarTable.from_points([])


@pytest.mark.parametrize(("twa", "tws", "speed"), [(math.nan, 4.0, 4.16), (52.0, 4.0, math.inf)])
def test_a_grid_cell_that_is_not_finite_is_refused(twa: float, tws: float, speed: float) -> None:
    with pytest.raises(PolarImportError, match="finite"):
        PolarTable.from_points([(twa, tws, speed), (60.0, 4.0, 4.49)])


def test_the_grid_round_trips_through_rows() -> None:
    table = _seed_table()
    assert sorted(table.rows()) == sorted(generic_j120())


def test_the_estimate_scales_with_the_hull_and_stays_a_placeholder() -> None:
    small = PolarTable.from_points(estimate(9.0))
    large = PolarTable.from_points(estimate(14.0))
    assert "not a measurement" in ESTIMATE_SOURCE
    assert large.speed(120.0, 20.0) > small.speed(120.0, 20.0)
    # More wind never means less speed in the estimate, at any angle.
    for angle in SEED_TWA:
        speeds = [small.speed(angle, tws)[0] for tws in (4.0, 8.0, 12.0, 16.0, 20.0)]
        assert speeds == sorted(speeds)
    assert small.speed(52.0, 4.0)[1] is False


@pytest.mark.parametrize(
    ("loa_m", "beam_m", "draft_m"),
    [(0.0, None, None), (-12.0, None, None), (12.0, 0.0, None), (12.0, None, -2.0)],
)
def test_the_estimate_refuses_a_dimension_that_is_not_positive(
    loa_m: float, beam_m: float | None, draft_m: float | None
) -> None:
    with pytest.raises(ValueError, match="must be positive"):
        estimate(loa_m, beam_m, draft_m)


def test_a_mapping_reads_a_table_under_a_title_with_a_notes_column() -> None:
    text = "\n".join(
        [
            "# downloaded 2026-12-05",
            "J/120 class polar, windregatta.com,,",
            "Note,TWA/TWS,4,6",
            "ignore,52,4.16,5.76",
            "ignore,60,4.49,6.07",
        ]
    )
    mapped = parse_grid(text, header_row=1, twa_column=1)
    plain = parse_grid("TWA/TWS,4,6\n52,4.16,5.76\n60,4.49,6.07")
    assert sorted(mapped) == sorted(plain)


def test_a_workbook_mapping_skips_the_title_and_finds_the_angle_column() -> None:
    rows: list[list[object]] = [
        ["J/120 class polar"],
        ["Note", "TWA/TWS", 4, 6],
        ["ignore", 52, 4.16, 5.76],
        ["ignore", 60, 4.49, 6.07],
    ]
    cells = parse_workbook(_workbook_bytes(rows), header_row=1, twa_column=1)
    assert sorted(cells) == sorted(parse_grid("TWA/TWS,4,6\n52,4.16,5.76\n60,4.49,6.07"))


def test_the_default_mapping_is_the_plain_shape() -> None:
    plain = parse_grid(_seed_csv())
    assert parse_grid(_seed_csv(), header_row=0, twa_column=0) == plain
    assert len(plain) == len(SEED_TWA) * len(SEED_TWS)


@pytest.mark.parametrize(
    ("text", "header_row", "twa_column", "message"),
    [
        ("TWA/TWS,4,6\n52,1,2", 5, 0, "past the 2 row"),
        ("TWA/TWS,4,6\n52,1,2", 0, 9, "past the 3 column"),
        ("TWA/TWS,4,6\n52,1,2\n60,1,2", 2, 0, "no rows under it"),
        ("TWA/TWS,note,6\n52,1,2\n60,1,2", 0, 0, "column 2: 'note' is not a number"),
        ("TWA/TWS,4,6,note\n52,1,2\n60,1,2", 0, 0, "row 2 has 3 cells"),
        ("TWA/TWS,4,6\n52,1,2", 0, 0, "at least two wind angles"),
    ],
)
def test_a_wrong_mapping_is_refused(
    text: str, header_row: int, twa_column: int, message: str
) -> None:
    with pytest.raises(PolarImportError, match=message):
        parse_grid(text, header_row=header_row, twa_column=twa_column)


def test_the_sample_table_is_one_the_importer_accepts() -> None:
    """SCRUM-968: the download is a table the importer reads, not a picture of one."""
    cells = parse_grid(sample_csv())
    assert len(cells) == 9
    assert (40.0, 6.0, 4.10) in cells
    assert (150.0, 14.0, 5.90) in cells
