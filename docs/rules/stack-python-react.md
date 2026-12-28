<!-- GENERATED FILE. Do not edit by hand. -->
<!-- Source of truth: .rules/stack.md and .rules/prose/stack.md.
     Change a rule there, then run: python scripts/rules.py render -->

# Stack profile: python-react (FastAPI and React, one repository)

`apps/api` is a FastAPI service on Python 3.12, locked with uv. `apps/web` is React 19 with
TypeScript, built by Vite, styled with Tailwind CSS 4, and the map is MapLibre GL JS.
`compose.yaml` runs both beside a fixtures service, so the stack needs no network. The store is
SQLite through SQLAlchemy; the JSON API lives under `/v1`.

This file holds only what a change must obey. How the stack works - the evaluator, the router, the
chart shell, the run page, the local loop and their measured numbers - is
`docs/rules/stack-python-react.md`, generated from `.rules/prose/stack.md`. Read it before changing
behaviour; obey this file on every change.

Every command below runs from the repository root, and `.github/workflows/gates.yml` runs the same
strings. Change a gate in one place and change it in the other.

## Gates

1. **Build** - `npm --prefix apps/web run build` runs `tsc --noEmit` and then emits the bundle to
   `apps/web/dist`. The API has nothing to build: it is interpreted, and its container's last step
   is `uvicorn`.
2. **Test** - `uv --directory apps/api run pytest --cov=app --cov-report=term-missing
   --cov-fail-under=100` and `npm --prefix apps/web run test:coverage`
   (`vitest run --coverage`, thresholds in `apps/web/vite.config.ts`, which also collects the copied
   web suites from `apps/web/src/vendor`), plus the copied tool's own API suite,
   `uv --directory apps/api run pytest feedback`.
3. **Lint and format-check** - the API: `uv --directory apps/api run ruff check .` for lint and
   `uv --directory apps/api run ruff format --check .` for formatting, with
   `uv --directory apps/api run mypy .` in strict mode for types. The web:
   `npm --prefix apps/web run lint` (ESLint, flat config) and
   `npm --prefix apps/web run typecheck` (`tsc --noEmit`).
4. **Audit** - `uv --directory apps/api run pip-audit` and
   `npm --prefix apps/web audit --audit-level=high`. Both cover the whole tree, development
   tooling included, and both are run in CI at every pull request.

`rules check` is the required status on `develop` and `master`; `Gates` runs beside it. The images
workflow builds the API, the web bundle and the deploy target on every pull request and push.

## Coverage

One gate is declared: `backend_coverage` at 100%, the API's measured baseline on
2026-12-05. It only ratchets up, so a change that adds code adds its tests in the same change.

No frontend gate is declared: the web's measured baseline is 67% against the upstream floor of 80,
so `apps/web/vite.config.ts` holds a local threshold at 66 instead. Declare `frontend_coverage` only
in the change that lifts the number to 80, which means a real browser suite for the map.

## Tests

- Tests sit beside the code they cover: `apps/api/tests/` for the API, `src/*.test.tsx` for the web.
- Mock every external network call; a test never touches production state or a shared cache.
- `MapCanvas` needs WebGL, so it mounts only outside `MODE === "test"` and its drawing is asserted
  nowhere; a path only a browser, database or device can reach belongs in an integration suite.
- A test asserts behaviour, never that a mock was called, and selects by role, text or
  `data-testid` - never by class.

## Dependencies

- One committed lockfile per ecosystem - `apps/api/uv.lock` and `apps/web/package-lock.json` -
  installed by the lockfile, never edited by hand.
- **Every declared version is an exact pin, never a range.** Python dependencies are `==`; npm
  dependencies are a bare version, with `apps/web/.npmrc` setting `save-exact=true`. A range is a
  promise to resolve something else tomorrow. A version is raised deliberately, in the change that
  needs it, carrying the rebuilt lockfile and the audit run.
- **Images and tools are pinned the same way**: a patch tag for every base image
  (`python:3.12.16-slim`, `node:24.22.1-alpine`, `nginx:1.29.8-alpine`), and the uv binary CI
  installs (`uv==0.13.13`) is the one the API image installs.
- An advisory found by an audit is fixed or pinned, never suppressed.

## Styling

- `apps/web/src/index.css` is the one stylesheet: `@import "tailwindcss"`, the `@theme` block and the
  element defaults in `@layer base`, in that order. A component carries utilities over the token set,
  not a semantic class.
- Every colour comes from a token; a new utility class needs no ticket, a new token does.
- A test never selects by class.

## How it works

The architecture and history of this stack, kept out of the rule file on purpose: an agent reads
`.rules/stack.md` for what it must obey, a person reads this page for how the stack works and why.
It is generated from `.rules/prose/stack.md` and the machine profile, by
`python scripts/rules.py render`.

`compose.yaml` runs both apps beside a fixtures service that serves `docs/fixtures` and `fixtures/`,
so the stack needs no network. Storage is SQLite through SQLAlchemy (`2.1.10`), opened by `app/db.py` from `DATABASE_URL`. It
defaults to `sqlite:///./data/app.db` for a process run from `apps/api`; compose sets
`DATABASE_URL=sqlite:////data/app.db` so the file lands on the `api-data` volume instead of in the
container's writable layer, which a rebuild would throw away. The schema is created from the
declarative models in `app/models.py`; a migration tool arrives with the change that first needs to
alter a shipped table, not before.

The JSON API lives under `/v1`: boats and their sail inventory, polar sets, events with legs,
courses, and runs — which are created from a boat, a polar set and a course, listed, read,
deleted, exported as a document and imported back. Every route runs in one transaction, and a
payload naming a polar set or course the boat or leg does not own is refused with 409.

A course can also arrive through the SI/NOR contract (`POST /v1/legs/<leg>/courses/import`): the
document is checked strictly — an unknown version or key, a coordinate out of range, a mark more
than 120 nm from the start line, a duplicate mark name, a division naming a course the document
does not describe, or a signal course with no marks is refused with the field named. The imported
course is stored as `official`, the document verbatim beside it in `course_intakes`, and each
positioned mark keeps its quoted SI/NOR text in `mark_sources`. A mark the documents do not
position is reported as unplaced rather than guessed, because a course can be imported before the
crew has placed it. `POST /v1/courses/<id>/confirm` turns the crew's placed, named and rounded
marks into a new `verified` version, which is the only kind a plan or export will use: an
`official` course is refused with 409. The source document is never rewritten; the audit trail is
the course version history.

A second way in is the capped API path (`POST /v1/documents/extract`): `pypdf` reads the text layer
of the NOR and the SI, a sha256 over the bytes caches the answer in `extraction_cache` so a race is
paid for once, and one provider call returns the same `SiNorDocument` the paste-in path produces. The
route creates no course, so both paths meet at the importer and the confirmation gate. Two caps
refuse before the call — `EXTRACTION_MAX_RUN_TOKENS` for one document and `EXTRACTION_MONTH_TOKENS`
per UTC month, each summed from what the recorded calls cost — and each refusal names the cap and
the paste-in path that still works. The key comes from `EXTRACTION_API_KEY` alone; `/health` reports
whether it is configured and no route returns it. `docs/paid-extraction.md` carries the settings, the
cost per race and the one thing not verified: no live provider call has been made from the tests.

A polar is a grid of boatspeed by true wind angle and true wind speed. `app/polars.py` reads one
out of a CSV file or an Excel workbook (`openpyxl`, the only import outside the standard library),
with `header_row` and `twa_column` naming where the grid starts so a file with a title row or a
notes column still imports. Between points it interpolates bilinearly; past the edge it holds the
nearest value and returns `outside_range: true` rather than extrapolating, because a line that keeps
going is how a planner promises twelve knots in thirty of wind.

