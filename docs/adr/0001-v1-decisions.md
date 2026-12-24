# ADR 0001 — The version 1 decisions

- **Status:** accepted, 2026-12-05; corrected 2026-12-09
  ([SCRUM-684](https://nehes.atlassian.net/browse/SCRUM-684)) — the geometry is planar, not Shapely,
  and two items listed as open are settled
- **Deciders:** the owner, on epic [SCRUM-597](https://nehes.atlassian.net/browse/SCRUM-597)
- **Supersedes:** nothing. This is the first record of the calls.
- **Scope:** the stack and the planning semantics of version 1.

## Context

Three architecture conversations were written independently and all three are in
[`docs/`](../README.md): ChatGPT's modular monolith on PostgreSQL/PostGIS, Claude's single free VM
with SQLite and no sign-in, and Gemini's FastAPI/Leaflet design with SQLite/SpatiaLite. They agree on
the product — one boat, a course from the SI and NOR with a human confirming it, free met-ocean
data, an optimised route, a time-based sail plan, GPX and a printable plan — and disagree on the
stack, the build order and the first router.

The epic holds a decision register with the call for version 1 and the condition that would reopen
it. This ADR is that register written down where the repository can version it, plus the four
answers given on 2026-12-05 that settled the questions the register left open.

Reading order for a newcomer: this page, then [`docs/README.md`](../README.md), then the `v0`
documents for the reasoning.

## The register

| Question | chatgpt v0 | claude v0 | gemini v0 | Decision for v1 | Reopen when |
| --- | --- | --- | --- | --- | --- |
| Data store | PostgreSQL/PostGIS | SQLite plus files | SQLite/SpatiaLite | **SQLite through SQLAlchemy, planar geometry in `app/constraints.py`; no Shapely and no spatial SQL in the v1 path** | concurrent writers or real spatial queries arrive |
| Map engine | MapLibre | MapLibre | Leaflet | **MapLibre GL JS** | vector chart layers become the limiting factor |
| First router | isochrone optimizer | fixed-track evaluator first | isochrone solver | **Fixed-track evaluator first, the optimizer as its own increment** | the evaluator is trusted on a real race |
| Document extraction | AI-assisted structured extraction | question list plus JSON contract, chat path first | classic PDF/HTML parsing | **JSON contract with fail-closed validation; chat/paste path first, API path second, parser third** | measured accuracy on the test races |
| Hosting | Docker Compose on a small VPS | free e2-micro plus Caddy | Cloud Run or e2-micro | **Cloud Run, one container, SQLite replicated by Litestream ([ADR 0002](0002-cloud-run-hosting.md))** | concurrent writers, a custom hostname, or the free tier no longer covering the traffic |
| Access control | user accounts | none, unlisted URL plus rate limits | IAP or crew token | **Unlisted URL, per-address rate limit, daily run cap; a shared token if the URL leaks** | someone outside the crew needs in |
| Waves | full module | display only, simple fetch estimate | full layer | **Fetch and display; waves do not change predicted speed in v1** | calibration shows the gap matters |
| Sail selection | polar-based comparison | editable crossover table | TWA/TWS envelopes | **Editable crossover table, labelled range-based, with a change penalty** | per-sail polars exist |
| Start time | one confirmed start per race | one start | unspecified | **One confirmed start, keeping its source and confirmation; the model stays multi-fleet ready** | a race with divisions matters |

## The four answers of 2026-12-05

These settle the questions the register left open. They are recorded here because the epic holds
them in a comment, and a comment is not a document the repository can review.

### 1. The objective is elapsed time

The router minimises predicted elapsed time. Corrected time is computed from elapsed plus the
rating and is **reported, never optimised**, so the handicap stays out of the search. Revisit only
if the crew ever wants to sail to the handicap rather than to the water.

### 2. One plan per leg

A race is an event with ordered legs. Round the County has two, one per day, each with its own
start, course and result. The domain model keys a run to a **leg** — not to a day, not to the event.

### 3. The start time is the crew's to confirm

The crew enters this boat's own start. The SI and NOR supply the reference the crew checks it
against; an extracted start never routes a run unconfirmed, and no rule is invented to choose
between divisions that start at different times.

### 4. UTC storage, local display, zone pinned per fixture

Every time is stored in UTC and displayed in the event's local zone. Each fixture pins the
conversion **at the date it covers** rather than converting at read time — the 2026 reference
weekend (7–8 November) falls after the 1 November change, so its published times are PST (UTC−8)
and the fixtures say so explicitly.

## Consequences

- **SCRUM-600** models `Event → Leg → Run`, with a run's start carrying its source and its
  confirmation.
- **SCRUM-601** optimises elapsed time and leaves the handicap in the report.
- **SCRUM-604** takes the start from the crew with the SI and NOR as the reference.
- **SCRUM-607** asserts one prediction per leg and pins the zone at the fixture.
- **SCRUM-602**, this ticket, builds the stack the register implies: FastAPI, React with
  TypeScript, MapLibre GL JS, one Compose stack. It deliberately ships **no database** — SQLite
  arrives with SCRUM-600, when there is a `Event → Leg → Run` to persist. The `api-data` volume is
  declared now so the composition is complete and the data has somewhere to land.
- "No spatial SQL in the v1 path" means geometry is plain planar maths over coordinate pairs,
  serialised into the polygon file the constraint check reads, not stored in a spatial column. There
  is no Shapely either: the module documents the flat plane it assumes, as the README says. Adding
  PostGIS or SpatiaLite is the reopen condition, not a refactor to attempt early (SCRUM-684).

## Still open, and not decided here

The register does not settle these, and this ADR does not invent them:

- The 2026 Round the County SI, NOR and results — requested from the race director. The 2025
  results are the interim fixture; the 2026–2027 Southern Sound Series documents are in
  [`docs/fixtures/`](../fixtures/southern-sound-series-2026-2027/README.md).
- The chartplotter model, its waypoint count and its name-length limit — SCRUM-608 takes the safe
  side until it is known.
- ~~The crew hostname and its TLS certificate~~ — settled by [ADR 0002](0002-cloud-run-hosting.md):
  the Cloud Run service URL is the unlisted URL, and its certificate is Google's.
- ~~Which free-tier model the capped extraction path uses, and its monthly cap~~ — settled by
  [SCRUM-611](https://nehes.atlassian.net/browse/SCRUM-611), which built the paid path and recorded
  its cap in [`docs/paid-extraction.md`](../paid-extraction.md).
- ~~The current stations along the course~~ — settled by
  [SCRUM-614](https://nehes.atlassian.net/browse/SCRUM-614), whose answer
  [`docs/weather-sources.md`](../weather-sources.md) names.
