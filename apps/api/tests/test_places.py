"""Typed chart positions, the place library, and the confirmation gate that keeps a mark from
disappearing between the import and the confirmed course."""

from __future__ import annotations

import json
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import httpx
import pytest
from fastapi.testclient import TestClient

from app.config import Settings
from app.coordinates import CoordinateRefusal, Position, parse_position
from app.main import create_app
from app.models import Course, Place
from app.places import (
    needs_review,
    normalise_aliases,
    precision_m,
    short_code,
    unique_code,
)
from tests.support import upload_generic_polar

FIXTURE = Path(__file__).resolve().parents[3] / "fixtures" / "intake" / "winter-vashon-2026.json"
VENUE = "Southern Sound Series"


@pytest.fixture
def client() -> Iterator[TestClient]:
    application = create_app(Settings(environment="test"), url="sqlite:///:memory:")
    with TestClient(application) as client:
        yield client
    application.state.session_factory.kw["bind"].dispose()


def _leg(client: TestClient) -> int:
    response = client.post(
        "/v1/events",
        json={
            "name": "Southern Sound Series",
            "starts_on": "2026-12-05",
            "time_zone": "America/Los_Angeles",
            "legs": [{"number": 1, "name": "Winter Vashon"}],
        },
    )
    assert response.status_code == 201, response.text
    return int(response.json()["legs"][0]["id"])


def _place(
    client: TestClient,
    *,
    venue: str = VENUE,
    name: str = "Allen Shoal",
    position: str = "47 24.00 N 122 30.00 W",
    kind: str = "buoy",
    zoom: float | None = None,
    aliases: list[str] | None = None,
    code: str | None = None,
) -> dict[str, Any]:
    body: dict[str, Any] = {"venue": venue, "name": name, "position": position, "kind": kind}
    for key, value in (("zoom", zoom), ("aliases", aliases), ("code", code)):
        if value is not None:
            body[key] = value
    response = client.post("/v1/places", json=body)
    assert response.status_code == 201, response.text
    saved: dict[str, Any] = response.json()
    return saved


# --- the notation a crew types -----------------------------------------------------------------


@pytest.mark.parametrize(
    ("text", "latitude", "longitude"),
    [
        ("47.4, -122.5", 47.4, -122.5),
        ("47.4 -122.5", 47.4, -122.5),
        ("47.4, +122.5", 47.4, 122.5),
        ("47 24.0 N 122 30.0 W", 47.4, -122.5),
        ("47 24 0 N 122 30 0 W", 47.4, -122.5),
        ("47.4N 122.5W", 47.4, -122.5),
        ("47° 24.0′ N 122° 30.0′ W", 47.4, -122.5),
        ("47° 24' 0\" N 122° 30' 0\" W", 47.4, -122.5),
        ("47 24.0 s 122 30.0 e", -47.4, 122.5),
        ("0 0 N 0 0 E", 0.0, 0.0),
    ],
)
def test_a_position_is_read_in_either_notation(
    text: str, latitude: float, longitude: float
) -> None:
    point = parse_position(text)
    assert point.latitude == pytest.approx(latitude)
    assert point.longitude == pytest.approx(longitude)


def test_a_position_reads_back_in_both_notations_within_the_precision_promised() -> None:
    point = parse_position("47 24.1837 N 122 30.4413 W")
    assert point.degrees_minutes() == "47° 24.1837′ N 122° 30.4413′ W"
    read_back = parse_position(point.decimal())
    assert read_back.latitude == pytest.approx(point.latitude, abs=1e-5)
    assert read_back.longitude == pytest.approx(point.longitude, abs=1e-5)
    assert parse_position(point.degrees_minutes()).latitude == pytest.approx(
        point.latitude, abs=1e-5
    )
    assert parse_position(point.decimal()).longitude == pytest.approx(point.longitude, abs=1e-5)


