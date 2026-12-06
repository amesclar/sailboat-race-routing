# Sharing wind-map's weather layer with the race planner

A refactoring assessment for two independently deployable applications:
`amesclar/wind-map` (weather display, v0.18.0) and `amesclar/sailboat-race-routing`
(route planner, unreleased at 0.0.0). Reviewed 2026-12-06.

- **wind-map:** `develop` at `d214010` (SCRUM-652, the shared-tools retrofit).
- **sailboat-race-routing:** `develop` at `1d10aff`.
- **Trackers:** 13 open wind-map issues and 26 open planner issues, both filtered on the
  Jira `System` field, plus the completed history used to see what was already built twice.
- **Verdict up front:** stay on two repositories. Extract the weather layer into one
  version-pinned Python package owned by wind-map, share the *pure* chart-rendering maths as a
  pinned TypeScript module set, and keep every HTTP surface, database, deploy pipeline and map
  library where it is.

This document is the report behind epic **SCRUM-695**; the eight pieces of work it recommends are
its children (SCRUM-692 to SCRUM-700), and SCRUM-701 carries the migration of the architecture
documents that used to sit in `docs/`.

---

## 1. What was reviewed, and how

| Input | What was read |
| --- | --- |
| wind-map source | The whole `backend/app` tree (48 modules, about 5,900 lines) and the pure render modules under `frontend/src/utils`; read from a read-only clone at `d214010`. |
| Planner source | The whole `apps/api/app` tree (25 modules, about 8,500 lines), `apps/web/src`, the rules and the documented gates; read from `develop` at `1d10aff`. |
| wind-map backlog | 13 open issues on the `System = wind-map` filter, plus the completed history. |
| Planner backlog | 26 open issues on the `System = sailboat-race-routing` filter, plus the completed history. |
| Both rule sets | `.rules/` in each repository: ticket-first flow, coverage gates, documentation and release rules. |

Nothing was executed. Neither Python environment nor `node_modules` was installed in the review
workspace, so every claim about behaviour comes from reading source and the repositories' own
documented tests. Section 9 lists what that leaves unverified.

---

## 2. What each application is today

### wind-map — the mature weather client

- **Shape:** one FastAPI service that also serves the built React SPA, one SQLite database
  replicated by Litestream, one Cloud Run service. Python 3.15 base image, Node build stage.
- **Backend size:** 48 modules, about 5,900 lines, plus 42 test files.
- **Frontend size:** 170 TS/TSX files, about 11,400 lines; React 19, Leaflet 1.9.4 for the map,
  MapLibre 6.19.0 only for the Seamap layer, Vite 8, Vitest 5.
- **Layers built:** a pooled Open-Meteo client with retries, `Retry-After` handling and a
  quota-exhausted error; an eight-model catalogue with run cadence, horizon and last/next run
  times; forecast, grid, currents, waves, tides, geocoding and Google-session routes; SQLite caches
  keyed `(lat, lon, hour, model)` where one hourly request stores a whole UTC day; per-client token
  buckets spent only when an upstream call is about to happen; a daily upstream-spend counter and
  a `/api/ready` that reports quota; a bundled 1 km GLOBE land mask used to stop wave arrows
  appearing on narrow islands; and map export (PNG/JPEG/PDF, single frame and time range).

### sailboat-race-routing — the domain-heavy planner

- **Shape:** two images behind nginx locally and in CI, plus a `deploy` image that serves the page,
  the API and Litestream from one container on Cloud Run. Python 3.12, React 19, MapLibre GL 5.24,
  Vite 8, Vitest 5.
- **Backend size:** 25 modules, about 8,500 lines, 24 test files, a 100% coverage gate.
- **Frontend size:** about 5,800 lines, one page (`RunPage`) that owns the single request body a
  plan is made from.
- **Domain built:** boats, sails and polar sets; events, legs, courses and versions; the SI/NOR
  import contract with a confirmation gate; the place library; the fixed-track evaluator; the
  isochrone router; exports as GPX, CSV and PDF; route constraints and validation; the capped
  paid-extraction path; and a single `app/weather.py` (930 lines) that is its own weather client —
  Open-Meteo wind (HRRR 3 km first, GFS 0.11° as a warned fallback), NOAA CO-OPS harmonic current
  predictions and tide, GFS Wave for display only, provenance on every series, window refusals, and
  a recorded source for offline tests.

