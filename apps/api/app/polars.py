"""Boat polars: read a table in, interpolate it, and say what it is worth.

A polar is a grid of boat speed by true wind angle (TWA) and true wind speed (TWS). This module
does three things and nothing else: it parses the grid out of a CSV file or an Excel workbook, it
interpolates between grid points, and it carries the two seeded tables a boat starts from — the
generic J/120 class polar and a parametric estimate — each labelled with what it is, because a
number a crew plans from has to say whether anyone ever measured it.

Interpolation is bilinear: linear in TWA within one TWS column, then linear between columns. Outside
the table a query is held at the nearest edge and flagged, never extrapolated: a polar that claims
12 knots of boatspeed at 30 knots of wind because a line kept going is worse than one that says it
does not know.
"""

from __future__ import annotations

import bisect
import io
import math
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from pathlib import Path
from zipfile import BadZipFile

from openpyxl import load_workbook
from openpyxl.utils.exceptions import InvalidFileException

# The sample table a crew downloads and imports (SCRUM-968): the smallest table the importer
# accepts, so the first upload a new crew tries is one that works. The broken one beside it is for
# the manual check's refusal step and is never served.
SAMPLE_PATH = Path(__file__).resolve().parent / "data" / "polar" / "polar-sample.csv"

# The class rating for the J/120 the first profile models. Shown next to the generic polar so a
# reader sees which boat the curve is for; it is not a certificate and never stands in for one.
ORC_RATING = 1.1772
GENERIC_CONFIDENCE = "generic"

GENERIC_J120_SOURCE = (
    "WindRegatta J/120 class polar (https://windregatta.com/en/modelo/j-boats-j-120), "
    "imported 2026-12-05; 24 kt column excluded as outside the validated range"
)

ESTIMATE_SOURCE = (
    "Parametric estimate: the generic J/120 shape scaled by sqrt(LWL / 10.8 m), "
    "with LWL = 0.90 LOA; a placeholder curve and not a measurement"
)

# The wind angles the seeded tables are sampled at: the source's angular rows, minus its beat and
# run VMG rows, which are velocities made good rather than boatspeed at an angle.
SEED_TWA: tuple[float, ...] = (52.0, 60.0, 75.0, 90.0, 110.0, 120.0, 135.0, 150.0)
SEED_TWS: tuple[float, ...] = (4.0, 6.0, 8.0, 10.0, 12.0, 14.0, 16.0, 20.0)

# Boatspeed in knots by TWA and TWS, transcribed from the source table. The source's 24 kt column is
# left out on purpose: every value in it jumps by roughly two knots over the 20 kt column, which is
# not something a 40-foot displacement boat does, and its run angle steps back by ten degrees. The
# column reads like a different run or an extrapolation, so the seed stops at 20 kt and a query
# beyond that is flagged as outside the validated range.
_GENERIC_J120: tuple[tuple[float, ...], ...] = (
    (4.16, 5.76, 6.83, 7.43, 7.70, 7.82, 7.89, 7.99),
    (4.49, 6.07, 7.08, 7.61, 7.87, 8.01, 8.09, 8.22),
    (4.74, 6.28, 7.22, 7.74, 8.04, 8.25, 8.41, 8.61),
    (4.59, 6.21, 7.24, 7.80, 8.12, 8.39, 8.62, 9.00),
    (4.41, 6.20, 7.42, 8.03, 8.43, 8.74, 9.03, 9.62),
    (4.27, 6.09, 7.34, 8.01, 8.50, 8.93, 9.33, 10.09),
    (3.79, 5.41, 6.81, 7.70, 8.24, 8.77, 9.29, 10.75),
    (3.13, 4.55, 5.76, 6.86, 7.67, 8.12, 8.55, 9.52),
)

# The waterline length the generic class polar was drawn for: 0.90 x the J/120's 12.0 m LOA. The
# estimate borrows that shape and scales it, so a boat with no polar gets a plausible curve instead
# of one that understates it by a third.
_REFERENCE_LWL_M = 10.8


class PolarImportError(Exception):
    """An import that cannot be used, with a message naming the cell or the row at fault."""


