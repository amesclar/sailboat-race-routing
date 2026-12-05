# Recorded weather, so the pipeline runs offline

The `fixtures` service in `compose.yaml` serves this directory at
`http://localhost:8001/weather/`, read-only, next to the race documents from
[`docs/fixtures`](../docs/fixtures) at `http://localhost:8001/documents/`.

Nothing is here yet. The directory exists so two later increments have somewhere to commit to
rather than reaching for a live API mid-test:

- **SCRUM-603** records the wind and current fields for the reference race date, with their source,
  mode and retrieval time, under `readings/`.
- **SCRUM-615** records the extraction output for the Winter Vashon NOR and SI, so the parser's
  expectations are reviewable without a paid model call.

Each recording is a file plus a line in a short README beside it saying where it came from, when,
and what the numbers mean — the same provenance rule the application applies to live data.