def test_a_minute_that_rounds_to_sixty_carries_into_the_degree() -> None:
    point = parse_position("47.9999999, -122.5")
    assert point.degrees_minutes().startswith("48° 00.0000′ N")


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("", "no position was given"),
        ("47.4", "needs a latitude and a longitude"),
        ("47 24.0 122 30.0", "needs a latitude and a longitude"),
        ("nothing useful", "needs a latitude and a longitude"),
        ("47 24.0 N 122 30.0", "only the latitude carries a hemisphere letter"),
        ("47 24.0 122 30.0 W", "only the longitude carries a hemisphere letter"),
        ("122 30.0 W 47 24.0 N", "longitude came before the latitude"),
        ("47 N 122 W 30 E", "too many hemisphere letters"),
        ("48 N 49 S", "one north-south letter (N or S) and one east-west letter"),
        ("47 24.0 N 122 30.0 W extra", "something follows the longitude"),
        ("47 AB N 122 30.0 W", "is not a number"),
        ("N 122 30.0 W", "latitude: no number was given"),
        ("47 24 30 30 N 122 30 W", "too many numbers"),
        ("47 75.0 N 122 30.0 W", "minutes must be less than 60"),
        ("47 24 75 N 122 30 0 W", "seconds must be less than 60"),
        ("47 -5 N 122 30 W", "seconds carry no sign"),
        ("95.0, -122.5", "latitude 95 is out of range"),
        ("47.4, +190.0", "longitude 190 is out of range"),
    ],
)
def test_an_untrustworthy_position_is_refused_with_its_reason(text: str, expected: str) -> None:
    with pytest.raises(CoordinateRefusal) as refused:
        parse_position(text)
    assert expected in str(refused.value)


def test_a_position_with_one_letter_and_no_minutes_is_still_a_pair() -> None:
    assert parse_position("47 N 122 W") == Position(latitude=47.0, longitude=-122.0)


# --- the library's pure rules ------------------------------------------------------------------


def test_a_short_code_is_ascii_and_never_longer_than_eight() -> None:
    assert short_code("Allen Shoal") == "ALLENSHO"
    assert short_code("TTPYC “C” mark") == "TTPYCCMA"
    assert short_code("Ærø") == "R"
    assert short_code("--") == "PLACE"


def test_a_duplicate_short_code_is_numbered_not_reused() -> None:
    assert unique_code("ALLENSHO", []) == "ALLENSHO"
    assert unique_code("ALLENSHO", ["ALLENSHO"]) == "ALLENSH2"
    assert unique_code("ALLENSHO", ["ALLENSHO", "ALLENSH2"]) == "ALLENSH3"


def test_a_venue_that_has_used_every_variant_says_so_instead_of_inventing_one() -> None:
    taken = ["ALLENSHO"] + [
        "ALLENSHO"[: 8 - len(str(number))] + str(number) for number in range(2, 100)
    ]
    with pytest.raises(ValueError, match="no free short code"):
        unique_code("ALLENSHO", taken)


def test_a_capture_reports_the_precision_its_zoom_implies() -> None:
    assert precision_m(47.4, 14) == pytest.approx(7.0, abs=1.0)
    assert precision_m(47.4, 9) == pytest.approx(207.0, abs=2.0)
    assert precision_m(47.4, None) is None
    assert needs_review(9) is True
    assert needs_review(14) is False
    assert needs_review(None) is False


def test_aliases_lose_blanks_repeats_and_the_places_own_name() -> None:
    assert normalise_aliases(
        ["Green 3", " green 3 ", "", "GREEN 3", "Allen Shoal"], "Allen Shoal"
    ) == ["Green 3"]


# --- the library through the API ---------------------------------------------------------------


def test_a_place_is_saved_with_both_notations_and_its_provenance(client: TestClient) -> None:
    place = _place(client, position="47 24.0 N 122 30.0 W", zoom=14, aliases=["Green 3", "green 3"])
    assert place["code"] == "ALLENSHO"
    assert place["latitude"] == pytest.approx(47.4)
    assert place["longitude"] == pytest.approx(-122.5)
    assert place["coordinate_decimal"] == "47.40000, -122.50000"
    assert place["coordinate_minutes"] == "47° 24.0000′ N 122° 30.0000′ W"
    assert place["status"] == "captured"
    assert place["method"] == "coordinate"
    assert place["precision_m"] is not None and place["precision_m"] < 10
    assert place["needs_review"] is False
    assert place["captured_by"] == "crew"
    assert place["aliases"] == ["Green 3"]