@dataclass(frozen=True)
class PolarTable:
    """A polar grid indexed for interpolation: `speeds[i]` is the curve for `tws[i]`, over `twa`."""

    twa: tuple[float, ...]
    tws: tuple[float, ...]
    speeds: tuple[tuple[float, ...], ...]

    @classmethod
    def from_points(cls, points: Iterable[tuple[float, float, float]]) -> PolarTable:
        """Build the grid from (TWA, TWS, speed) cells, refusing anything that is not rectangular.

        A gap in the grid is refused rather than filled: silently interpolating across a missing
        column would invent a shape nobody measured.
        """
        grid: dict[float, dict[float, float]] = {}
        for twa, tws, speed in points:
            for name, value in (("TWA", twa), ("TWS", tws), ("speed", speed)):
                if not math.isfinite(value):
                    raise PolarImportError(f"{name} {value!r} is not a finite number")
            column = grid.setdefault(tws, {})
            if twa in column:
                raise PolarImportError(
                    f"two speeds at {twa:g}° TWA and {tws:g} kt TWS; a polar has one per cell"
                )
            column[twa] = speed
        if not grid:
            raise PolarImportError("the polar has no points")
        angles = tuple(sorted(next(iter(grid.values()))))
        for wind_speed, column in grid.items():
            if tuple(sorted(column)) != angles:
                raise PolarImportError(
                    f"the {wind_speed:g} kt column covers {len(column)} wind angles, the rest "
                    f"cover {len(angles)}; a polar must be a full grid"
                )
        wind_speeds = tuple(sorted(grid))
        speeds = tuple(
            tuple(grid[wind_speed][angle] for angle in angles) for wind_speed in wind_speeds
        )
        return cls(twa=angles, tws=wind_speeds, speeds=speeds)

    def speed(self, twa_deg: float, tws_knots: float) -> tuple[float, bool]:
        """Interpolate the boatspeed, returning `(knots, outside)` where `outside` means clamped.

        Inside the grid this is bilinear. A TWA or TWS beyond the table is held at the nearest edge
        and the flag is True, so a caller can label a number it should not trust as a prediction.
        """
        for name, value in (("TWA", twa_deg), ("TWS", tws_knots)):
            if not math.isfinite(value):
                raise ValueError(f"{name} {value!r} is not a finite number")
        outside = (
            twa_deg < self.twa[0]
            or twa_deg > self.twa[-1]
            or tws_knots < self.tws[0]
            or tws_knots > self.tws[-1]
        )
        low_column, high_column, wind_fraction = _bracket(self.tws, tws_knots)
        low_angle, high_angle, angle_fraction = _bracket(self.twa, twa_deg)
        low = _lerp(
            self.speeds[low_column][low_angle],
            self.speeds[low_column][high_angle],
            angle_fraction,
        )
        high = _lerp(
            self.speeds[high_column][low_angle],
            self.speeds[high_column][high_angle],
            angle_fraction,
        )
        return _lerp(low, high, wind_fraction), outside

    def scaled(self, factor: float) -> PolarTable:
        """The same grid with every speed multiplied by `factor` (SCRUM-1206).

        The boat and sail age adjustment scales the polar once per plan; a factor of 1 returns the
        table unchanged, so a boat with no adjustment reads the source numbers exactly.
        """
        if factor == 1.0:
            return self
        return PolarTable(
            twa=self.twa,
            tws=self.tws,
            speeds=tuple(tuple(speed * factor for speed in row) for row in self.speeds),
        )

    def rows(self) -> list[tuple[float, float, float]]:
        """The grid as (TWA, TWS, speed) cells, which is what the API stores and serves."""
        return [
            (angle, wind_speed, self.speeds[column][row])
            for column, wind_speed in enumerate(self.tws)
            for row, angle in enumerate(self.twa)
        ]


def _bracket(values: Sequence[float], target: float) -> tuple[int, int, float]:
    """The indices either side of `target` and the fraction between them, clamped at the ends."""
    if target <= values[0]:
        return 0, 0, 0.0
    if target >= values[-1]:
        return len(values) - 1, len(values) - 1, 0.0
    index = bisect.bisect_right(values, target) - 1
    low, high = values[index], values[index + 1]
    return index, index + 1, (target - low) / (high - low)