No table ships any more (SCRUM-960). The **generic J/120** that the estimate borrows comes from
WindRegatta's class page, imported 2026-12-05, sampled at its angular rows over 4–20 kt and 52–150°;
its 24 kt column is left out on purpose — every value in it jumps by about two knots over the 20 kt
column and its run angle steps back ten degrees, so it reads like a different run or an
extrapolation. It is never presented as measured data: a table only exists where the crew uploaded
one, and it carries the confidence and the source the upload gave it. The **parametric estimate**
borrows that shape and scales it by √(LWL / 10.8 m) with LWL = 0.90 LOA: the first version multiplied
hull speed by a hand-picked fraction per angle and came out 30–40% slow against the class polar, so it
was replaced rather than shipped slow. It is labelled `estimated` wherever it appears.

**Three class tables ship, and no table is fetched** (SCRUM-972, replacing SCRUM-943's upload-only
rule). `app/class_tables.py` holds the J/120 table and two estimated tables for the San Juan 24 and
the Olson 25; each carries its source and the confidence it was stored with (`generic` for the
J/120, `estimated` for the other two), and the two estimate rows say in the source that they are
an estimate for planning, kept as data. A fresh store seeds one generic boat per hull, each with
its hull's table, so a new crew can plan with any of the three at once. Nothing reaches the network:
the app reads no table from another site. A boat a crew adds with no table still plans nothing: the
polar panel says `The type <name> has no polar.` and names the upload below and the choice of a boat
of a type that has one, and the form is open under it.

**The boat carries the tuning values and links to its type** (SCRUM-1206). `BoatProfile` holds
`adjustment_factor` (0.5 to 1.5, default 1.00), `change_margin` (0 to below 1, default 0.02),
`sail_change_penalty_seconds` (0 to 600, default 90) and `tack_gybe_penalty_seconds` (0 to 180,
default 15). A plan or route request may override any of them; the saved plan pins the effective
values and `PLANNING_MODEL_VERSION` (SCRUM-1206, `app/planning_model.py`), and an older saved plan
reads as version 1 with adjustment 1.00 and penalties 0/0. `BoatProfile.boat_type_id` is a foreign
key to `boat_types.id`: `hull_for` reads the link, never a name match, and dimensions live on the
boat type only. `apps/api/app/upgrade.py` adds the columns and backfills the link on every boot.
The adjustment factor scales the polar once in `app/evaluate.py` and once in `app/route_course.py`
through `PolarTable.scaled`; the crew sail-change time enters the mid-leg ETA check in `SailAlong`,
and the tack/gybe time is charged by the router on each turn that crosses the wind's axis
(SCRUM-1207; planning model version 4).

**The table belongs to the hull** (SCRUM-973). A hull owns one polar set, and a boat reads its
hull's: two boats of one J/120 hold one table, so an edit to it shows on both, and the sails stay
each boat's own. `GET /v1/boats/{id}/polar-sets` answers the hull's table, and the same table is
read and uploaded on the hull at `/v1/boat-types/{id}/polar-sets`. A table uploaded from a boat
that differs from its hull's makes the boat its own hull, named `<Type> (boat name)`, so no crew's
numbers are overwritten. A boat whose hull has no table is refused by name, as before. A stored
plan keeps the table it froze.

A hull this build does not compile can be added by the crew (`app/boat_types.py`, SCRUM-951):
`POST /v1/boat-types` takes the type's name, its measurements and one table, read by the same parser
an import uses, and stores the type once with the file it came from. A boat of that type copies the
table when it is saved — labelled `generic`, with the upload and the day in its source — so the type
is a template: editing it later changes the next boat and never one already planned with.
`PUT /v1/boat-types/<id>` replaces a type's table and measurements, and the copies already made stay
as they were.

## The fixed-track evaluator

`app/evaluate.py` turns a given track into a schedule: a wind and current series in (or one vector
when nothing was fetched), sampled at each leg's start, a leg-by-leg schedule out
(`POST /v1/legs/<leg>/plans`). Each leg carries the direction the wind blew from and the set and
drift of the current it was walked on, so the JSON, the screen and the sheet show what moved that
leg rather than only the gun reading. Each leg resolves the current **along its
bearing only** — the track is given, so cross-track set has nothing steering against it — and TWA is
`|bearing − wind_from|` wrapped to 0–180. The sail comes from an ordered crossover table whose
`factor` scales the polar speed; a sail changes only when the new one beats the one in force by
`change_margin` (2%), which is the change penalty, so two rules a hundredth apart never flap. A leg
that cannot be made good is refused by name rather than given an arrival time, a leg outside the
polar's grid keeps the clamped speed and carries a warning, and a leg closer to the wind than the
table's edge says plainly that it needs a tack as drawn. The default table is a starting order, not
a fitted one. Either way the table is checked against the boat's inventory: a table the caller
writes down must name sails the boat carries — a rule naming a `Code zero` it does not own is
refused by name, listing the inventory — while the class default is filtered down to the sails
on board, so a boat without kites still plans. Names are compared, not sail types.

## The isochrone router

`app/route_engine.py`, behind the `app/routing.py` barrel, answers a different question from the evaluator: not "when would this track
arrive" but "where should the boat sail". From the start mark it holds a frontier of positions that
share one instant and, for each, tries every heading within 90° of the bearing to the finish. A
candidate moves along the vector sum of the polar's boatspeed at that heading's TWA and the current
at that place and hour, so the line bends into a fair current and out of a foul one. The first
frontier to reach the finish is the route, rebuilt through each node's parent, and every point keeps
the heading, angles and speeds that put it there.

Three promises, not details:

- **Determinism.** No wall clock and no randomness: headings are generated centre first, one node per
  coarse cell for the whole search, and a tie goes to the first generated. The same inputs give the
  same route, which is what makes a stored run reproducible.
- **The grid is the answer.** Positions collapse into cells of `cell_nm` (0.1 NM by default) and the
  search tries headings `heading_step_deg` (15°) apart; both are in the request, both are in the
  route's warnings, and a finer grid is a different answer rather than a better one. A cell keeps the
  first position to arrive, compared on arrival time rather than distance still to go, which keeps the
  frontier a wavefront instead of a filled disc; a 48 h horizon, the step horizon and the candidate
  budget are refused with their limit named, and a 20 NM leg solves in the measured seconds the
  tests hold. The step itself is sized by the speed the leg is sailed at, never by the polar's
  fastest cell alone (SCRUM-1080): a step under one cell at that speed drops every candidate it
  makes, so `route_course` lifts each leg's step with `step_for_speed`.
- **The wind is read around the boat, and the current by place.** `ProbeField` reads the wind at the
  probes around each leg — the start mark, 3 NM ahead, 3 NM at 30° either side and 6 NM dead ahead —
  and blends the nearest two by distance (SCRUM-1082); `PlaceField` samples the current by place as
  well, blending the CO-OPS prediction stations within 20 nm of each point at the bin nearest the
  boat's draft (SCRUM-958). `HeldField` is one reading everywhere and `SeriesField` samples a fetched
  forecast in time but not in place, which is what a plan with posted conditions still reads. Each
  says which it is, in `field` and in the warnings, and a probe or a station that does not answer is
  counted rather than given a vector from somewhere else.
- **The sail follows the boat's place inside a leg** (SCRUM-1082). The sail for the leg's bearing
  sets the plan and the sheet, and the search then re-chooses it at every step with the same change
  penalty, so a boat carried into better air flies the sail that air earns. A step is two minutes, so
  a leg can change sail several times, and the route reports the sails it flew in order with the
  leg's warning naming them.
- **A tack or gybe costs the boat's time** (SCRUM-1207). The router charges the boat's effective
  tack/gybe time once for each turn that crosses the wind's axis: through the bow is a tack,
  through dead downwind is a gybe, and a turn on one side of the wind is free (`app/manoeuvres.py`
  `turn_kind`). The first heading from the start mark is not a manoeuvre. The time is added to the
  arrival at the next point, including the finish, so the earliest-arrival search keeps the turn
  only while it is still earlier; a zero penalty matches the old route. A route that charged one
  carries a warning with the tack and gybe counts and the seconds added.