The asymmetry is the point: wind-map owns weather *breadth*; the planner owns race *depth*. The
weather client in the planner is the only part that duplicates wind-map's competence, and it is
the least domain-specific part of the planner.

---

## 3. Duplication inventory

| Capability | wind-map | planner | Verdict |
| --- | --- | --- | --- |
| Open-Meteo transport: pooled client, timeouts, retries with `Retry-After`, 429 → quota error, coverage rejection | `services/open_meteo.py` (189), `services/upstream.py` | `weather.py::read_json` + `LiveSource` (sync `urllib`, single timeout, no retry, no quota type) | **True duplicate, and wind-map's is stronger.** Extract. |
| Model catalogue: ids, names, cadence, horizon, aliases | `model_catalogue.py` (104), `model_availability.py`, `model_info.py` | `weather.py::Model` tuple (HRRR, GFS, GFS Wave) with fixed horizons | **Same concept, different tables.** Package owns the type and the resolution rules; each app keeps its own list in its profile. |
| Forecast window rules: max span, archive start, horizon, no straddling now | `services/time_window.py`, horizon helpers | `weather.py::conditions_series` + `_mode_for` + `_hours` | **Same rules, two implementations.** Extract as policy with per-caller limits. |
| Provenance and sample models (`source`, `mode`, `detail`, `resolution_km`, `retrieved_at`, `age_hours`) | response fields on each route, model metadata | `weather.py::Provenance`, `WindSample`, `CurrentSample`, `WaveSample`, `TideSample` | **Planner's is the stronger contract** (it reaches the PDF and CSV). Move it into the package, keep wire-compatible. |
| Caching | `forecast_cache.py`, `grid_weather_cache.py`, day-wide writes, hour-keyed rows | none — every plan refetches | **One-sided.** The planner inherits a cache it never built; expect latency and upstream-call wins. |
| Waves | `waves_service.py` (276) + `land_mask.py` (97) + GLOBE asset | `weather.py::parse_waves`, all-zero series refused as "land, not calm" | **Same provider family, different resolution.** Share the parser and the land mask; keep the planner's refusal as a policy warning. |
| Tides | `tide_service.py` (250): Marine sea level above MSL, 3-day window, parabola-refined extremes, "not for navigation" | CO-OPS harmonic predictions at Friday Harbor above MLLW | **Not duplicates** — chart datum versus mean sea level. One implementation, two providers, one vocabulary. |
| Currents | `currents_service.py` (276): Marine SMOC modelled field, 8 km, land cells dropped | CO-OPS station predictions, two nearest stations blended as vectors | **Not duplicates** — modelled field versus harmonic prediction. Share vector maths and station/cell selection only. |
| Land data | GLOBE 1 km mask bundled and preloaded at startup | `constraints.py` checks polygons from an operator file; no chart data ships (SCRUM-658 is the adapter work) | **Reuse opportunity, not duplication.** The mask is a coarse land check the planner lacks today. |
| Rate limiting and upstream budget | `rate_limit.py` (122) token bucket per client, spent only on upstream calls; `open_meteo_usage.py` daily spend; quota 503 with reset instant | `limits.py` DB-backed plan limiter (6/min per address, 100/day, 500 marks) with 429 and `Retry-After` | **Different axes.** The planner's is a job limiter; wind-map's is an upstream-spend limiter. Package takes the upstream axis; the plan limiter stays domain. |
| Chart rendering maths | `utils/windBarb.ts`, `windColorScale.ts`, `currentTiers.ts`, `waveTiers.ts`, `units.ts` — all pure | none (course map only) | **One-sided and already pure.** Share as a module set. |
| Base maps and nautical layers | `mapTiles.ts`, `mapChartSources.ts`, `mapOverlays.ts`, `seamapLayer.ts`, NOAA/CHS/NONNA/OpenSeaMap tables | bare MapLibre canvas | **Reuse opportunity.** Data tables and contracts transfer; Leaflet layer code does not. |
| Version badge and feedback tool | `frontend/src/vendor/` copies, pinned in `tools.lock` | not yet (SCRUM-650 is open) | **Already ticketed.** Extend `tools.lock` to carry the render modules too. |

Roughly 1,400–1,900 lines of provider, parsing, caching and policy code exist twice or exist only
in wind-map while the planner needs them. The domain code — `evaluate.py`, `routing.py`,
`constraints.py`, `intake.py`, `polars.py`, `exports.py`, `pdf.py` — has no counterpart and is not
touched by this refactor.

