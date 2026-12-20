# Recorded weather, so the pipeline runs offline

The test data a round or an automated test loads is listed in `fixtures/data/manifest.json` and read
with `./dev data`; [docs/test-data.md](../docs/test-data.md) explains the command and how to add a set
(SCRUM-1073).

The `fixtures` service in `compose.yaml` serves this directory at
`http://localhost:8001/weather/`, read-only, next to the race documents from
[`docs/fixtures`](../docs/fixtures) at `http://localhost:8001/documents/`.

`weather/` holds the wind, current and tide responses for the reference race weekend, recorded
from the live sources with their URLs, retrieval time and licence. `weather/index.json` is the
manifest; `weather/readings/2026-11-07-san-juan/README.md` explains each file and what its numbers
are and are not.

The API reads the same directory directly when `CONDITIONS_RECORDINGS` is set to it, so
`docker compose up` answers a conditions request with no internet: for the recorded place and
weekend, and a clear refusal for any other. A deployment without that variable fetches live.

The remaining increment that records here is **SCRUM-615**, which records the extraction output for
the Winter Vashon NOR and SI so the parser's expectations are reviewable without a paid model call.

Each recording is a file plus a line in a short README beside it saying where it came from, when,
and what the numbers mean — the same provenance rule the application applies to live data.

`weather/readings/2026-11-07-san-juan/waves-gfswave.json` is the wave answer for the same point and
window. Every hour is 0.0 m: the 0.25° cell covers land inside the islands, so the API keeps it as
"no sea point" rather than calm water. `weather/index.json` records each reply's URL and retrieval
time.