`POST /v1/legs/<leg>/routes` takes a confirmed course, one polar and the conditions, solves it mark
to mark — one leg per mark pair, each from the arrival of the leg before it, with a sail plan from the
crossover table and its change penalty that the search re-chooses at each heading, the main named
with the headsail or kite it flies with (SCRUM-867) — and stores the answer as a run whose `pins` carry
the grid, the path, the sail of each leg and every warning. The legs carry the plan's `WP01..WPn`
labels, so a mark is named the same way on the map and in the files. The router does not check
legality —
land, shoals, restricted areas, rounding sides and the start and finish lines are SCRUM-605's
validation route — and it does not plan: the plan walks the posted course mark to mark.

Two grids keep a candidate off water it cannot use, and both ship in the image. The GLOBE 1 km land
grid is sampled at 0.1 NM along every step (SCRUM-841), and a second 1 km grid on the same cells
holds the shallowest depth the recorded NOAA ENC `DEPARE` areas give for a cell (SCRUM-845):
`app/depth_mask.py` reads `app/data/depth_1km.bin.z`, one asset of recorded boxes — San Francisco
Bay over `-122.55, 37.75, -122.30, 37.90` and the San Juan Islands over `-123.20, 48.35, -122.55,
48.85` — built offline by `scripts/build-depth-mask.py` from the recordings beside it and pinned by
`DEPTH_SHA256`. The mask holds depths; the loader applies the boat's `draft_m` times three
(`DRAFT_FACTOR`), so one mask serves every boat. A candidate whose step enters water below that, or
a cell inside the box with no depth area, is dropped, counted and named with the point, the depth,
the draft and the source; outside the box the mask has no jurisdiction and the route says how many
samples it could not check. A boat with no draft gets no grid, and a grid that cannot be read makes
the route say water depth was not checked rather than refusing to plan; `/health` reports
`data_sources.depth`, and `DEPTH_MASK_PATH` names another recording. `GET /v1/depth` names the boxes,
and the planning modal shows a notice when a mark of the course lies outside all of them (SCRUM-880).
That notice's button records the course's box on the server (SCRUM-917): `POST /v1/depth/recordings`
and `GET /v1/depth/recordings/{id}` follow the job, and `DEPTH_OVERLAY_DIR` names the directory the
box is kept in - unset, the service takes no recording and says so in one sentence. The datum is chart datum and
not the tide, and one cell is about a kilometre, which is what the warnings and
`docs/adr/0004-depth-against-draft.md` say it does not catch.

Not verified: no route has been compared with a sailed track, which is the replay SCRUM-607 would
add, and the router is exercised on a flat polar and synthetic bands rather than on the class polar
over a real course.

## Bounds and the health keys

`app/limits.py` bounds what the service will do without a login: a per-address minute
(`PLAN_REQUESTS_PER_MINUTE`), the day's plans across every address (`PLAN_RUNS_PER_DAY`) and the
largest course one plan will take (`PLAN_MAX_MARKS`). The counts are rows in a table the limiter
creates itself, so a restart is not a fresh day, and every refusal names the setting, with the
wait to the next minute or the next UTC midnight where there is one. The minute limit is checked
on `POST /v1/legs/<leg>/plans`; the job size in `_plan_for`, which every plan and every export
passes. The chart tile route keeps its own per-address minute (`CHART_TILE_REQUESTS_PER_MINUTE`,
600) in its own table, separate so a map settling cannot spend the planning budget; a failed
upstream there is a named 502, never a blank tile read as open water. `/health` reports the build and, for each data source the settings name, whether it is
present: a recordings directory or a constraints file named in a setting and missing on disk is a
503 naming the setting, never a `200` that hides it. `docs/backup.md` is the nightly copy and its
restore; the drill is SCRUM-668.

## Exports

`app/exports.py` renders a plan as GPX 1.1 (`POST /v1/legs/<leg>/plans/gpx`) or CSV
(`POST /v1/legs/<leg>/plans.csv`). Both take the **same body as the plan itself** and re-evaluate it:
a plan has no id, so there is nothing to export by reference, and the three routes share one
validation path so the inventory check, the 404/409/422 answers and the warnings cannot drift.
`route: true` in that body solves the legs between the marks instead of walking the fixed track
(SCRUM-665), and both exports then carry the routed plan: the GPX draws each leg's solved line
instead of a chord, while the CSV's rows and the `WP01..WPn` labels stay the same. A
saved plan is a later decision (SCRUM-630 owns the screen); these renderers will not need changing
when it arrives.

Waypoint labels `WP01..WPn` are generated once, zero-padded to at least two digits, and appear in the
plan JSON, the GPX `wpt` names and the CSV. The CSV carries `time, waypoint, mark, event, sail,
conditions, outside_range`; the start row leaves `outside_range` empty rather than writing `false`,
because a start is not measured against the polar. The GPX is validated in the tests against the
official GPX 1.1 schema vendored at `apps/api/tests/schemas/gpx.xsd` (topografix, retrieved
2026-12-05, sha256 recorded beside it), with `xmlschema` pinned as a development dependency. A
flagged leg appears in the CSV's column and in the GPX track description, never dropped.

## The printed plan

`app/pdf.py` renders the same plan as a PDF (`POST /v1/legs/<leg>/plans.pdf`, one body, one
evaluation): page 1 is the cockpit sheet — waypoint sequence and sail changes only, black on white,
type shrinking from 15 pt for six marks to 8.5 pt at fourteen so it stays on one side of A4, and
continuing overleaf with every mark rather than dropping one if the course is longer. Pages 2+ carry
the summary, the conditions with their provenance — headed "Conditions at the start" and labelled
as the gun reading when the plan sampled a series at each leg, so one vector is never read as the
whole plan's weather — the waypoint table with rounding instructions, the segment sail plan with each leg's sampled wind direction, current, TWS and TWA, the warnings,
the assumptions and a source-and-time block.

**The margin printed is the one the request used**, taken from `change_margin` rather than the
default, because a schedule that suppressed a sail change at 7.5 % looks identical to one planned at
2 % unless the sheet says which. A flagged leg is marked in its row and spelled out below the
table on the full pages. `reportlab` is pinned, `pypdf` is the pinned dev dependency that reads the
rendered pages back in the tests, and the mypy override for `reportlab.*` carries its reason in
`pyproject.toml` (the package ships no types; the tests assert the output instead).

**The GPX carries the conservative shape**: names match `[A-Za-z0-9_]{1,8}`, and a course longer than
`MAX_GPX_WAYPOINTS` (100) is refused with a 422 naming the limit and the count, never trimmed. The
chartplotter is not chosen yet, so no device profile is invented and the limit lives in one constant;
the readable mark names travel in the PDF.

## Route constraints and validation

`app/constraints.py` answers four questions about a list of positions, and no fifth: does a segment
cross a polygon, was a mark left on the side the documents name, did the route cross the start line
toward the course and the finish line away from it. `POST /v1/legs/<leg>/validation` runs it over a
supplied route (`app/validation_api.py`), refusing an unconfirmed course with 409 like planning and
exporting do.

**Chart data ships with the image (SCRUM-658).** `app/chart_data.py` turns two recordings under
`apps/api/app/data/chart/` into the same obstacle set the check takes: an OpenStreetMap extract
(ODbL) where a closed `natural=coastline` or `place=island|islet` way is land and a
`seamark:type=rock|shoal` or `natural=shoal|rock|reef` way is a shoal, and a recorded NOAA ENC
response (public domain) where a depth area charted shallower than `SHALLOW_DEPTH_M` (5 m) is a
shoal and a restricted area is `restricted`. The NOAA file's metadata names its service, licence,
retrieval day and every cell with its edition and compilation scale, and the answer's
`checked_against.source` repeats them, so a finding can name the chart it came from. `CHART_DIR`
points at another recording, and `/health` names `chart` `ready` or `missing`. A recording that is
there and cannot be parsed is a 503 naming the file — never an empty set, because an empty set reads
as clear water. A feature keeps its holes and its second parts (SCRUM-956): the first ring is the
area, every other ring is water cut out of it, and a `MultiPolygon` becomes one obstacle per part,
named `part 1`, `part 2`. A ring too short to enclose an area, one that crosses itself, or a hole
that reaches outside its own ring is refused by name. Five recordings ship (SCRUM-957): the San
Francisco one, and one for the raced water of Deception and Wasp Passages, recorded 2026-12-10 with
`app/chart_recording.py` (`scripts/record-chart.py`), which
pages the two layers, names each cell from the ENC product catalogue and writes one compact line. The
whole set loads in under a second, and a chart with a family of rings pays for a sweep over its edges
rather than every pair of them. `app/data/chart/README.md` carries the boxes, the queries, the cell
editions and what was left out.