---

## 4. Target architecture

### The shape

```
                    ┌──────────────────────────────┐
                    │  wind-map  (owns the weather)│
  browser ────────► │  FastAPI + SPA, SQLite,      │
                    │  Litestream, Cloud Run       │
                    └───────────┬──────────────────┘
                                │ imports, pinned by tag
                    ┌───────────▼──────────────────┐
                    │  packages/weather-core        │
                    │  transport · providers ·     │
                    │  policy · cache · vectors ·  │
                    │  provenance models           │
                    └───────────▲──────────────────┘
                                │ imports, pinned by tag
                    ┌───────────┴──────────────────┐
  browser ────────► │  sailboat-race-routing       │
                    │  routing · evaluate ·        │
                    │  constraints · exports · PDF │
                    └──────────────────────────────┘
```

No runtime call between the two services, no shared database, no shared deploy pipeline. The only
new coupling is a version number.

### Where the package lives, and how it is pinned

Owned by wind-map, in the repository it already dominates:

```
wind-map/
  packages/weather-core/
    pyproject.toml          # name = "weather-core", requires-python = ">=3.12"
    src/weather_core/
    tests/
```

wind-map consumes it as a workspace path; the planner consumes it as a git dependency pinned to a
tag, which `uv.lock` then records down to the commit:

```toml
# sailboat-race-routing/apps/api/pyproject.toml
weather-core @ git+https://github.com/amesclar/wind-map@weather-core-v0.1.0#subdirectory=packages/weather-core
```

A third repository was considered and rejected for now: it would add a third CI pipeline, a third
release process and a third place for the shared rules to drift, for a package that only two
consumers read. If a third consumer ever appears, moving `packages/weather-core` into its own repo
is a `git filter-repo` and two dependency lines — the boundaries below are what make that cheap.

Because no third repository is created, the tracker needs no new `System` value: the package lands
under `wind-map` and the consumers under `sailboat-race-routing`.

### Package layers