def test_a_capture_too_far_out_to_be_exact_is_flagged_for_review(client: TestClient) -> None:
    place = _place(client, zoom=9)
    assert place["needs_review"] is True
    assert place["precision_m"] is not None and place["precision_m"] > 100
    unknown = _place(client, name="TYC dock", code="TYCDOCK", position="47.28, -122.44")
    assert unknown["precision_m"] is None
    assert unknown["needs_review"] is False


def test_a_typed_position_that_cannot_be_trusted_is_refused_by_name(client: TestClient) -> None:
    response = client.post(
        "/v1/places",
        json={"venue": VENUE, "name": "Somewhere", "position": "47 24.0 122 30.0"},
    )
    assert response.status_code == 422, response.text
    assert "position:" in response.json()["detail"]
    assert "hemisphere" in response.json()["detail"]


def test_two_places_at_one_venue_cannot_answer_to_the_same_name(client: TestClient) -> None:
    _place(client)
    same_name = client.post(
        "/v1/places", json={"venue": VENUE, "name": "allen shoal", "position": "47.5, -122.5"}
    )
    assert same_name.status_code == 409, same_name.text
    assert "already names place 'Allen Shoal'" in same_name.json()["detail"]

    _place(client, name="TYC dock", code="TYCDOCK", position="47.28, -122.44", aliases=["Green 3"])
    clash = client.post(
        "/v1/places",
        json={
            "venue": VENUE,
            "name": "Other buoy",
            "position": "47.31, -122.41",
            "aliases": ["GREEN 3"],
        },
    )
    assert clash.status_code == 409, clash.text
    assert "'GREEN 3' already names place 'TYC dock'" in clash.json()["detail"]


def test_the_same_names_are_free_at_another_venue(client: TestClient) -> None:
    _place(client)
    elsewhere = _place(client, venue="Round the County", position="48.5, -122.9")
    assert elsewhere["code"] == "ALLENSHO"
    assert elsewhere["venue"] == "Round the County"


def test_a_code_the_venue_already_uses_is_refused_and_a_fresh_one_is_named(
    client: TestClient,
) -> None:
    _place(client)
    clash = client.post(
        "/v1/places",
        json={"venue": VENUE, "name": "Buoy two", "code": "ALLENSHO", "position": "47.5, -122.5"},
    )
    assert clash.status_code == 409, clash.text
    assert "code 'ALLENSHO' is already used" in clash.json()["detail"]

    derived = _place(client, name="Allen Shoal north", position="47.45, -122.5")
    assert derived["code"] == "ALLENSH2"


def test_the_library_is_searched_by_venue_name_code_and_alias(client: TestClient) -> None:
    _place(client)
    _place(client, name="TYC dock", position="47.28, -122.44", aliases=["North dock"])
    _place(client, venue="Round the County", name="Turn Point", position="48.5, -122.9")

    venue = client.get("/v1/places", params={"venue": VENUE}).json()
    assert sorted(place["name"] for place in venue) == ["Allen Shoal", "TYC dock"]
    assert sorted(place["name"] for place in client.get("/v1/places").json()) == [
        "Allen Shoal",
        "TYC dock",
        "Turn Point",
    ]
    for needle in ("dock", "tycdock", "north"):
        found = client.get("/v1/places", params={"q": needle}).json()
        assert [place["name"] for place in found] == ["TYC dock"], needle
    assert client.get("/v1/places", params={"q": "nothing here"}).json() == []


def test_correcting_a_place_moves_the_library_and_drops_it_back_to_captured(
    client: TestClient,
) -> None:
    saved = _place(client, zoom=9)
    corrected = client.patch(
        f"/v1/places/{saved['id']}",
        json={
            "position": "47 24.50 N 122 30.10 W",
            "name": "Allen Shoal buoy",
            "kind": "can",
            "aliases": ["Allen Shoal"],
            "captured_by": "navigator",
            "zoom": 14,
        },
    )
    assert corrected.status_code == 200, corrected.text
    body = corrected.json()
    assert body["name"] == "Allen Shoal buoy"
    assert body["kind"] == "can"
    assert body["aliases"] == ["Allen Shoal"]
    assert body["captured_by"] == "navigator"
    assert body["status"] == "captured"
    assert body["needs_review"] is False
    assert body["code"] == saved["code"], "a chartplotter file already carries this name"
    assert body["latitude"] == pytest.approx(47.40833, abs=1e-4)