**The operator's file stays, beside the chart data.** `CONSTRAINTS_PATH` names one JSON document —
`{"source", "retrieved_at", "obstacles": [{"name", "kind", "ring"}]}`, each point
`[latitude, longitude]`, each kind `land`, `shoal` or `restricted`. A file that does not match that
shape is refused by field, and a deployment that sets it adds its polygons to the recorded ones
rather than replacing them. The synthetic set in `apps/api/tests/fixtures/obstacles.json` is
labelled as invented and is the only polygon file that is not a chart. With neither the setting nor
a recording the check still answers about the marks and the lines, and warns that shoals and
restricted areas were not read; it never reports clear water it did not look at.

**Land is checked anyway, coarsely, from a grid that ships.** `app/land_mask.py` reads the
NOAA/NCEI GLOBE v1.0 land/sea grid copied from wind-map at `apps/api/app/data/land_mask_1km.bin.z`:
one bit per 0.008333° cell, about 1 km, committed with its checksum as the pin and carried into the
image by the same `COPY app` every other module rides in (SCRUM-694). Each leg is sampled every
`LAND_SAMPLE_NM` (0.1 NM) and a run of at least `LAND_MIN_SAMPLES` land samples with water on both
sides is a `crosses_land` blocking finding at its position; one sample is a corner clip and is not
reported, and a route that begins or ends in a cell the grid calls land is left to the polygons,
because a finish mark on the shoreline sits in one. A grid that cannot be read answers nothing and
the response falls back to the `land_not_checked` warning with `checked_against: null`; `/health`
names it `ready` or `missing`, and `LAND_MASK_PATH` points at another grid. **One kilometre is a
coarse interim**: a rock, a breakwater or a drying shoal is smaller than a cell and a cell touching
the shore is land, so a route brushing a coastline can be flagged, which is why every finding names
this grid rather than just "land" and why the chart extracts are a second, finer source beside it.

**Findings, not a verdict.** Each finding carries `level` (`blocking` or `warning`), a code, a
message and the position on the chart it is about, so a screen can mark the place rather than print
a paragraph: `crosses_land`, `crosses_shoal`, `enters_restricted_area`, `mark_not_rounded`,
`line_not_crossed`, `line_already_passed`, `line_crossed_backwards`, `line_without_course`, and the
warnings `rounding_side_mismatch`, `shoals_not_checked` and
`land_not_checked`. A mark is
rounded when the route passes within `ROUNDING_RADIUS_NM` (0.05 NM, about 90 m) of it and on the
named side, computed as the sign of the cross product of the nearest segment and the mark.

**The geometry is a local Mercator, and every obstacle carries its box.** Points are projected to
nautical miles east and north of a chosen centre, with the scale fixed at that centre, so a course
drawn as a rhumb line stays straight and a nautical mile there is one; each test projects around
its own feature, and the error away from the centre grows with the square of the distance. A segment
that cannot meet a polygon's bounding box is not tested against its ring, which is what makes a
coastline of thousands of edges affordable. A ring that spans the antimeridian or crosses itself is
refused by name when the polygon is built: testing it anyway would invent an inside. The response
carries locations but **the screen does not yet draw them** — the map side of "flagged on the map"
is SCRUM-659.

**Nothing invalid reaches the plotter.** `xmlschema` moved from the development group to a runtime
dependency at the same pin (4.3.2), the GPX 1.1 schema is shipped at `app/gpx/gpx.xsd` with its
provenance and checksum beside it, and `app/gpxcheck.py` validates both GPX documents before they
are returned — a document that breaks the schema is a 422 naming the schema's own reason. The two
files are now distinct: `/plans/gpx` on a leg is the official course and `/routes/gpx` is the
route through the solved points, and each says in its track description which one it is.

## Conditions

`apps/api/app/weather_sources.py`, re-exported by the `weather.py` barrel, is the only place that talks to a weather service.
`GET /v1/conditions`
asks Open-Meteo for hourly wind — HRRR at 3 km first, GFS at 0.11° when HRRR has no answer, and the
switch is a warning rather than a silent fallback — and NOAA CO-OPS for harmonic current predictions
(the two nearest stations within 20 nm, blended as vectors) and the tide at Friday Harbor above
MLLW. Waves come from the 0.25° GFS Wave grid and are shown for reference only.

Three rules shape the code:

- **A series is a `Provenance` plus samples.** `source`, `mode`, `detail`, `resolution_km` and
  `retrieved_at` travel with every number; `age_hours` is computed when the body is built. The modes
  are `forecast`, `archived` and `prediction` — there is no `measured`, because none of these
  sources measures anything, and an archived model hour is a reconstruction, not an observation.
- **Windows are refused, not approximated.** At most 7 days; the archive starts 2018-01-01; the
  horizon is 16 days. A window that straddles now is answered in two halves — the archive up to the
  moment, the forecast after it, joined hour by hour — because a plan starts now and refusing it was
  a refusal a crew could not act on (SCRUM-924). Every other refusal names the rule it broke.
- **The recording is a source, not a mock.** `CONDITIONS_RECORDINGS` points `RecordedSource` at
  `fixtures/weather`, which answers only the weekend it covers (7–8 November 2026 at 48.53, −122.95)
  and refuses anything else naming what it does cover. It implements the same `Source` protocol as
  `LiveSource`, and the tests read it through the same parser, so the fixture cannot drift from the
  live shape. `docker compose` mounts it and sets the variable; unset, the API goes to the network.

Waves are the one series the plan never sees. The 0.25° cell over the San Juans answers 0.0 m at
every hour, which means land, not calm water; `parse_waves` refuses an all-zero series and the body
carries `waves: null` with a warning. Printing that zero would be a claim no model made.

`PlanIn.conditions_source` is the bridge to the sheet: when the run page fetched the series it sends
the provenance along, the plan stores it, and the PDF prints the source, mode, resolution and
retrieval time instead of the "entered by hand" sentence. `PlanIn.conditions_series` carries the
fetched wind and current hours themselves, and `app/evaluate.py` samples both at each leg's start
rather than holding one reading from the gun: a forecast that builds or backs between marks shows up
in the schedule. A leg that starts outside the posted hours is flagged on its row, because the
nearest hour is then held rather than interpolated. Edit one of the numbers and the page drops both
the provenance and the series, because the vector is no longer the one that was fetched.

The tide and the model waves are displayed, never planned with. `ConditionsPanel` on the run page
shows the tide series at Friday Harbor above MLLW and the wave series with the reference-only
warning — or the warning that says why there is no wave series at all — each with its source, mode,
resolution and age. The plan receives only wind and current: a tide height is not a steering input,
and a 0.25° wave cell is not a sea state.

## The chart shell

The page is one full-bleed MapLibre chart with the chrome floating over it (SCRUM-707): a top bar
carrying the brand, a location search, the weather overlay control, the model selector and the
chart's own base and overlays; a time bar of forecast steps along the bottom, with the build beside
it; and a right-hand drawer holding the results — the schedule, its warnings and the exports.

**The chart carries its own map controls** (SCRUM-735). A zoom group in wind-map's shape — `+`, the
live level and `−` — sits on the chart's right edge above the credit, and a compass appears above it
once the chart has been turned; pressing it returns the camera to north-up and flat in one move.
wind-map's top-right corner is this page's conditions readout, so the group takes the same edge lower
down instead of covering it. The level and the two ends are read from the map's camera, so the mouse
wheel, trackpad scroll and pinch move the same numbers the buttons do.