def _lerp(low: float, high: float, fraction: float) -> float:
    """Point `fraction` of the way from `low` to `high`."""
    return low + (high - low) * fraction


def _number(cell: str, where: str) -> float:
    """Parse one cell, naming it when it is not a number."""
    try:
        return float(cell)
    except ValueError:
        raise PolarImportError(f"{where}: '{cell}' is not a number") from None


def _cells(text: str) -> list[list[str]]:
    """Split the text into cells, accepting commas, semicolons or tabs, and skipping blanks."""
    rows: list[list[str]] = []
    for line in text.splitlines():
        stripped = line.strip()
        if not stripped or stripped.startswith("#"):
            continue
        delimiter = ";" if ";" in stripped else ("\t" if "\t" in stripped else ",")
        rows.append([cell.strip().strip('"').strip("'") for cell in stripped.split(delimiter)])
    if not rows:
        raise PolarImportError("the import is empty")
    return rows


def _is_text(row: Sequence[str], position: int) -> bool:
    """Whether one cell of a data row is text (or missing), which marks a label column."""
    if position >= len(row):
        return True
    try:
        float(row[position])
    except ValueError:
        return True
    return False


def _grid_from_cells(
    rows: list[list[str]],
    *,
    header_row: int = 0,
    twa_column: int = 0,
) -> list[tuple[float, float, float]]:
    """Validate a mapped grid and return its cells; the one path CSV and Excel share.

    `header_row` is the 0-based index of the row holding the wind speeds, counting only rows that
    carry something (blank lines and `#` comments never reach here); `twa_column` is the 0-based
    index of the column holding the wind angle. Every other column whose header cell is a number is
    a wind-speed column, kept in header order — so a table can start below a title, carry a notes
    column, or keep its angles somewhere other than first.

    A column whose header is text and whose data is text too is ignored as a label column. A text
    header over numeric data is refused rather than dropped: guessing there would lose a whole
    wind speed and leave a polar that looks complete.
    """
    if header_row >= len(rows):
        raise PolarImportError(
            f"header row {header_row + 1} is past the {len(rows)} row(s) this file has"
        )
    header = rows[header_row]
    if twa_column >= len(header):
        raise PolarImportError(
            f"column {twa_column + 1} is past the {len(header)} column(s) in row {header_row + 1}"
        )
    body = rows[header_row + 1 :]

    wind_speeds: list[tuple[int, float]] = []
    for position, cell in enumerate(header):
        if position == twa_column:
            continue
        try:
            wind_speed = float(cell)
        except ValueError:
            if all(_is_text(row, position) for row in body):
                continue
            raise PolarImportError(
                f"row {header_row + 1}, column {position + 1}: '{cell}' is not a number"
            ) from None
        if wind_speed <= 0:
            raise PolarImportError(
                f"header column {position + 1}: TWS {wind_speed:g} kt must be positive"
            )
        wind_speeds.append((position, wind_speed))

    if len(wind_speeds) < 2:
        raise PolarImportError("the header needs at least two wind speeds, like 'TWA/TWS,4,6,8'")
    named = [wind_speed for _, wind_speed in wind_speeds]
    if len(set(named)) != len(named):
        raise PolarImportError("the header names the same wind speed twice")
    if not body:
        raise PolarImportError("the header has no rows under it")

    cells: list[tuple[float, float, float]] = []
    angles: list[float] = []
    for row_number, row in enumerate(body, start=header_row + 2):
        if len(row) != len(header):
            raise PolarImportError(
                f"row {row_number} has {len(row)} cells; the header has {len(header)}"
            )
        angle = _number(row[twa_column], f"row {row_number}, column {twa_column + 1}")
        if not 0 <= angle <= 180:
            raise PolarImportError(f"row {row_number}: TWA {angle:g}° is outside 0–180°")
        angles.append(angle)
        for position, wind_speed in wind_speeds:
            speed = _number(row[position], f"row {row_number}, column {position + 1}")
            if speed < 0:
                raise PolarImportError(
                    f"row {row_number}, column {position + 1}: speed {speed:g} is negative"
                )
            cells.append((angle, wind_speed, speed))

    if len(angles) < 2:
        raise PolarImportError("a polar needs at least two wind angles")
    if len(set(angles)) != len(angles):
        raise PolarImportError("two rows carry the same wind angle")
    return cells