def test_correcting_a_place_refuses_an_unknown_one_a_bad_position_and_a_taken_name(
    client: TestClient,
) -> None:
    assert client.patch("/v1/places/999", json={"name": "x"}).status_code == 404
    saved = _place(client)
    _place(client, name="TYC dock", position="47.28, -122.44")

    bad = client.patch(f"/v1/places/{saved['id']}", json={"position": "200, -122"})
    assert bad.status_code == 422, bad.text
    assert "out of range" in bad.json()["detail"]

    taken = client.patch(f"/v1/places/{saved['id']}", json={"name": "TYC dock"})
    assert taken.status_code == 409, taken.text


def test_a_correction_that_names_nothing_leaves_the_place_alone(client: TestClient) -> None:
    saved = _place(client, zoom=14)
    unchanged = client.patch(f"/v1/places/{saved['id']}", json={})
    assert unchanged.status_code == 200, unchanged.text
    body = unchanged.json()
    assert body["latitude"] == saved["latitude"]
    assert body["zoom"] == 14
    assert body["kind"] == saved["kind"]
    assert body["captured_by"] == "crew"


# --- the gate: a documented mark cannot quietly disappear --------------------------------------


def _import_fixture(client: TestClient, leg_id: int) -> dict[str, Any]:
    document = json.loads(FIXTURE.read_text())
    response = client.post(f"/v1/legs/{leg_id}/courses/import", json={"document": document})
    assert response.status_code == 201, response.text
    imported: dict[str, Any] = response.json()
    return imported


def _confirm(
    client: TestClient,
    course_id: int,
    *,
    marks: list[dict[str, Any]] | None = None,
    unplaceable: list[dict[str, Any]] | None = None,
) -> httpx.Response:
    payload: dict[str, Any] = {
        "marks": marks
        if marks is not None
        else [
            {"name": "Start", "latitude": 47.2805, "longitude": -122.4415, "rounding": "port"},
            {
                "name": "Allen Shoal limiting mark",
                "latitude": 47.4,
                "longitude": -122.5,
                "rounding": "starboard",
            },
        ],
        "unplaceable": unplaceable or [],
    }
    response: httpx.Response = client.post(f"/v1/courses/{course_id}/confirm", json=payload)
    return response


def test_a_documented_mark_left_out_is_refused_by_name(client: TestClient) -> None:
    leg_id = _leg(client)
    course_id = _import_fixture(client, leg_id)["course"]["id"]
    response = _confirm(
        client,
        course_id,
        marks=[
            {"name": "Start", "latitude": 47.2805, "longitude": -122.4415, "rounding": "port"},
            {"name": "Finish", "latitude": 47.29, "longitude": -122.43, "rounding": "none"},
        ],
    )
    assert response.status_code == 422, response.text
    assert "Allen Shoal limiting mark" in response.json()["detail"]
    assert "neither placed nor declared unplaceable" in response.json()["detail"]


def test_a_documented_mark_can_be_declared_unplaceable_with_a_reason(client: TestClient) -> None:
    leg_id = _leg(client)
    course_id = _import_fixture(client, leg_id)["course"]["id"]
    response = _confirm(
        client,
        course_id,
        marks=[
            {"name": "Start", "latitude": 47.2805, "longitude": -122.4415, "rounding": "port"},
            {"name": "Finish", "latitude": 47.29, "longitude": -122.43, "rounding": "none"},
        ],
        unplaceable=[
            {
                "name": "Allen Shoal limiting mark",
                "reason": "the mark is laid on the day; the SI gives no position or symbol",
            }
        ],
    )
    assert response.status_code == 201, response.text
    assert [mark["name"] for mark in response.json()["marks"]] == ["Start", "Finish"]