**The chart is the landing page.** Both surfaces start closed: the crew lands on the map with its
wind, current and waves, and chooses from there — **Plan Setup** opens the modal where a plan is
set up, and the **Plan Results** glyph opens the results drawer and closes it again, its `aria-expanded`
saying the state it holds so the way back is visible (SCRUM-1035); the drawer's own × says it hides the
schedule and keeps the plan (SCRUM-873). Both are `inert` while closed, so a keyboard cannot
reach a surface nobody can see, and each has its own close control. The two are never open together.

**The top bar mirrors wind-map's** (SCRUM-709): the weather layers are one overlay control, not a
Wind/Currents pair. `weatherLayer.ts` holds the three layers, the choice kept in `localStorage` under
`sailboat-race-routing.weather-overlay`, and the words that say what the chart draws already — one
line, read from `aria-describedby` and shown as a tooltip, naming no ticket key. The control is the
page's only weather-layer switch. The way into feedback is wind-map's mark — a message square with
lines, one inline SVG beside the gear, so the bar needs no image file or icon font (SCRUM-948). The
button's name is `Feedback` and its title says the report carries this build; the glyph is
`aria-hidden`, so a screen reader reads the name and never the shape. The feedback button sits
beside the gear and, like the gear, is pinned above the **Plan Setup** modal while it is open, so
the modal's backdrop does not swallow the press (SCRUM-1242).

**The top bar's controls share one style** (SCRUM-1270). The right-hand row holds, in order, **Plan
Setup**, **Plan Results**, **Feedback** and **Settings**, all 32 px high with the same border and
radius. **Plan Setup** is one button with the words, a vertical divider and a clipboard icon
(`PlanSetupIcon`); **Plan Results** carries a sailboat beside three rising solid bars
(`ResultsIcon`), with no wave; **Feedback** keeps its message square and **Settings** its gear. Each
icon is an inline SVG beside `FeedbackIcon` and `GearIcon` in `FeedbackPanes.tsx`, 18 px on a 24
viewBox, stroke 1.6, `currentColor`, and `aria-hidden`, so a screen reader reads the button's name
and never the shape. Every button has a title that names what it opens: Plan Setup the race, course,
boat, polar and start; Plan Results the plan, the schedule and the saved plans; Feedback the report
with this build; Settings units, bearings and display choices.

**The place search looks any place up; the model selector is still a placeholder.** The search
(`PlaceSearch.tsx`, over the helpers in `places.ts`) asks `GET /v1/place-lookup` as the crew types —
250 ms after the last keystroke, and only from two letters — and each result reads its name, then the
region and country that tell two places of the same name apart. Arrow keys move, Enter picks, Escape
closes the list and leaves the words in the field. A pick flies the chart to the place at the level
already on screen and drops a pill naming it, which outranks the check list's own focus (SCRUM-737,
SCRUM-986). The bar keeps no library:
nothing is saved, and the saved places remain what a course captured (SCRUM-954). The route asks
OpenStreetMap's Nominatim from the server (`app/geocode.py`), because that source needs no key and
no account; its policy's one request a second and identifying `User-Agent` are held there, a repeat
is kept for ten minutes, and the list attributes the names under the ODbL. A failure says the
lookup failed, never a list that would read as no such place. The names are OpenStreetMap's, not
this repository's: a chart box such as `cattle-pass` has no place behind it, while the headland it
holds is `Cattle Point` (SCRUM-984). The model selector renders disabled and names
SCRUM-842. The forecast steps are live (SCRUM-738): each one names its hour in the bar and
asks the readout for that hour.

**A missing value says what it is waiting for** (SCRUM-952). The readout and the depth notice read
their copy from `missingData.ts`: `Required data not currently available. Retrieving data should
take approximately …`, with the measured median where the repository holds one (the depth box
measured 97 s, so two minutes) and a minute where it does not. The control names the source it asks
again for — **Retry the wind** — and, while it runs, one live region says what it is doing and the
wait. A refusal keeps the API's own sentence and adds the next step, so a reader is never left with
a reason that reads like a ticket number.

**The chart can open on the crew** (SCRUM-739). `geolocation.ts` asks the browser for a fix once,
when the page opens with no course, and `CrewLocation.tsx` puts **Locate me** at the chart's lower
left for a later press; a course still sets the first view, and the ask has an eight-second
deadline. A refusal, a missing position or a timeout earns a notice that names the reason and says
the chart opens on Puget Sound; **Got it** dismisses it and
`sailboat-race-routing.crew-location-dismissed` keeps the prompt from coming back. A browser with
no geolocation API is not asked, and no position is stored or sent.
The legend under the glyphs is the chart's own key (SCRUM-697), drawn only while the glyphs are. A phone gets one notice instead of the planner: a viewport under 768 px
(`viewport.ts`) reads "This app does not support a phone. Please use a tablet or laptop", and no
phone layout is built for the page. The chrome is dark. SCRUM-706 landed the redrawn shell: the modal holds the
setup and the drawer the results, so the drawer is no longer temporary — what it carries is the
schedule, its warnings and the three exports.

**The chart marks the plan's sail changes** (SCRUM-840). A chip at each change, drawn where the leg
starts and naming the sail and the minutes from the plan's start, in the print chip's own shape
(`sailMarkers.ts`); **Sail changes** is a tick box beside **Weather glyphs**, on by default and
offered only while the plan names a change, and both go when the plan is cleared.

**The chart marks the plan's tacks and gybes** (SCRUM-1124). Each point of a routed leg keeps the
heading steered and the true wind angle it was sailed at, and `app/manoeuvres.py` finds every turn
that crosses the wind's axis: through the bow is a tack, through dead downwind is a gybe, and a turn
on one side of the wind is neither (the same rule the router penalty charges, SCRUM-1207). Each
leg carries
its marks, and the chart draws a square `T` badge for a tack and a round `G` badge for a gybe at
the point the turn arrives at (`manoeuvres.ts`). The drawer's **Tacks and gybes on the track** key
shows the two counts beside the schedule; a walked leg is a straight chord with no points and no
marks, and a plan saved before the reading existed carries none.

**The chart reads the conditions without a plan** (SCRUM-738). `ChartReadout` floats over the chart
with the wind, the current, the waves and the tide for the place and hour on screen — the start mark
once a course is drawn, the chart's centre while none is — each with its source, mode and age, and
the API's own sentence when the waves are missing. The wind row carries a barb and the current row
a chevron, so both read at a glance as well as in words; the direction itself follows the settings'
**Bearings** choice — whole degrees, the nearest of sixteen compass points, or the glyph with its
spoken direction beside it for a screen reader (`bearings.ts`, SCRUM-874). The schedule on screen
and on paper reads wind and current with the same rule and names the chosen format in its column
headings (SCRUM-1272). `chartConditions.ts` owns the step's hour (the
clock rounded down, plus the step) and picks the report's nearest sample; the body is
`/v1/conditions`, the same endpoint the planning modal fetches, and nothing here feeds the plan.
A refusal is printed where the values would be, with **Try again**.

**The course is drawn on a nautical chart** (SCRUM-698). `chartSources.ts` is wind-map's layer
tables rewritten for MapLibre: one row per service — NOAA's paper chart, its CHS counterpart, the
Open Waters Seamap vector style, a chart-less water row — plus the CHS NONNA depth shading and the
OpenSeaMap seamarks. A row carries what to request, its credit and where its coverage ends; a row
that cannot be drawn says why instead of disappearing. CHS answers only a latitude-longitude box, so
the planner fetches it at `GET /v1/chart/tiles/<source>/<z>/<x>/<y>.png` (`app/charts.py`: the table
and the tile arithmetic; `app/chart_api.py`: the route), from a host the table fixes, as an `xyz`
row, with a day's `Cache-Control`. `chartStyle()` builds the style the map is given
— water, the base, then the overlays in table order — so a second chart is a row, not a component.
A coastal race opens on the paper chart with the seamarks over it, the **Chart** picker and its
overlay checkboxes switch the rest, and the credit bar names every source once, ending in "Not for
navigation". The map's drawing is checked by a person in a browser; the table, the tile requests and
the credits are tested as data.