| Layer | Contents (moved from wind-map unless noted) | Not in it |
| --- | --- | --- |
| `transport` | pooled `httpx` client, timeouts, retries with `Retry-After`, 429 → `QuotaExceededError`, coverage rejection, structured upstream errors | route shaping, HTTP status codes |
| `providers` | Open-Meteo forecast / archive / marine requests and parsers; NWS NDFD; NOAA CO-OPS (from the planner); recorded-fixture source (from the planner) | which provider a given feature prefers |
| `policy` | model and station tables, horizons, window rules, fallback rules, `Profile` type | app defaults |
| `cache` | cache protocol, SQLite implementation with day-wide writes and hour keys, in-memory implementation for tests | where an app puts its file |
| `models` | `Provenance`, `WindSample`, `CurrentSample`, `WaveSample`, `TideSample`, series and window types (planner's shapes, kept wire-compatible) | planner `Plan`/`Run` models |
| `vectors` | knots conversion, vector add/subtract, station or cell selection, two-station blending | routing or evaluation maths |

Deliberately **not** in the package: the planner's `evaluate`, `routing`, `constraints`, `polars`,
`exports`, `pdf`, `intake`, `places`, and wind-map's `grid_box`, barb density, export capture and
map layer code. Those are the reasons each app exists.

### The profile is the whole seam

```python
# planner
RACE = Profile(
    wind=[Provider("open_meteo", model="hrrr", resolution_km=3,
                   on_no_answer=Fallback("gfs_global", warn="hrrr_has_no_answer")),
          Provider("open_meteo", model="gfs_global", resolution_km=11)],
    current=Provider("coops_harmonic", stations=2, blend="vector"),
    tide=Provider("coops_tide", datum="MLLW"),
    waves=Provider("open_meteo_marine", purpose="display", on_all_zero="refuse"),
    windows=Windows(max_span_days=7, archive_from="1940-01-01", horizon_days=16,
                    straddle="refuse"),
    cache=Cache(sqlite="app.db", key="hour"),
)

# wind-map
MAP = Profile(
    wind=[Provider("open_meteo", model="selected", catalogue=AVAILABLE_MODELS)],
    current=Provider("open_meteo_marine", grid=True, drop_land=True),
    tide=Provider("open_meteo_marine", datum="MSL"),
    waves=Provider("open_meteo_marine", land_mask="globe_1km"),
    windows=Windows(horizon="per_model", straddle="refuse"),
    cache=Cache(sqlite="wind_map.db", key="hour", day_write=True),
)
```

The shapes are illustrative, but every field above exists in one app or the other today. The
planner's `ConditionsService` and `GET /v1/conditions` JSON stay exactly as they are: the profile is
constructed inside the planner, so the API, the PDF, the GPX and the recorded fixtures do not move.

### Sync and async

The transport is not the same shape in the two apps: wind-map is fully async (`httpx.AsyncClient`),
the planner calls `read_json` synchronously from sync FastAPI routes. The package therefore exposes
one async client and a thin sync facade over the same policy core, rather than forcing an async
rewrite of the planner's route handlers in a change that is supposed to preserve behaviour. If the
planner later moves to async routes, it deletes the facade.

### The TypeScript side

Four pure modules already exist and carry no Leaflet types:

- `windBarb.ts` — feather maths (calm circle, 5 kt half barb, 10 kt full barb, 50 kt pennant)
- `windColorScale.ts` — the gradient stops and interpolation
- `currentTiers.ts` / `waveTiers.ts` — the four-tier tables behind glyphs and legends

They move to `packages/chart-render` in wind-map and reach the planner through the mechanism the
repo already trusts: verbatim copies under `apps/web/src/vendor/chart-render/`, with repo, tag,
path and sha256 added to `tools.lock`, and a test that fails when the copy and the pin disagree.
That is deliberately the same discipline as the version badge and feedback tool, so there is one
reuse story to learn rather than two.

### What each app keeps

| Kept by wind-map | Kept by the planner |
| --- | --- |
| its routes, its grid density, its eight-model selector, its caches' file, its export capture, its Leaflet layers, its quota UX | its routes, its plan limiter, its SQLite file, its MapLibre course map, its exports, its recorded fixtures' policy, its provenance labels on screen and on paper |

---

## 5. Migration plan

Strangler, one ticket per phase, each phase ending green in both repos and reversible by a pin
rollback. Nothing is deleted before its replacement is proven equal.

| Phase | Scope | Exit criteria | Ticket |
| --- | --- | --- | --- |
| **0. Contract and parity harness** | Capture today's behaviour as fixtures: the planner's recorded responses, wind-map's cached rows, and a golden snapshot of `GET /v1/conditions` and the planner's weather bodies. Define `Profile`. | Both apps have a parity test that fails on any field, precision or warning-text change. | SCRUM-692 |
| **1. Extract transport + providers** | Move `open_meteo.py`, `upstream.py` and the Open-Meteo parsers into `packages/weather-core`; wind-map imports the package. No behaviour change. | wind-map's 42 backend test files green, quota and retry tests unchanged, tag `weather-core-v0.1.0` cut. | SCRUM-692 |
| **2. Planner adopts the package** | Replace `weather.py`'s transport, parsing and provenance with package calls behind `ConditionsService`; keep the planner's model policy in `RACE`. The 930-line module should fall to roughly 200–300 lines. | Planner's 100% coverage gate green; recorded-fixture tests byte-identical; `/v1/conditions` snapshot unchanged. | SCRUM-693 |
| **3. Caching and quota come along** | Turn on the package's SQLite cache and upstream-spend counter in the planner; health reports the upstream source and spend the way wind-map's `/api/ready` does. | A repeated plan costs no upstream call; a quota exhaustion is a named 503, not a generic 502. | SCRUM-693 |
| **4. One wave and tide implementation** | Share `land_mask.py` and the Marine wave parser; decide per app whether waves are display-only (planner) or a layer (wind-map). Name the datum difference (MSL versus MLLW) in one place. | One implementation of each product; the planner's "all-zero means land" heuristic becomes a policy warning. | SCRUM-696 |
| **5. Chart maths and the planner overlay** | Move the four pure modules, add the vendor copy and `tools.lock` entry, draw wind barbs and current chevrons on the planner's MapLibre course map behind a toggle. | wind-map unchanged on screen; planner tests cover the maths, not the canvas (jsdom has no WebGL). | SCRUM-700, SCRUM-697 |
| **6. Planner base map and nautical layers** | Reuse the base-map and overlay tables (NOAA paper chart, CHS, Seamap, NONNA, seamarks) with MapLibre layer code written once in the planner. | The course is drawn over a chart with a "not for navigation" note; no Leaflet in the planner. | SCRUM-698 |

Two pieces sit outside the phases: the GLOBE land mask in the planner's constraint check
(SCRUM-694), which can run in parallel with the extraction, and the seam documentation
(SCRUM-699) plus ADR 0003, which the repo rule requires in the same change as the package.

---

## 6. Risks and constraints

| Risk | Why it matters here | Mitigation |
| --- | --- | --- |
| **Python runtime skew** | The planner pins `requires-python = ">=3.12,<3.13"`; wind-map's image is `python:3.15-alpine` while its README still says 3.14. A package that works in one may not import in the other. | `weather-core` declares `>=3.12`, uses no 3.13+ syntax, and CI runs its tests on both interpreters. Fix the README drift as its own one-line ticket. |
| **Sync versus async transport** | wind-map is async end to end; the planner fetches synchronously from sync route handlers. | One policy core with an async client and a sync facade; the planner does not adopt async routes as part of a behaviour-preserving change. |
| **Cache-key semantics** | wind-map rounds coordinates to two decimals (~1.1 km); the planner samples exact route nodes and station positions. A cache that snaps a route node could change a leg's wind. | The profile carries the key precision: the planner keeps exact keys (and gains the day-wide write), wind-map keeps its rounding. Parity tests assert the planner's numbers are unchanged. |
| **Quota is not pooled** | Two services are two clients; Open-Meteo counts per address, and the package cannot merge budgets. | Say so in both runbooks rather than implying shared quota; the planner's own spend counter makes its half visible. |
| **Provenance and print stability** | The planner's PDF and CSV print source, mode, resolution and retrieval time; a provider change is visible on paper to a crew. | Phase 0 golden snapshots include the printed provenance; the package keeps the planner's wire names. |
| **wind-map's queued work touches the same files** | SCRUM-264 (configurable base URLs, split timeouts), SCRUM-266 (fallback to self-hosted Open-Meteo on 429/503) and SCRUM-235 (quota strategy) all edit the transport being extracted. | Sequence: land 264/266 first or fold them into the extraction; do not run them in parallel with it. |
| **Pin bumps are manual** | A provider fix needs a tag, then a pull request in each consumer. | That is the price of independent deploys; record the bump step in both runbooks and group bumps with the weekly dependency pass. |
| **Shared TS modules could drag in API types** | If the render modules take wind-map's response types, every API change breaks the planner. | The modules take plain numbers and unit enums. No `types.ts` from either app crosses the seam. |

---

## 7. Punch list, by business value

Ordered by what a sailor gets, not by what is tidy. Points are Fibonacci, sized for the repo's
ticket flow. Items 1, 2 and 7 are shared plumbing; 3–6 are user-visible.

| # | Ticket | Item | Why it is worth doing | Pts | System | Depends on |
| --- | --- | --- | --- | --- | --- | --- |
| **1** | SCRUM-692 | Extract `weather-core` (transport, providers, policy, models) and prove parity | Removes the largest duplicate the two apps have, and the one most likely to drift silently (retry, quota and parser behaviour). It is also the prerequisite for every other shared item. Business value is indirect but real: a plan and the map showing different winds is a trust failure. | **8** | wind-map | — |
| **2** | SCRUM-693 | Planner adopts the package's SQLite cache and upstream-spend accounting | A repeated plan stops costing an upstream call, plans get faster, and an exhausted quota becomes a named 503 with a reset time instead of a generic provider error. Also gives the open SCRUM-667 limit work an upstream axis it lacks. | **3** | sailboat-race-routing | 1 |
| **3** | SCRUM-694 | Wire the 1 km GLOBE land mask into the planner's constraint check | The planner today ships *no chart data*: with `CONSTRAINTS_PATH` unset it only warns that land was not checked. The mask already exists, is preloaded in 123 MB, and would let a route be refused for crossing land before the OSM/NOAA ENC adapters (SCRUM-658) land. Highest direct safety value in this list. | **3** | sailboat-race-routing | 1, or a copy of `land_mask.py` |
| **4** | SCRUM-696 | One tide and wave implementation, with the datum named | Today MSL (wind-map) and MLLW (planner) are two tide concepts, and the planner treats an all-zero wave series as land by heuristic. Sharing the parsers and naming the datum stops a chart-datum misreading and makes the planner's wave panel honest. | **3** | wind-map | 1 |
| **5** | SCRUM-697 | Share the pure chart maths and draw wind/currents on the planner's course map | Visible payoff: barbs and chevrons over the course, using four modules that are already written and tested in wind-map. Makes the route plan readable against the weather it was planned for. | **5** | sailboat-race-routing | 7, then 1 for the data |
| **6** | SCRUM-698 | Give the planner the base map and nautical layers | The course is currently drawn on a bare canvas; wind-map already has NOAA paper chart, CHS, Seamap, NONNA depths and seamarks with credits and "not for navigation" wording. A race plan over a real chart is a different product. | **5** | sailboat-race-routing | 5 |
| **7** | SCRUM-700 | Extend the shared-vendor mechanism and `tools.lock` to carry `chart-render` | Already ticketed as SCRUM-650 (version badge and feedback). Extending the lock file now means item 5 has a proven mechanism instead of a new one. | **2** | sailboat-race-routing | SCRUM-650 |
| **8** | SCRUM-699 | Document the seam: a page in each repo and ADR 0003 in the planner | The repo's documentation rule requires the record in the same change. One page says what the package owns and what it forbids; the ADR records why two repos and a pinned package beat a monorepo. | **2** | sailboat-race-routing | 1, written alongside it |

**Total 31 points.** If only one item is funded, fund #1; if two, #1 and #3.

**Suggested sequence:** 7 → 1 → 2 → 3 → 4 → 5 → 6, with 8 written alongside 1. Items 7 and 3
are independent of the package and can run in parallel with 1 by a second person.

---

## 8. Jira reconciliation

The two backlogs already collide in four places. None of these need a new ticket; they need an
ordering decision and a note on the existing ones.

| Ticket | Status | What to do with it |
| --- | --- | --- |
| wind-map SCRUM-264 — configurable Open-Meteo base URLs, split timeouts | To Do | Land before or inside SCRUM-692; it edits the transport being moved. |
| wind-map SCRUM-266 — fall back to self-hosted Open-Meteo on 429/503 | To Do | Same: it is a transport policy, so it belongs in `weather-core`, not in one app. |
| wind-map SCRUM-235 — keep the map working past Open-Meteo limits | To Do (epic) | The quota strategy spans both apps now; decide once, in the package, and let each profile choose the fallback. |
| wind-map SCRUM-224 / 246 — more models, second provider | To Do | Unaffected; the catalogue stays wind-map's, and the package only carries the type. |
| wind-map SCRUM-291 / 587 — glyph readability, GFS Wave assessment | To Do | The planner already fetches GFS Wave; item 4 decides whether that becomes a shared provider. |
| planner SCRUM-650 — shared version badge and feedback | To Do | Do it first; SCRUM-700 extends its `tools.lock` to `chart-render`. |
| planner SCRUM-658 — OSM seamarks and NOAA ENC adapters | To Do | Keep. The GLOBE mask in SCRUM-694 is a coarse interim, not a replacement. |
| planner SCRUM-667 — limit the hosted planner | To Do | Keep as is. SCRUM-693 adds the *upstream* spend axis beside it, not instead of it. |
| planner SCRUM-607 — validate the plan against past races | To Do | Benefits from the package's archive provider and cache; it is the strongest argument for keeping archive support in `weather-core`. |
| planner SCRUM-605 / 659 — validation and drawing findings | In Progress / To Do | Unaffected by the refactor; SCRUM-694 can feed 605's land finding. |

---

## 9. What I did not verify

- **No tests were run in either repository.** Both were read from source only; neither Python
  environment nor `node_modules` was installed. The structure, the module boundaries and the line
  counts are read from source, not from a green build.
- **Nothing was deployed or exercised.** No Docker, Cloud Run or GCP access in the review
  workspace; both apps' runtime behaviour is taken from their code and their documented tests.
- **Open-Meteo quota accounting is not confirmed for two services.** The package cannot merge
  budgets; whether two Cloud Run services really get separate daily allowances depends on how the
  provider counts, and that should be checked before SCRUM-693 is scoped.
- **The MapLibre overlay in SCRUM-697 is not prototyped.** The maths is pure and portable, but
  drawing it on the planner's MapLibre canvas with the course and marks is unproven — and jsdom
  cannot assert it, so a person has to look at it.
- **Jira counts are approximate for this purpose.** The open-issue counts come from the `System`
  field filter; older issues filed before that field existed are not in the counts.