def test_an_unplaceable_entry_must_name_a_documented_mark_and_say_why(client: TestClient) -> None:
    leg_id = _leg(client)
    course_id = _import_fixture(client, leg_id)["course"]["id"]
    unknown = _confirm(
        client, course_id, unplaceable=[{"name": "Buoy nine", "reason": "could not find it"}]
    )
    assert unknown.status_code == 422, unknown.text
    assert "is not a mark this document names" in unknown.json()["detail"]

    blank = _confirm(
        client,
        course_id,
        marks=[
            {"name": "Start", "latitude": 47.2805, "longitude": -122.4415, "rounding": "port"},
            {"name": "Finish", "latitude": 47.29, "longitude": -122.43, "rounding": "none"},
        ],
        unplaceable=[{"name": "Allen Shoal limiting mark", "reason": " "}],
    )
    assert blank.status_code == 422, blank.text
    assert "say why" in blank.json()["detail"]

    both = _confirm(
        client,
        course_id,
        unplaceable=[
            {"name": "Allen Shoal limiting mark", "reason": "could not find it on the chart"}
        ],
    )
    assert both.status_code == 422, both.text
    assert "is also placed" in both.json()["detail"]


def _links(client: TestClient, course_id: int) -> list[tuple[int, bool]]:
    """The (place id, override) pairs a confirmed course recorded."""
    with client.app.state.session_factory() as session:  # type: ignore[attr-defined]
        course = session.get(Course, course_id)
        assert course is not None
        links = [mark.place_link for mark in course.marks]
        return [(link.place_id, link.override) for link in links if link is not None]


def test_a_placed_mark_records_the_library_place_and_whether_this_race_moved_it(
    client: TestClient,
) -> None:
    leg_id = _leg(client)
    place = _place(client, position="47 24.0 N 122 30.0 W")
    course_id = _import_fixture(client, leg_id)["course"]["id"]

    moved = _confirm(
        client,
        course_id,
        marks=[
            {"name": "Start", "latitude": 47.2805, "longitude": -122.4415, "rounding": "port"},
            {
                "name": "Allen Shoal limiting mark",
                "latitude": 47.41,
                "longitude": -122.5,
                "rounding": "starboard",
                "place_id": place["id"],
            },
        ],
    )
    assert moved.status_code == 201, moved.text
    verified = moved.json()
    assert _links(client, verified["id"]) == [(place["id"], True)]

    with client.app.state.session_factory() as session:  # type: ignore[attr-defined]
        library = session.get(Place, place["id"])
        assert library is not None
        assert library.latitude == pytest.approx(47.4), "the library keeps its own position"

    boat = __import__("tests.boat_helpers", fromlist=["add_boat"]).add_boat(client, "Margaret II")
    polar = upload_generic_polar(client, boat["id"])
    run = client.post(
        "/v1/runs",
        json={
            "name": "Winter Vashon",
            "leg_id": leg_id,
            "boat_id": boat["id"],
            "polar_set_id": polar["id"],
            "course_id": verified["id"],
        },
    )
    assert run.status_code == 201, run.text
    pinned = [mark["place"] for mark in run.json()["pins"]["course"]["marks"]]
    assert pinned == [None, "ALLENSHO"]


def test_a_mark_that_sits_exactly_on_its_place_is_not_an_override(client: TestClient) -> None:
    leg_id = _leg(client)
    place = _place(client, position="47 24.0 N 122 30.0 W")
    course_id = _import_fixture(client, leg_id)["course"]["id"]
    confirmed = _confirm(
        client,
        course_id,
        marks=[
            {"name": "Start", "latitude": 47.2805, "longitude": -122.4415, "rounding": "port"},
            {
                "name": "Allen Shoal limiting mark",
                "latitude": place["latitude"],
                "longitude": place["longitude"],
                "rounding": "starboard",
                "place_id": place["id"],
            },
        ],
    )
    assert confirmed.status_code == 201, confirmed.text
    assert _links(client, confirmed.json()["id"]) == [(place["id"], False)]


def test_a_place_named_by_a_mark_must_exist(client: TestClient) -> None:
    leg_id = _leg(client)
    course_id = _import_fixture(client, leg_id)["course"]["id"]
    response = _confirm(
        client,
        course_id,
        marks=[
            {"name": "Start", "latitude": 47.2805, "longitude": -122.4415, "rounding": "port"},
            {
                "name": "Allen Shoal limiting mark",
                "latitude": 47.4,
                "longitude": -122.5,
                "rounding": "starboard",
                "place_id": 999,
            },
        ],
    )
    assert response.status_code == 404, response.text
    assert "place 999 not found" in response.json()["detail"]