## The run page

`apps/web` has no router: one page, `RunPage`, owns the single request body a plan is made from. The
schedule on screen and the GPX and CSV downloads all post that body, so a file cannot describe a
different course from the table above it. The course is drawn mark by mark on the MapLibre canvas
(click to add, drag to move, coordinates editable as numbers); every edit re-indexes `WP01..WPn` in
`waypoints.ts`, under the same padding rule the server uses, and a plan posts a new `verified`
course rather than mutating one — the audit trail is the version history.

The top bar's settings gear opens one dialog of display choices, kept in `localStorage` rather
than on the server. It closes from inside itself too: **Done** at its foot and **×** in its corner,
beside Escape and a click on the backdrop (SCRUM-679). Its settings are the units group (`settings.ts`, SCRUM-708): lengths, speeds,
distances and depths are read in one system, so a crew that reads a hull in feet reads the numbers
beside it in the units that go with it. The **Bearings** group beside it (SCRUM-874) sets how a wind
or current direction reads — whole degrees, the nearest of sixteen compass points, or a barb — in the
chart readout and in the schedule on screen and on paper (SCRUM-1272), and a stored record from
before that choice opens in degrees. The nautical preset — metres, knots, nautical miles — is
the default and is today's rendering exactly; metric reads metres, km/h and kilometres; imperial
reads hulls and depths in feet and keeps knots and nautical miles, because a boat's lengths go with
those rather than with the speed on a road sign. Every number the page prints is formatted by
`units.ts`, the one conversion module, so no component converts on its own and one screen cannot
print the same speed two ways.

The API keeps its own units whatever is chosen — lengths in metres, speeds in knots, distances in
nautical miles — and only the display converts: a plan posts the same request body in either
preset. What you *type* stays in API units too: the boat form's lengths convert to metres on
submit, and the wind, current and TWS fields are knots and say `kn`. A preference stored before
this change (`{units: "imperial"}`) opens as feet and knots through the storage migration rather
than resetting to metres.

Nothing is open when the page loads: the chart greets the crew, and setting a plan up is a deliberate
step into the **Plan Setup** modal (SCRUM-706), opened from the top bar: the course, the boat,
the polar, and the conditions the plan is posted with. Escape closes the
topmost dialog — the gear and the feedback button open over the modal without dismissing it — and
the focus goes back to the control that opened it. The confirmation gate is unchanged: nothing is routable before a
confirmed course, and an edit after the confirmation disables planning again. The schedule, the
per-leg warnings and the GPX, CSV and PDF exports live in the results drawer, which **Plan** opens
as it closes the modal; the modal and the drawer are never open together. One body still feeds both
surfaces and all three files: the page owns it, and the exports post what produced the table.

The route the crew drew is checked before it leaves the page: `POST /v1/legs/<leg>/validation`
takes the stored course's id and the marks on screen and answers with findings, each at the position
it is about (SCRUM-659). The `Route check` panel lists every blocking finding before every warning,
with the API's code and words, and a row flies the chart to its marker. The marks whose rounding
side is not recorded are one row, not one each, with the API's sentence for each behind a press,
and the marks that do carry a side are a single sentence naming them (SCRUM-965). The drawn line is
repainted
where the findings are — red for a blocked stretch, amber for a warned one — and a blocking finding
wins a stretch that carries both. The check is a press, not a background request, because the API
needs a confirmed course to name; an edit clears the id and the findings with it. A report whose
`checked_against` is null does not read as clear: the panel prints the API's own sentence about land
that was not checked. The order, colours, verdicts and segment mapping are pure and tested
(`validation.ts`); the markers, the painted line and the flight are the browser's check
(`docs/manual-checks.md`).

**The check is also a pre-flight over the data the plan will read** (SCRUM-944). `app/gaps.py` walks
every leg at a quarter mile and asks the depth recording whether it covers the point; the first
uncovered point of a leg becomes a `depth_gap` warning at that place, so the marker sits on the hole
and the row names the leg. A gap is never blocking: the owner's rule is that the planner says where
it has no data and plans through it, and the crew decides whether to move a waypoint. The panel
prints the gaps as one live region — `The plan had insufficient data in WP03 along the course.`
— and names the sources the page itself knows are missing for the tested hour (wind and current
series) under it. The line clears with the course, because the panel goes with it.

The boat is chosen from the saved boats, and a fresh store starts with three generic boats,
`J/120 - Generic`, `San Juan 24 - Generic` and `Olson 25 - Generic`, each with its hull's class
table (`app/seed.py`, SCRUM-947, SCRUM-972), with the J/120 first (`boats.ts`);
**Add boat** opens the form beside the list, and choosing another boat starts a fresh polar set and
a fresh plan, because a schedule belongs to the boat it was made for. The boat's polar sets are rows in the polar
panel, one per set with its name, its confidence and its source (`PolarView.tsx`, SCRUM-674); a row
selects the set the chart and the plan read, **Add polar** opens the import form and **Cancel**
closes it, and a boat with no set starts with the form open. A boat reads as its hull and then its
name — `J/120 - Margaret II` (`boats.ts`) — and the class boat leads the list by its hull, not by
its name; the form's Class list offers the same three hulls and then every hull a crew added, and it
seeds the chosen one's dimensions, and a boat stored before the column existed reads as the class
boat, because `app/upgrade.py` adds the column with that default when the API starts. **Add a type**
beside the boat row opens a small form (`AddBoatType.tsx`, SCRUM-951): the type's name, its
measurements and its table, read as **Import polar** reads one. The type joins the Class list and
the form starts on it, and a boat of it is saved with a copy of the table.

The boat card carries no link to an outside source (SCRUM-1213): its row holds the boat field and
**Import polar**, and polar data arrives only by upload or from the class tables the build ships.

A small **i** beside the panel's heading opens the source note (SCRUM-942, reworded by SCRUM-1213):
polar data comes from a table the crew uploads — a shared file, a class table, or an estimate — and
the app reads no table from another site. It is a button with `aria-expanded`, so the note is read
as a note, and it links nowhere and fetches nothing.

The SI/NOR pane (`IntakePanel`) is the other way a course arrives: the
prompt and the JSON a chat returned are pasted in, every mark is listed beside the SI/NOR sentence
that named it, and a mark the document left blank reads "not placed" until the crew types a chart
position and a rounding side. Nothing is routable before **Confirm course**, and the server refuses
an `official` course with 409 regardless. The pane is not rendered in the planning modal since
SCRUM-892, which removed it while SI/NOR parsing is deferred; its module and tests stay. The pane
repeats the checks the import returned; the seamark and chart cross-check is still missing its
source, as the SI/NOR contract says.

A name the documents never locate becomes a coordinate through the place library. `POST /v1/places`
stores one captured position — name, a short ASCII code for the GPX waypoint, latitude and
longitude, kind, method, zoom, the precision that implies, who captured it and its aliases — and
`GET /v1/places` searches it by venue, name, code or alias; a venue scopes the list, and without one
the search is global, so a mark a previous race placed is offered for the next one. A position is
typed as the chart prints it (`47 24.0 N 122 30.0 W`, or `47.4, -122.5` with a sign) and parsed by
`app/coordinates.py`, which refuses a pair with neither a hemisphere letter nor a sign instead of
guessing at the order, and refuses a swapped pair, an out-of-range value and a minute or second of
60 or more. The stored place reads back in both notations from the one pair. **Place on the map**
arms the map so the next click fills the selected mark's row rather than appending a waypoint;
correcting a saved place changes the library and drops it back to `captured`, while moving a mark
changes only that course and records `override` beside the place it came from (`mark_places`).

The confirmation gate covers placement too: `POST /v1/courses/<id>/confirm` takes the placed marks
and an `unplaceable: [{name, reason}]` list, compares them with the marks the stored document names,
and refuses with 422 naming any documented mark that is in neither. A mark is therefore placed or
written down with a reason, never silently dropped, and a course with one unplaced mark cannot be
confirmed or routed. A mark captured this way is labelled `captured`, with its precision in metres
or "precision unknown"; a capture below zoom 12 is flagged for review, and nothing captured here is
presented as document-supplied.

