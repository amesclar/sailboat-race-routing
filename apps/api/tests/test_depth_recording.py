"""Recording a course's depth from the page: its stages, its limits and its new box (SCRUM-917).

The network is mocked: no test fetches NOAA. The grid is the real one, built by `app/depth_grid.py`
from a tiny invented polygon, so a finished job's box is a box the loader answers from.
"""

from __future__ import annotations

import threading
import time
import urllib.error
import urllib.request
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from pathlib import Path
from typing import Any, cast

import pytest
from fastapi.testclient import TestClient

from app import depth_mask, depth_recording
from app.config import Settings
from app.depth_api import router as depth_router  # noqa: F401 - imported so the module is loaded
from app.depth_recording import Bounds, DepthRecorder, FetchFailed
from app.main import create_app

# A box in water nothing else records, and one depth area over all of it: 4 m under every cell.
NORTH_SEA = {"west": 3.0, "south": 56.0, "east": 3.1, "north": 56.1}
AREA = {
    "type": "Feature",
    "properties": {"DRVAL1": 4.0, "DRVAL2": 20.0, "DSNM": "US5TEST.000"},
    "geometry": {
        "type": "Polygon",
        "coordinates": [[[2.9, 55.9], [3.2, 55.9], [3.2, 56.2], [2.9, 56.2], [2.9, 55.9]]],
    },
}


def feature_collection() -> list[dict[str, Any]]:
    """What the mocked fetch answers: the same area, as the service would send it."""
    return [AREA]


def areas(_bounds: Bounds) -> list[dict[str, Any]]:
    """A fetch that answers at once."""
    return feature_collection()


class BlockedFetch:
    """A fetch that waits until the test lets it go, so a running job can be looked at."""

    def __init__(self) -> None:
        self.started = threading.Event()
        self.release = threading.Event()

    def __call__(self, _bounds: Bounds) -> list[dict[str, Any]]:
        self.started.set()
        assert self.release.wait(timeout=10), "the test never released the fetch"
        return feature_collection()