def sample_csv() -> str:
    """The sample table, as the bytes the download serves (SCRUM-968)."""
    return SAMPLE_PATH.read_text(encoding="utf-8")


def parse_grid(
    text: str, *, header_row: int = 0, twa_column: int = 0
) -> list[tuple[float, float, float]]:
    """Parse a CSV grid: a header of TWS values, then a row per TWA of speeds.

    `header_row` and `twa_column` are the mapping step: 0-based row and column indices, counting
    only the lines that carry data (blank lines and `#` comments are skipped first). The defaults
    read the plain shape, a header row followed by rows that start with the angle.
    """
    return _grid_from_cells(_cells(text), header_row=header_row, twa_column=twa_column)


def _as_text(value: object) -> str:
    """Render one worksheet cell as the text the shared parser expects."""
    if value is None:
        return ""
    if isinstance(value, bool):
        return str(value)
    if isinstance(value, int | float):
        return f"{value:g}"
    return str(value).strip()


def parse_workbook(
    data: bytes, *, header_row: int = 0, twa_column: int = 0
) -> list[tuple[float, float, float]]:
    """Parse the first sheet of an Excel workbook, with the same rules as the CSV reader.

    The mapping means the same thing here: `header_row` counts the sheet's non-blank rows, so a
    title above the table costs one in the index, and `twa_column` is the angle's column.
    """
    if not data:
        raise PolarImportError("the workbook is empty")
    try:
        workbook = load_workbook(io.BytesIO(data), read_only=True, data_only=True)
    except (BadZipFile, InvalidFileException, OSError, ValueError) as error:
        raise PolarImportError(f"the workbook could not be read: {error}") from error
    try:
        sheet = workbook[workbook.sheetnames[0]]
        rows = [[_as_text(value) for value in row] for row in sheet.iter_rows(values_only=True)]
    finally:
        workbook.close()
    rows = [row for row in rows if any(cell for cell in row)]
    if not rows:
        raise PolarImportError("the workbook is empty")
    return _grid_from_cells(rows, header_row=header_row, twa_column=twa_column)


def generic_j120() -> list[tuple[float, float, float]]:
    """The seed polar: a generic J/120 class table, not a certificate.

    Transcribed from WindRegatta's J/120 page, sampled at the source's angular rows for 4–20 kt of
    true wind. The source states no hull, crew or sail assumptions, so the provenance string records
    where it came from and when. Outside 52–150° the table holds its edge value and flags the query;
    it does not predict.
    """
    return [
        (angle, wind_speed, _GENERIC_J120[row][column])
        for column, wind_speed in enumerate(SEED_TWS)
        for row, angle in enumerate(SEED_TWA)
    ]


def estimate(
    loa_m: float,
    beam_m: float | None = None,
    draft_m: float | None = None,
) -> list[tuple[float, float, float]]:
    """A parametric fallback from hull dimensions, labelled an estimate everywhere it is used.

    The first draft of this multiplied hull speed by a hand-picked fraction per wind angle, and it
    came out 30–40% slow against the class polar — a plan built on it would have looked impossible.
    So it borrows the shape it cannot invent: the generic J/120 table, scaled by the square root of
    the waterline-length ratio (LWL = 0.90 LOA, against the 10.8 m the seed was drawn for). Only the
    scale is parametric; the shape is not, and the result is still an estimate, never a measurement.
    Beam and draft are validated but do not change the curve yet.
    """
    for name, value in (("LOA", loa_m), ("beam", beam_m), ("draft", draft_m)):
        if value is not None and value <= 0:
            raise ValueError(f"{name} must be positive, got {value}")
    scale = math.sqrt(0.90 * loa_m / _REFERENCE_LWL_M)
    return [(twa, tws, round(speed * scale, 2)) for twa, tws, speed in generic_j120()]