Two labels are not decoration. Every number derived from hand-entered wind and current carries
"illustrative", and the polar's `generic`/`estimated` confidence travels from the polar panel onto
the schedule, because an estimate is not a measurement. When conditions were fetched, the
banner names the source and the schedule says the wind and current were sampled at each leg's
start; the tide-and-waves panel beside the form shows what was fetched but not planned with, and a
fetch that fails says why under the buttons that asked for it rather than only in the banner at the
top of the modal (SCRUM-844). The
sail-change margin is entered as a percentage and sent as a fraction; each leg's own `warnings`
render directly beneath that leg, while `PlanOut.warnings` keeps the whole list, including the
course-level one.

What is testable lives in pure modules and is tested: the waypoint operations, the percent-to-fraction
margin, the time formatting and the schedule's rendering.

## Styling

`apps/web` is styled with **Tailwind CSS 4.3.5** through `@tailwindcss/postcss` 4.3.5 and `postcss`
8.5.33 — the exact pins wind-map's `frontend/` carries — wired by `apps/web/postcss.config.js` alone.
v4 lives in its own PostCSS plugin and prefixes the CSS itself, so there is no autoprefixer and no
`tailwind.config.js`: the theme is CSS. `apps/web/src/index.css` is the one stylesheet, and it holds
only three things, in this order: `@import "tailwindcss"`, the `@theme` block, and the element
defaults in `@layer base`.

Every colour in the JSX comes from a token, and a token is the only place its colour is written
down: `ink`, `muted`, `sea`, `panel`, `accent`, `hairline`, `chart`, `chart-fixed`, `chart-drawer`,
`chart-list`, `scrim`, `good`, the four `alert-*` and `warn-*` pairs, `leg-flagged`, plus wind-map's
`dark-900` to `dark-600` ramp, which both apps share as the neutral scale. The planner is dark-only
(`color-scheme: dark`), so no `dark:` variant is introduced: the tokens are the theme. **A new
utility class needs no ticket; a new token does** — a token is a colour decision the two apps will
both read, and it costs a review.

A component carries utilities, not a semantic class. The 1059-line stylesheet that shipped with the
chart shell named `.course-panel`, `.schedule-banner` and eighty others that only this repository
knew, so none of the screen could be copied to the other app; the same screen is now utilities over
the token set, and a later screen change adds classes instead of a rule. What utilities genuinely
cannot express — a MapLibre-internal selector, a scrollbar, a keyframe, a rule that needs a
descendant — belongs at the end of `index.css` in `@layer components` with a one-line reason, and
nothing needs one today. Utilities sit in a later cascade layer than that one, so a utility always
overrides a rule left there rather than losing to it silently.

Two consequences for the tests. A test selects by role, text or `data-testid`, never by class: a
class is a list of utilities now, and asserting on one would pin the styling instead of the
behaviour. And because Tailwind's preflight changes the element defaults the old stylesheet relied
on — headings inherit their size and weight, list markers are stripped, a border without a colour is
`currentColor` — a ported heading carries its own size and `font-bold`, a bulleted list carries
`list-disc` with its padding, and a border always names `border-hairline` or another token.

Every command below is written to run from the repository root, and
`.github/workflows/gates.yml` runs that same string. Change a gate in one place and change it in
the other; a gate CI runs in a different form than this page describes is the bug this profile
exists to prevent.

## The local loop

`./dev` is the entry point: `./dev api` and `./dev web` run on the host with reload, `./dev up` runs
the same two in containers with the source mounted, and `./dev stack` builds and runs the
production-shaped stack. `./dev data` lists, checks and loads the test data in `fixtures/data`, and a
load stops when the set is already on the stack (SCRUM-1073; `docs/test-data.md`). `./dev deploy` builds this commit and deploys it to the development Cloud
Run service, taking the stamp from the checkout and refusing a tree whose tracked files differ from
it, so a deploy cannot name a commit it is not building (SCRUM-774); `compose.dev.yaml` is loaded by name, never as `compose.override.yaml`, so
neither `docker compose up` nor the CI smoke test changes because of it. The Vite dev server drops
the `/api` prefix the way nginx does, so `/api/v1/boats` on 5173 reaches `/v1/boats` on 8000; a
proxy without that rewrite answers every page request with a 404. Both web dev servers reinstall
before they start when `apps/web/package.json` or `package-lock.json` has changed since the last
install, stamped at `apps/web/node_modules/.install-stamp`: a tree installed before a dependency
change is otherwise reused, and Vite reports that as a missing PostCSS plugin rather than as a stale
install (SCRUM-711). A tree that keeps its stamp but has lost `@tailwindcss/postcss` is reinstalled
too, because a pruned install keeps the stamp a complete one wrote, and the same message came back
with the guard claiming the tree was current (SCRUM-831). `./dev up` also checks 5173 and 8000 before
it starts and names the process holding either port: a host `./dev web` left running answers on the
container's port from its own tree, so the page that loads is not the one the container built, and
compose's `port is already allocated` is the only sign of it (SCRUM-831). `./dev down` stops both
file sets, because the dev overlay's web is `web-dev`: a down that loaded `compose.yaml` alone left
that container running, held the network and the port, and the next `./dev up` stopped at the guard
(SCRUM-900). Because the page is the checkout, a merge reaches it only after a pull and a restart, and
the footer is the only sign of which build is on screen: `./dev reset` does both and compares the
running API's `/health` answer with `HEAD`, so a round cannot run on a page older than the branch it
names (SCRUM-923). The API creates the folder its
SQLite URL names (`./data/app.db`): SQLite creates the file and not the directory, so a fresh
checkout runs `./dev api` without a folder made by hand. Only the stack loop bakes the source into
an image, which is why it is the slow one. Every compose stack mounts the checkout read-only at
`/repo` (`APP_REPO_ROOT`), so its API names the commit it is serving when asked; the image has no
repository and carries the stamp it was built with. Every loop exports that
stamp from `scripts/stamp.py --sha`, the one command line over `app/version.py`, so `./dev api` and
`./dev web` name the merge they serve too, and a container that mounts the repository without a git
CLI reads `.git/HEAD` and its ref instead of answering `unknown` (SCRUM-713). An image built
without `--substitutions=_SHA=…` is the one way to get
`v0.0.0-unknown`; the page draws that in the warning colour and says why on hover, because a stamp
that cannot name its commit must not look like one that can. `-dirty` covers tracked changes only, so
an untracked scratch folder does not mark a build that matches its commit as edited (SCRUM-714).

`./dev verify` runs the gates below with the same command strings this page and
`.github/workflows/gates.yml` carry, so a green run locally is the check to make before a
push. It runs every gate even when one fails and names them all at the end; the audits and
the image builds need the network and stay in CI.

## The vendored tools