@pytest.fixture
def directory(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """An overlay directory the API reads, named the way a deployment names one."""
    overlay = tmp_path / "overlay"
    monkeypatch.setenv("DEPTH_OVERLAY_DIR", str(overlay))
    depth_mask.clear_cache()
    return overlay


@contextmanager
def client_for(
    directory: Path, fetch: Callable[[Bounds], list[dict[str, Any]]] = areas
) -> Iterator[TestClient]:
    """A stack whose recorder is the test's: the same routes, a fetch that stays on the machine."""
    application = create_app(Settings(environment="test", depth_overlay_dir=str(directory)))
    with TestClient(application) as client:
        application.state.depth_recorder = DepthRecorder(str(directory), fetch=fetch)
        yield client
    application.state.session_factory.kw["bind"].dispose()
    depth_mask.clear_cache()


def wait_for(client: TestClient, job_id: str, timeout: float = 20.0) -> dict[str, Any]:
    """The job's last answer, once it has stopped moving."""
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        body = cast(dict[str, Any], client.get(f"/v1/depth/recordings/{job_id}").json())
        if body["state"] in {"done", "failed"}:
            return body
        time.sleep(0.01)
    raise AssertionError(f"the job never finished: {body}")


def test_a_finished_recording_adds_its_box_to_the_grid(directory: Path) -> None:
    """The notice stops for a recorded box because the route that lists the boxes names it."""
    with client_for(directory) as client:
        started = client.post("/v1/depth/recordings", json={**NORTH_SEA, "name": "North Sea race"})

        assert started.status_code == 202
        job = started.json()
        assert job["state"] in {"queued", "fetching", "gridding"}
        assert job["id"]

        done = wait_for(client, job["id"])
        assert done["state"] == "done"
        assert done["day"] is not None
        assert "North Sea race" in str(done["source"])

        boxes = client.get("/v1/depth").json()["boxes"]
        assert "North Sea race" in [box["name"] for box in boxes]
        recorded = [box for box in boxes if box["name"] == "North Sea race"][0]
        assert recorded["west"] <= NORTH_SEA["west"] <= recorded["east"]
        assert recorded["south"] <= NORTH_SEA["south"] <= recorded["north"]

    # The router's own reader answers from the new box, with the depth the recording gave.
    mask = depth_mask.read_all(depth_mask.DEPTH_PATH, directory)
    assert mask is not None
    assert mask.covers(56.0, 3.0)
    assert mask.shallow(56.0, 3.0) == pytest.approx(4.0)


def test_the_committed_asset_keeps_its_boxes_and_its_pin(directory: Path) -> None:
    """A recorded box is merged beside the committed grid, never in place of it."""
    with client_for(directory) as client:
        job = client.post("/v1/depth/recordings", json=NORTH_SEA).json()
        wait_for(client, job["id"])

        body = client.get("/v1/depth").json()

    assert body["available"] is True
    names = [box["name"] for box in body["boxes"]]
    assert names[:4] == [
        "San Francisco Bay",
        "San Juan Islands",
        "Admiralty Inlet and Puget Sound",
        "Bellingham Bay to Point Roberts",
    ]
    assert len(names) == 5


def test_a_box_already_recorded_answers_the_existing_job(directory: Path) -> None:
    """A second press does not rebuild a grid that is already there."""
    with client_for(directory) as client:
        first = client.post("/v1/depth/recordings", json=NORTH_SEA).json()
        wait_for(client, first["id"])

        second = client.post("/v1/depth/recordings", json=NORTH_SEA)

        assert second.status_code == 202
        assert second.json()["id"] == first["id"]
        assert second.json()["state"] == "done"

    # A fresh process finds the box on disk and answers it without fetching anything (SCRUM-917).
    reopened = DepthRecorder(str(directory), fetch=areas)
    answered = reopened.start(Bounds(**NORTH_SEA), "North Sea race")
    assert answered.state == "done"
    assert answered.day is not None


def test_a_running_job_is_named_before_it_finishes_and_holds_the_next_one(directory: Path) -> None:
    """A job's stage is readable within a second, and one box is recorded at a time."""
    fetch = BlockedFetch()
    with client_for(directory, fetch) as client:
        started = client.post("/v1/depth/recordings", json=NORTH_SEA).json()
        assert fetch.started.wait(timeout=10)

        running = client.get(f"/v1/depth/recordings/{started['id']}").json()
        assert running["state"] == "fetching"

        other = client.post(
            "/v1/depth/recordings",
            json={"west": 4.0, "south": 56.0, "east": 4.1, "north": 56.1},
        )
        assert other.status_code == 409
        assert "one box is recorded at a time" in other.json()["detail"]

        fetch.release.set()
        assert wait_for(client, started["id"])["state"] == "done"


def test_a_failed_fetch_is_one_sentence_and_leaves_no_box(directory: Path) -> None:
    """A failure names its reason, and the overlay holds no half-written grid."""

    def refuse(_bounds: Bounds) -> list[dict[str, Any]]:
        raise FetchFailed("the depth service answered 500")

    with client_for(directory, refuse) as client:
        started = client.post("/v1/depth/recordings", json=NORTH_SEA).json()
        failed = wait_for(client, started["id"])

    assert failed["state"] == "failed"
    assert failed["reason"] == "the depth service answered 500"
    assert list(Path(directory).glob("*.bin.z")) == []


def test_a_box_past_the_limit_is_refused_by_the_limit_it_hit(directory: Path) -> None:
    """Four degrees a side is the cap; a wider box is the request's mistake, not the service's."""
    with client_for(directory) as client:
        response = client.post(
            "/v1/depth/recordings",
            json={"west": -130.0, "south": 40.0, "east": -120.0, "north": 48.0},
        )

    assert response.status_code == 400
    assert "at most 4 degrees square" in response.json()["detail"]


def test_an_upside_down_box_is_refused(directory: Path) -> None:
    """A box whose corners do not bound water is not a box."""
    with client_for(directory) as client:
        response = client.post(
            "/v1/depth/recordings",
            json={"west": 3.1, "south": 56.0, "east": 3.0, "north": 56.1},
        )

    assert response.status_code == 400
    assert "not a box" in response.json()["detail"]


def test_a_deployment_with_no_store_takes_no_recording() -> None:
    """No directory named is one sentence, not a file written somewhere nobody chose."""
    application = create_app(Settings(environment="test"))
    with TestClient(application) as client:
        response = client.post("/v1/depth/recordings", json=NORTH_SEA)

    application.state.session_factory.kw["bind"].dispose()
    assert response.status_code == 503
    assert "DEPTH_OVERLAY_DIR is not set" in response.json()["detail"]


def test_the_job_route_knows_no_other_id(directory: Path) -> None:
    """An id this process never issued is a 404, not a guess."""
    with client_for(directory) as client:
        response = client.get("/v1/depth/recordings/000000000000")

    assert response.status_code == 404


def test_the_fetch_pages_while_the_service_says_more_remain_even_on_a_short_page(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A short page with exceededTransferLimit=true is not the last page (SCRUM-1429)."""
    pages: list[dict[str, Any]] = [
        {"features": [AREA] * 945, "exceededTransferLimit": True},
        {"features": [AREA] * 55},
    ]
    offsets: list[int] = []

    def page(_bounds: Bounds, offset: int, *, timeout: float = 60.0) -> dict[str, Any]:
        offsets.append(offset)
        return pages[len(offsets) - 1]

    monkeypatch.setattr(depth_recording, "_page", page)

    features = depth_recording.fetch_areas(Bounds(**NORTH_SEA))

    assert len(features) == 1_000
    assert offsets == [0, 945]


def test_the_fetch_pages_past_the_services_answer_size(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The service gives 1,000 areas at a time; the San Juan box holds thousands more."""
    pages = [
        {"features": [AREA] * depth_recording.PAGE},
        {"features": [AREA] * 3},
    ]
    offsets: list[int] = []

    def page(_bounds: Bounds, offset: int, *, timeout: float = 60.0) -> dict[str, Any]:
        offsets.append(offset)
        return pages[len(offsets) - 1]

    monkeypatch.setattr(depth_recording, "_page", page)

    features = depth_recording.fetch_areas(Bounds(**NORTH_SEA))

    assert len(features) == depth_recording.PAGE + 3
    assert offsets == [0, depth_recording.PAGE]


class FakeAnswer:
    """What `urlopen` answers in these tests: a body and the context-manager protocol."""

    def __init__(self, body: bytes) -> None:
        self.body = body

    def read(self) -> bytes:
        return self.body

    def __enter__(self) -> FakeAnswer:
        return self

    def __exit__(self, *arguments: object) -> None:
        return None


def test_one_page_carries_the_query_the_service_reads(monkeypatch: pytest.MonkeyPatch) -> None:
    """The request names the layer, the fields, the box and the page, so a page is reproducible."""
    seen: list[str] = []

    def urlopen(url: str, timeout: float = 60.0) -> FakeAnswer:
        seen.append(url)
        return FakeAnswer(b'{"features": []}')

    monkeypatch.setattr(urllib.request, "urlopen", urlopen)

    document = depth_recording._page(Bounds(**NORTH_SEA), 1_000)

    assert document == {"features": []}
    assert seen[0].startswith(depth_recording.SERVICE_URL)
    assert "outFields=DRVAL1%2CDRVAL2%2CDSNM" in seen[0]
    assert "resultOffset=1000" in seen[0]
    assert "outSR=4326" in seen[0]


@pytest.mark.parametrize(
    ("fault", "sentence"),
    [
        ("http", "the depth service answered 500"),
        ("network", "the depth service did not answer within 60 s"),
        ("body", "the depth service answered with something that is not GeoJSON"),
        ("list", "the depth service answered with something that is not GeoJSON"),
        ("error", "the depth service refused the query: bad box"),
        ("bare", "the depth service refused the query: no reason given"),
    ],
)
def test_a_page_that_fails_says_so_in_one_sentence(
    monkeypatch: pytest.MonkeyPatch, fault: str, sentence: str
) -> None:
    """Each way the service can fail answers a sentence the page can show."""

    def urlopen(_url: str, timeout: float = 60.0) -> FakeAnswer:
        if fault == "http":
            raise urllib.error.HTTPError(_url, 500, "boom", {}, None)  # type: ignore[arg-type]
        if fault == "network":
            raise urllib.error.URLError("no route")
        if fault == "body":
            return FakeAnswer(b"not json")
        if fault == "list":
            return FakeAnswer(b"[]")
        if fault == "error":
            return FakeAnswer(b'{"error": {"message": "bad box"}}')
        return FakeAnswer(b'{"error": "bad box"}')

    monkeypatch.setattr(urllib.request, "urlopen", urlopen)

    with pytest.raises(FetchFailed) as failure:
        depth_recording._page(Bounds(**NORTH_SEA), 0)

    assert str(failure.value) == sentence


def test_a_failed_fetch_is_retried_once(directory: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """A service that misses once does not cost the crew a recording."""
    calls: list[int] = []

    def once(_bounds: Bounds) -> list[dict[str, Any]]:
        calls.append(1)
        if len(calls) == 1:
            raise FetchFailed("the depth service answered 503")
        return feature_collection()

    monkeypatch.setattr(depth_recording, "RETRY_PAUSE_S", 0.0)
    with client_for(directory, once) as client:
        started = client.post("/v1/depth/recordings", json=NORTH_SEA).json()
        done = wait_for(client, started["id"])

    assert done["state"] == "done"
    assert len(calls) == 2


def test_a_job_that_dies_says_so_rather_than_waiting_at_gridding(directory: Path) -> None:
    """An error nobody named is still a sentence on the page and not a job that never moves."""

    def broken(_bounds: Bounds) -> list[dict[str, Any]]:
        raise RuntimeError("the disk went away")

    with client_for(directory, broken) as client:
        started = client.post("/v1/depth/recordings", json=NORTH_SEA).json()
        failed = wait_for(client, started["id"])

    assert failed["state"] == "failed"
    assert failed["reason"] == "the recording stopped on an error the server did not name"


def test_a_fetch_refusal_is_the_jobs_reason(directory: Path) -> None:
    """A box the service has no depth areas for fails with that sentence, not a retry loop."""

    def empty(_bounds: Bounds) -> list[dict[str, Any]]:
        raise depth_recording.RecordingRefused("the depth service has no depth areas in this box")

    with client_for(directory, empty) as client:
        started = client.post("/v1/depth/recordings", json=NORTH_SEA).json()
        failed = wait_for(client, started["id"])

    assert failed["reason"] == "the depth service has no depth areas in this box"


def test_a_second_press_while_a_job_runs_answers_that_job(directory: Path) -> None:
    """The same box twice is one job, so the button cannot start two grids of the same water."""
    fetch = BlockedFetch()
    with client_for(directory, fetch) as client:
        first = client.post("/v1/depth/recordings", json=NORTH_SEA).json()
        assert fetch.started.wait(timeout=10)

        second = client.post("/v1/depth/recordings", json=NORTH_SEA).json()
        assert second["id"] == first["id"]

        fetch.release.set()
        assert wait_for(client, first["id"])["state"] == "done"

        third = client.post("/v1/depth/recordings", json=NORTH_SEA).json()

    assert third["state"] == "done"


def test_a_corrupt_overlay_file_is_not_a_recorded_box(directory: Path) -> None:
    """A file that cannot be read is rebuilt rather than answered as done."""
    bounds = Bounds(**NORTH_SEA).padded().snapped()
    directory.mkdir(parents=True, exist_ok=True)
    (directory / f"{bounds.key}.bin.z").write_bytes(b"not zlib")
    depth_mask.clear_cache()

    recorder = DepthRecorder(str(directory), fetch=areas)

    assert recorder._recorded(bounds) is None
    assert recorder.directory == directory
    assert DepthRecorder(None)._recorded(bounds) is None
    with pytest.raises(depth_recording.RecordingRefused):
        DepthRecorder(None).start(Bounds(**NORTH_SEA))


def test_a_service_without_a_recorder_says_so(directory: Path) -> None:
    """A process that never built one answers a sentence rather than a crash."""
    application = create_app(Settings(environment="test", depth_overlay_dir=str(directory)))
    with TestClient(application) as client:
        application.state.depth_recorder = None
        response = client.post("/v1/depth/recordings", json=NORTH_SEA)

    application.state.session_factory.kw["bind"].dispose()
    assert response.status_code == 503
    assert response.json()["detail"] == "this service has no depth recorder"


def test_a_box_with_no_depth_area_is_refused_rather_than_recorded(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """An empty grid would tell a crew the recording is ready and nothing about the water."""
    monkeypatch.setattr(depth_recording, "_page", lambda *a, **k: {"features": []})

    with pytest.raises(depth_recording.RecordingRefused) as refusal:
        depth_recording.fetch_areas(Bounds(**NORTH_SEA))

    assert "no depth areas in this box" in str(refusal.value)
