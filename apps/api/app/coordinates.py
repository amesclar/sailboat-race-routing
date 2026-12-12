"""A chart position read out of the words a crew types.

The documents name a mark and never print a latitude or longitude, so the crew reads the position
off a chart and types it. Two notations are accepted, both in one string:

- decimal degrees, with a sign: ``48.5932, -122.9841``
- degrees and decimal minutes (seconds allowed) with a hemisphere letter:
  ``48 35.42 N 122 59.11 W``

A position with neither a hemisphere letter nor a sign is refused rather than assumed: ``48 35.42
122 59.11`` could be the right pair in the wrong order, and the whole point of this module is that
a wrong position is caught before it is saved. So is a pair whose two halves carry letters of the
same axis, a minute or a second of 60 or more, and a value outside its range.

Everything here is a pure function of the text: no database, no map, no network.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

# One half of a hemisphere pair, as digits and up to two smaller units.
_NORTH_SOUTH = frozenset({"N", "S"})
_EAST_WEST = frozenset({"E", "W"})
# A number glued to its letter, the way a chart plotter prints it: 48.5932N
_GLUED = re.compile(r"^([+-]?\d+(?:\.\d+)?)([NSEW])$")
_NUMBER = re.compile(r"^[+-]?\d+(?:\.\d+)?$")


class CoordinateRefusal(ValueError):
    """A typed position that cannot be trusted, with the reason in the sentence."""


@dataclass(frozen=True)
class Position:
    """A latitude and a longitude in WGS84 decimal degrees, south and west negative."""

    latitude: float
    longitude: float

    def decimal(self) -> str:
        """Both halves as a signed decimal pair, to five places (about one metre)."""
        return f"{self.latitude:.5f}, {self.longitude:.5f}"

    def degrees_minutes(self) -> str:
        """Both halves as degrees and decimal minutes, the notation a chart uses.

        Four decimal places on the minute keep a round trip inside 1e-6 degrees, which is why the
        crew's typed position and the one read back are the same position.
        """
        return (
            f"{_degrees_minutes(self.latitude, 'N', 'S')} "
            f"{_degrees_minutes(self.longitude, 'E', 'W')}"
        )


def _degrees_minutes(value: float, positive: str, negative: str) -> str:
    """One half as ``48° 35.4252′ N``; the hemisphere letter, never a sign."""
    hemisphere = positive if value >= 0 else negative
    whole = abs(value)
    degrees = int(whole)
    minutes = (whole - degrees) * 60
    # A minute that rounds up to 60 would print 48° 60.0000′ N; carry it into the degree instead.
    if round(minutes, 4) >= 60:
        degrees += 1
        minutes = 0.0
    return f"{degrees}° {minutes:07.4f}′ {hemisphere}"


def _normalise(text: str) -> list[str]:
    """Uppercase, drop degree and minute marks, and split into numbers and letters."""
    cleaned = text.upper()
    for mark in ("°", "'", "′", '"', "″"):
        cleaned = cleaned.replace(mark, " ")
    for separator in (",", ";", "/"):
        cleaned = cleaned.replace(separator, " ")
    tokens: list[str] = []
    for token in cleaned.split():
        glued = _GLUED.match(token)
        if glued is not None:
            tokens.extend([glued.group(1), glued.group(2)])
        else:
            tokens.append(token)
    return tokens


def _half(tokens: list[str], name: str) -> float:
    """One half of a position in degrees, from one, two or three numbers."""
    if not tokens:
        raise CoordinateRefusal(f"{name}: no number was given")
    for token in tokens:
        if _NUMBER.match(token) is None:
            raise CoordinateRefusal(
                f"{name}: '{token}' is not a number; give decimal degrees or degrees and minutes"
            )
    if len(tokens) > 3:
        raise CoordinateRefusal(f"{name}: too many numbers; use degrees, minutes and seconds")
    degrees = float(tokens[0])
    minutes = float(tokens[1]) if len(tokens) > 1 else 0.0
    seconds = float(tokens[2]) if len(tokens) > 2 else 0.0
    if minutes < 0 or seconds < 0:
        raise CoordinateRefusal(f"{name}: minutes and seconds carry no sign; the hemisphere does")
    if minutes >= 60:
        raise CoordinateRefusal(f"{name}: minutes must be less than 60, not {minutes:g}")
    if seconds >= 60:
        raise CoordinateRefusal(f"{name}: seconds must be less than 60, not {seconds:g}")
    sign = -1.0 if degrees < 0 else 1.0
    return sign * (abs(degrees) + minutes / 60 + seconds / 3600)


def _check(latitude: float, longitude: float) -> Position:
    """Refuse a swapped or out-of-range pair, naming what the number looks like."""
    if abs(latitude) > 90:
        raise CoordinateRefusal(
            f"latitude {latitude:g} is out of range; if that is a longitude, the pair is swapped"
        )
    if abs(longitude) > 180:
        raise CoordinateRefusal(
            f"longitude {longitude:g} is out of range; if that is a latitude, the pair is swapped"
        )
    return Position(latitude=latitude, longitude=longitude)


def parse_position(text: str) -> Position:
    """Read one typed position, refusing anything ambiguous rather than guessing at it."""
    tokens = _normalise(text)
    if not tokens:
        raise CoordinateRefusal("no position was given; type one in degrees or degrees and minutes")
    marks = [(index, token) for index, token in enumerate(tokens) if token in _NORTH_SOUTH]
    marks += [(index, token) for index, token in enumerate(tokens) if token in _EAST_WEST]
    marks.sort()
    if not marks:
        signed = (
            len(tokens) == 2
            and all(_NUMBER.match(token) for token in tokens)
            and any(token.startswith(("-", "+")) for token in tokens)
        )
        if signed:
            return _check(float(tokens[0]), float(tokens[1]))
        raise CoordinateRefusal(
            "a position needs a latitude and a longitude, each with a hemisphere letter (N or S, "
            "E or W) or a sign; without one the order cannot be trusted"
        )
    if len(marks) == 2:
        first, second = marks[0], marks[1]
        if first[1] in _EAST_WEST and second[1] in _NORTH_SOUTH:
            raise CoordinateRefusal(
                "the longitude came before the latitude; give latitude first, as charts do"
            )
        if first[1] not in _NORTH_SOUTH or second[1] not in _EAST_WEST:
            raise CoordinateRefusal(
                "a position needs one north-south letter (N or S) and one east-west letter (E or W)"
            )
        if second[0] != len(tokens) - 1:
            raise CoordinateRefusal("something follows the longitude; give exactly one position")
        latitude = _half(tokens[: first[0]], "latitude")
        longitude = _half(tokens[first[0] + 1 : second[0]], "longitude")
        latitude = -abs(latitude) if first[1] == "S" else abs(latitude)
        longitude = -abs(longitude) if second[1] == "W" else abs(longitude)
        return _check(latitude, longitude)
    if len(marks) == 1:
        raise CoordinateRefusal(
            f"only the {'latitude' if marks[0][1] in _NORTH_SOUTH else 'longitude'} carries a "
            "hemisphere letter; give a letter for both halves"
        )
    raise CoordinateRefusal(
        "too many hemisphere letters; give one N or S and one E or W, in that order"
    )