`feedback` is copied from [`amesclar/repo-tools`](https://github.com/amesclar/repo-tools) at its tag
`feedback-v0.2.6`, the whole directory and unmodified. `apps/api/feedback/` holds the FastAPI router,
which `app/main.py` mounts with `build_router()` at the tool's own `/api/feedback` prefix — the path its
dialog posts to — so it is mounted once, outside the set the bundle registers under `/api`, and nginx and
the Vite dev proxy pass that one path through untrimmed where every other `/api/...` request is trimmed.
Unconfigured it answers `503`, and `GET` names the variables a deployment is missing: the four required
ones are `JIRA_BASE_URL`, `JIRA_EMAIL`, `JIRA_API_TOKEN` and `JIRA_FEEDBACK_PROJECT`, and the optional ones
(the labels, the hourly caps, the attachment sizes, `JIRA_TIMEOUT_SECONDS`, `TRUSTED_PROXY_HOPS`) are
documented in `apps/api/feedback/README.md`, which travels with the copy.

The copy is a pin, not a convenience. `tools.lock` groups every copied file by the repository and tag
it came from: each group names its `repo` and `tag`, and each row gives the file's `dest` here, its
`path` in that repository and the sha256 of the bytes. `python3 scripts/tools.py check` — the
`tools pin` job — refetches each tagged file and fails when the copy differs. A fix belongs upstream
with a new tag and a bump pull request that refreshes the hash; patching the copy is the failure this
replaces, and hash drift is what makes it visible. Adding the next vendored module is a row in the lock
rather than a change to the script, and a set from a second repository is its own group: the
`chart-render` group names `amesclar/wind-map` at its tag, and SCRUM-697 filled it when the four pure modules moved into `packages/chart-render` (SCRUM-700).

The half that needs no network is a test. `python3 -m unittest discover -s scripts/tests` fails when a
copy is not its pin, when a copy is missing, when the tag no longer hashes to the pin and when the lock
does not have the shape the script reads; it runs in the `tools tests` job and in `./dev verify`, so
drift is caught before a push as well as in CI. The copy's own suite still runs as
`uv --directory apps/api run pytest feedback`, in the `feedback tests` job and in `./dev verify`,
beside the application's 100 % gate, which does not reach into a vendored package.

Two settings stand the copy aside rather than restyle it: `feedback` keeps a Python 3.9 floor and
annotates with `# type:` comments, so `[tool.ruff] extend-exclude` keeps a `py312`-targeted lint at 100
columns away from it, and the `feedback.*` mypy override imports it without type-checking it. Neither
hides a finding in this repository's own code — the suite and the pin are what vouch for the copy.

The web halves are copied the same way. `apps/web/src/vendor/feedback/` holds the tagged
`feedback/web/src` — dialog, toolbar button, endpoint client, attachment rules — and
`apps/web/src/vendor/copyable_version/` holds the badge and the report it copies, so a pasted report
and the dialog's stamp come from the same code the other app runs. Since SCRUM-1091 both copy
buttons — the footer's (SCRUM-680) and the Feedback bar's (SCRUM-817) — paste one triage block built
in `apps/web/src/versionInfo.ts` at press time: the build, the page URL, the viewport, timezone and
browser, and the planner state (race, leg, plan, course, boat and polar, plan inputs, chart view and
step). The footer carries the build the page reports and the top bar names the page, so the version
label appears once on screen (SCRUM-1020); the Feedback copy button reads **Copy version** and the
two buttons show the same confirmation. The viewport states the window's size in CSS pixels, its
pixel ratio and the screen it sat on — `1491x1012 @1.25, screen 1920x1080` — because a display fault
cannot be reproduced from a size alone (SCRUM-1047). Where the endpoint is unconfigured the dialog is
not offered: the link opens the copyable block instead, because a form that cannot send is worse
than none.

The top bar also carries a named **Feedback** link at its right end (SCRUM-863): a crew looking for
the way to report something reads a word, not a build number. Where the endpoint can file, the link
opens the same dialog; where it cannot, it opens a panel that says filing is unavailable here and
offers the copyable block, with no form to send. Closing returns the focus to the link.
Where it can file, the same copy is offered once more inside the overlay, under the panel
(SCRUM-817): the header stamp is behind the scrim by then, and the crew should not have to close the
report they are writing to copy the build they are reporting on.
The dialog's submit path is asserted against a mocked endpoint in `App.test.tsx`, because a test never
files a real issue.

They are copied, not adopted into this app's habits: their imports carry the `.ts` extension (that is
what `allowImportingTsExtensions` in `apps/web/tsconfig.json` is for), they keep their own quoting, and
`eslint.config.js` ignores `src/vendor` rather than reformatting them. They are unstyled as well — the
dialog ships no classes — so `FeedbackPanes.tsx`'s `FEEDBACK_PANE` dresses it from the outside with arbitrary
variants on one wrapper, and the stamp gets the app's class where the copy would get none. Their own suites run
inside the app's `vitest` run, so there is no second job and no second copy of the tests: the pin
proves the bytes and the suite proves the behaviour.

## Images

`Images` (`.github/workflows/images.yml`) builds every image shape — the API, the web bundle and,
from the API's file, the deploy target — on every pull request and every push to `develop` and
`master`, with Buildx and a layer cache scoped per app. It installs nothing by
hand: the build uses the pinned base images and the lockfiles, so it is the only place those pins
and the `.dockerignore` files are exercised. A second job, `stack smoke test`, boots that stack on the
runner (`docker compose up -d --build --wait`) and asserts the API's `/health` on 8000, the same path
through nginx on 8080, and that `/` serves HTML — then takes the stack down, whatever happened. It
pushes nothing — there is no registry — and needs no secret. Like the two gate jobs it is advisory:
branch protection requires `rules check` alone.

## Deployment

The planner runs as one Cloud Run service in `route-planner-516903`, not on the VM ADR 0001 chose:
[ADR 0002](docs/adr/0002-cloud-run-hosting.md) records the change and what would reopen it.
`apps/api/Dockerfile` builds two shapes from the repository root — `api`, the container Compose runs
behind nginx, and `deploy`, its last stage, which adds the built page (`WEB_DIST`: `/` is the page,
`/api` the JSON API) and Litestream. The deployment pins one instance because SQLite has one writer,
and instance-based billing because the replication loop needs a CPU between requests.
`deploy/cloudbuild.yaml` builds the image and `docs/deploy.md` is the runbook. Nothing deploys from
CI: a release is still the only routine way production changes, and the deploy is asked for by name.

## Coverage

One gate is declared: `backend_coverage` at {backend_coverage}%, the API's measured baseline on
2026-12-05. It is high because the skeleton is small, and it only ratchets up, so the first slice
that adds code adds its tests in the same change.

**No frontend coverage gate is declared.** The web's measured baseline is 67% — the shell and its bars are fully
covered, and `MapCanvas.tsx` cannot be exercised in jsdom — and the upstream
manifest's floor for `frontend_coverage` is 80. Declaring the gate at 67 would be the dishonesty
this profile exists to prevent, so `apps/web/vite.config.ts` holds a local threshold at the measured
66 instead: it still fails on a drop, and it is not a declared gate. Declare `frontend_coverage` in
the change that lifts the number to 80, which means a real browser suite for the map.

## Tests

- Tests live beside the code they cover: `apps/api/tests/` for the API, `src/*.test.tsx` for the web.
- Mock every external network call; a test never touches production state or a shared cache.
- A path only a real browser, database or device can reach belongs in an integration suite, run
  against a built artifact with the outside world stubbed. The map is one of these: jsdom has no
  WebGL, so `MapCanvas` mounts only outside `MODE === "test"` and its drawing is not asserted here.
- A test asserts behaviour, never that a mock was called.

## Dependencies

- One lockfile per ecosystem — `apps/api/uv.lock` and `apps/web/package-lock.json` — committed,
  installed by the lockfile, never edited by hand.
- **Every declared version is an exact pin, never a range.** Python dependencies are `==` in
  `pyproject.toml`; npm dependencies are a bare version, and `apps/web/.npmrc` sets
  `save-exact=true` so a later `npm install` writes a pin rather than a caret. A range — `>=`,
  `^`, `~`, `*` — is a promise to resolve something else tomorrow: the lockfile only fixes
  today's answer for whoever runs `uv sync --frozen` or `npm ci`, while the next `uv lock` or
  `npm install` is free to move a dependency, and with it a transitive advisory, without a
  ticket. A version is raised deliberately, in the change that needs it, and that change
  carries the rebuilt lockfile and the audit run.
- **Images and tools are pinned the same way.** A patch tag for every base image
  (`python:3.12.16-slim`, `node:24.22.1-alpine`, `nginx:1.29.8-alpine`), and the uv binary the
  API image installs is the one CI installs (`uv==0.13.13`), so both resolve with the same
  uv. Bumping any of them is a dependency change like the others: its own change, its own
  audit.
- An advisory found by an audit is fixed or pinned, not suppressed. The first run of `pip-audit`
  here found `pytest 8.4.2` carrying PYSEC-2026-1845; the floor moved to 9.0.3 rather than the gate
  being lowered.
