# Sailboat race routing

A race planner for one boat at a time: give it a boat profile, a race date and a published course,
and it returns a verified course, the real wind and current for the day, an optimised route, a
time-based sail plan, and GPX plus a printable plan for the cockpit.

![A planned course on the NOAA chart of Puget Sound: the solved route, the route check, the plan clock and the Schedule drawer](docs/images/planned-route.png)

*A planned course on the small clean course: the solved route on the NOAA chart, the route check,
the plan's clock and the Schedule drawer, `v0.2.5-b3c4a7b`. The three pictures and how to retake
them are in [docs/images/](docs/images/README.md).*

![Plan Setup on a confirmed course: the available courses list, Upload GPX, then Marks for course, the boat field and polar, and Plan the route](docs/images/route-planner.png)

*Plan Setup on a confirmed course, `v0.2.5-b3c4a7b`.*

![The run page on load: the NOAA chart of Puget Sound, the top bar and the build stamp](docs/images/landing-page.png)

*The run page on load, `v0.2.5-b3c4a7b`.*

The first boat is a J/120 racing in the Pacific Northwest — Puget Sound, the Salish Sea and the
Strait of Juan de Fuca. The reference race is the 2026 Round the County, held in San Juan County
over 7–8 November 2026.

**Status: a working slice, not a release.** `VERSION` names the iteration: the last merge of an
iteration sets it, keeps both manifests in step and writes that version's section of
`docs/release-notes.md`, while the hash beside it in the top bar names the exact build;
`docs/release.md` says how a version is tagged on the testing branch (SCRUM-922, SCRUM-1413). The application already runs
end to end on one screen. The API holds the domain model — boats
and their sails, polar sets, events with legs, courses, places and the runs pinned to the values
they were planned from — and it plans a leg from a track and wind and current typed in or fetched
by the page, which stamps the source, mode, resolution and retrieval time onto the schedule and into
the PDF. A course arrives mark by mark on the MapLibre canvas or as a SI/NOR document that the crew
places and confirms; a name the document never locates can be captured from the place library. The
isochrone router solves the course mark to mark and the page offers it as one checkbox; the schedule
and its GPX, CSV and printable PDF all follow that choice.

What is missing is the legality the route still assumes. The page's one press checks the route
before it plans it: `POST /v1/legs/<leg>/validation` answers about land, shoals, restricted areas,
rounding sides and the start and finish lines from the chart extracts that ship in
`apps/api/app/data/chart`, a blocking finding stops the plan, and its findings are drawn where they
happen ([docs/route-validation.md](docs/route-validation.md), SCRUM-605, SCRUM-658, SCRUM-659). The
router itself keeps its line off land from a 1 km grid and out of water shallower than three times
the draft, and it obeys a stated rounding side ([docs/router.md](docs/router.md), SCRUM-841,
SCRUM-845); restricted areas and the two lines are checked, not steered (SCRUM-1010). The free
weather models are also too coarse to see a pass, and no route has been compared with a sailed track
(SCRUM-607). The prioritised increments, their estimates and their dependencies live in epic
[SCRUM-597](https://nehes.atlassian.net/browse/SCRUM-597).

## What it does, and what is missing

- **Boat performance** from a polar table — **delivered**. A generic J/120 seed from WindRegatta, a
  table imported from CSV or Excel with a column mapping, and an estimate scaled from hull
  dimensions, each carrying its confidence; the app links to no outside source and fetches no
  table from another site (SCRUM-1213).
  A boat is saved with its hull, so the list reads `J/120 - Margaret II` and a boat stored before
  the column existed reads as the class boat (SCRUM-676). The card and the readiness ticks follow
  a polar import at once, with no reload (SCRUM-1211).
- **The course** from the Notice of Race and the Sailing Instructions — **delivered**, with the
  mandatory human check: every documented mark is placed on the chart or written down with a reason,
  and nothing routes before **Confirm course**. A course also arrives as a file: **Upload GPX**, then
  **Marks for course**, reads an organiser's track or route in the page, replacing the marks or
  adding to them, and the same gate applies ([docs/gpx-import.md](docs/gpx-import.md), SCRUM-736). Every course
  stored for the leg is listed in that modal, with **Select** and **Delete** beside each one
  (SCRUM-766). The chartplotter and seamark cross-check still lack their source (SCRUM-658).
- **Conditions**: wind, current and tide from free public sources, each value carrying its source,
  mode and age — archived for a past race, forecast for a near one, refused beyond the forecast
  window — with the tide and the reference-only waves shown beside the track, the plan walking
  wind and current leg by leg, and a Weather glyphs toggle on the chart that draws each leg's
  sampled wind and current — **delivered**. The top bar's one **Overlay** control chooses wind,
  current or waves and keeps the choice across a reload; the chart does not draw those layers yet,
  and the control says so (SCRUM-709). A plan with no water current station in range (no station
  near the course, at a point, or answering for the window) runs with zero drift and carries a
  warning that names water current and, outside the depth boxes, water depth; wind still blocks a
  plan (SCRUM-1368). Plan Setup checks the same coverage on the **Plan the route** press
  (`POST /v1/water-coverage`) and shows the future-tense notice without sending a plan request
  (SCRUM-1373).
- **The route**: an isochrone solver scored on elapsed time — **delivered mark to mark**, each leg
  stepped at the speed it is sailed at (SCRUM-1080); excluding land and restricted areas is not
  (SCRUM-605 holds the check, not yet the steering).
- **The sail plan** as a time schedule rather than a single choice, so a sail change has to earn its
  place — **delivered**, with the change margin as an input and printed on the sheet, each leg
  naming the main with the headsail or kite it flies with (SCRUM-867), and each change marked on the
  chart at its point and minute, with the **Sail changes** tick box at the top of the Plan Results
  panel (SCRUM-840, SCRUM-1351).
- **The plan's inputs on screen** — **delivered** (SCRUM-1262): the Schedule drawer has a compact
  **Planned with** block; **Show inputs** opens the boat and hull, the polar table with its
  confidence and source, the course with its kind, version and mark count, the start with its time
  zone, the weather model (or the automatic chain), the sail-change margin, the route flag and the
  conditions source. A fresh plan shows the request it posted and the picks that made it; an
  opened saved plan shows its own frozen inputs and nothing from the page, and a field an old plan
  does not carry reads **Not recorded**.
- **Deliverables**: a standards-valid GPX 1.1 file, a CSV and a printable plan for the cockpit —
  **delivered**; a saved plan a crew can return to is still a decision (SCRUM-630).
- **The Plan Results schedule** — **delivered** (SCRUM-1355): one table per plan in the owner's
  fixed order — Leg, Sail, Tack, SOG, TWS, TWA, SOW, CUR, distance and ETA. Tack is read from the
  wind direction and the leg course (P when the wind comes from the left side, S from the right; a
  downwind leg names the wind side, and a leg with no wind reads a dash), SOG is the speed over the
  ground and SOW the speed through the water, and the table scrolls sideways with the Leg column
  pinned. The Wind ° column and the totals sentence under the table are gone. A leg that changes
  sail keeps its leg row and gets one row per change under it, in time order (SCRUM-1122):
  `Sail change to <sail> on leg WP01→WP02 — <distance>, <time> after WP01, at <ETA clock>.` The
  chart key says the change chip sits above the line, where the sail changes, not at a mark.
- **The Plan Results panel** — **delivered** (SCRUM-1350): the right-hand panel opens at 52 rem or
  66% of the window, whichever is smaller, with a drag handle on its left edge. The browser keeps
  the dragged width beside the units and bearings, clamped so the panel stays on screen and leaves
  the chart usable. A panel dragged narrower than a third of the window closes and leaves a
  right-edge handle to reopen it. Below 900 px it fills the width between the top bar and the
  footer, with the schedule scrolling sideways, the Leg column pinned, and the action bar wrapping;
  the phone notice below 768 px is unchanged.
- **The Plan Results header, warnings and legend** — **delivered** (SCRUM-1351): the panel is titled
  **Plan Results** and names the race, leg, boat, polar, start and weather model on one line, with
  **Show inputs** opening that plan's own inputs. A usage sentence under the header says the plan is
  based on user entered data that has not been validated and should not be used for navigation.
  Warnings and errors show only when present, in one block above the schedule in the app warning
  style; this is an exception to the plain-sentence rule of SCRUM-1096 on this screen. An **i**
  button beside **Leg** opens the legend for the leg states, sail names and tack P/S; the old state
  key is gone. The **Sail changes** tick box sits at the top of the panel while the plan names a
  change.
- **The Plan Results action bar and Saved plans** — **delivered** (SCRUM-1352): the export and print
  buttons stay pinned at the bottom of the panel while the schedule and Saved plans scroll above
  them, and wrap on a narrow panel. Saved plans stays a section of the same panel below the
  schedule. Its sentence reads "Saved plans keeps its original inputs (boat, polars, weather, etc)
  and results. Editing the course and planning again creates a new plan in addition to the original
  plan." and wraps at the panel width. The Plan name field, Save this plan, and the Open, Rename and
  Delete rows with the delete confirmation stay. No totals sentence sits above Saved plans.
- **The Plan Results states** — **delivered** (SCRUM-1353): with no plan, the panel shows the No plan
  yet sentence that points to Plan Setup, keeps Saved plans listed and shows no action bar. When the
  page inputs change after a plan is made or opened (for example the boat changes), the plan stays
  on screen and the panel shows the changed-inputs sentence, naming the new and old boat when the
  boat changed, with Saved plans still reachable and no action bar. A boat with no polar shows the
  no-polar sentence and no action bar. The heading Plan Results and the close control stay in each
  state.
- **The Plan Results print choice** — **delivered** (SCRUM-1354): the pinned action bar has one
  **Download ▾** pulldown (CSV, Marks for course, Waypoints for track, Marks and waypoints, Planned
  route; SCRUM-1491) and one main **Print plan… ▾** button. The GPX files are named
  `<name>-<type>-<YYYY-MM-DD>.gpx`; a download that takes one object while marks and waypoints are
  both on screen asks first, with Cancel and Download. **Upload GPX** is one pulldown with **Marks
  for course**, and asks before it uploads marks only from a file that also holds tracks.
  The button opens a choice popup with two cards, each with a small picture above its name: **Plan
  summary (PDF)** for the server-made A4 plan and **Print this screen** for the browser print of the
  open page. When the chart licence does not let the page copy its picture, the second card reads
  **Print this screen (tables)** with the licence sentence. A note under the popup says both can
  save a PDF but hold different things. The bar stays pinned and wraps at narrow widths, and it is
  not in the print view.
- **The Plan Setup folds** — **delivered** (SCRUM-1364): Plan Setup is one column of collapsible
  sections: Race, Available courses, Boat and polar, and Start. Each folded section shows a one-line
  summary and opens when its row or its bar tick is pressed; more than one section can stay open,
  and the arrival opens the first missing piece. With no race, only Race shows and the bar reads
  "Race is needed to plan the course. Please save the race.";   a saved race opens Available courses,
  with the **Upload GPX** pulldown, the no-courses sentence when the leg holds none, and a course row that folds
  to its name, mark count and distance. Boat and polar holds the four folds Boats, Boat types,
  Polars and Boat links, one at a time, with a boat of a type without a polar showing "Boat needs
  polar to plan course. Please assign a polar." in Boats and the bar. Start holds conditions and the
  route toggle, and folds to "No start time set." when the start time is empty. The fold strips and
  fields wrap at 520 px.
- **The boat form Type, dimensions and crew performance** — **delivered** (SCRUM-1365): Add boat
  and Edit boat show **Type** (was Class) with the line "Polars are assigned through boat type.
  Please change boat type to change polar.", name, a **Dimensions** fieldset with LOA, Beam and
  Draft in the settings units and **Boat/Sail age correction** (default 1, with its hint), a **Crew
  performance** fieldset with **Sail change duration, s** (default 90) and **Tack/gybe duration, s**
  (default 15), and Sail inventory. A Type pick brings its stored dimensions into the fields, and a
  changed dimension is saved back to the linked type. The sail-change margin stays its own control
  outside the form and is not in the boat request body.
- **The Boat links fold** — **delivered** (SCRUM-1362): Boat links is a read-only table
  **Boat | Boat type | Polar** with the line "The chain is boat → boat type → polar: a boat reads the
  polar of its type." A row press selects that boat and opens the Boats fold with no separate Edit
  on the row. **Edit polar** opens the Polars fold with that polar's table (View table); **Add
  polar** when the type has no polar opens the Add polar form in the Polars fold; the cell buttons
  do not trigger the row press. The empty table reads "No boat chosen."
- **The Polars fold** — **delivered** (SCRUM-1367): the Polars fold holds **Add polar** and the line
  "A polar belongs to the boat type, and a boat reads the polar of its type." Each row reads
  `<name> - <confidence> - <source>` with **NA** for a blank source, and offers **View chart** /
  **Hide chart** and **View table** / **Hide table** (no Delete yet). Add polar offers the file
  picker, "Select CSV or XLSX file or use sample", **Sample J/120 polar**, Name starting
  "Boat polar", the Source hint "Blank shows “NA”", "Table confidence level", TWS row and TWA
  column at 0, the top-10-line preview, the "<boat type> receives polar <filename>" line, a chart
  drawn only on **View chart**, and **Save polar**. View table is an editable TWA × TWS grid with
  **Save the table** and a saved message.
- **The Boat types fold and the type form** — **delivered** (SCRUM-1366): the Boat types fold lists
  each stored type with its name, source, boat count and **Edit**, with no Delete yet. Add type and
  Edit type use one form with Name, LOA, Beam and Draft in the settings units, a **Boat polar**
  picker of the existing polars, **Create a polar** (opens the Polars fold with the Add polar form)
  and the line "Please assign a boat polar or create a polar then assign." Saving with no polar
  shows that message and does not save; Edit changes the name, dimensions or assigned polar.
- **A reportable build**: the footer copies the build with the page, the chart's zoom and the browser,
  so a report names the code it was written against — **delivered** (SCRUM-680).
- **Security headers on every response** — **delivered** (SCRUM-998): one content policy that admits
  the map's tiles, sprites and `blob:` workers, with `nosniff`, `no-referrer` and frame denial beside
  it ([docs/deploy.md](docs/deploy.md#security-headers-scrum-998)).

## Architecture, in one screen

- Python backend (FastAPI), React front end, MapLibre for the map, SQLite for storage, one Cloud
  Run service in `route-planner-516903` from a single container that serves the page and the API,
  with the database replicated to a bucket by Litestream; `docker compose` stays the local and CI
  shape ([docs/deploy.md](docs/deploy.md)).
- Geometry is planar and local: positions are projected to nautical miles east and north of one
  reference latitude, which is good to about a metre per mile of northing over a leg or two and
  wrong over a degree. There is no Shapely and no spatial SQL on the version 1 path; polygon holes,
  self-intersection, the antimeridian and a spatial index belong with the chart adapters
  ([docs/router.md](docs/router.md)).
- The official course, the crew-verified course and the optimised route are separate objects, and
  the optimised one never overwrites the other two ([docs/router.md](docs/router.md)).
- Free and public met-ocean data only, and the code that parses it is pinned rather than copied:
  `weather-core` lives in [wind-map](https://github.com/amesclar/wind-map) and this planner consumes a
  tag in `apps/api/pyproject.toml` and `uv.lock`; the package owns transport and parsing, the planner
  keeps models, stations, windows, provenance, cache and spend, and the two clients therefore run two
  budgets ([docs/weather-core.md](docs/weather-core.md), [ADR 0003](docs/adr/0003-two-repos-and-a-pinned-weather-package.md)).
- No accounts: an unlisted URL, per-address rate limits and a daily run cap
  (`PLAN_REQUESTS_PER_MINUTE`, `PLAN_RUNS_PER_DAY`, `PLAN_MAX_MARKS`, each refusal naming its
  setting). The chart tile route has its own per-address minute
  (`CHART_TILE_REQUESTS_PER_MINUTE`), so a map settling cannot spend the planning budget
  ([docs/deploy.md](docs/deploy.md)).

Where the conditions come from, and what they cannot see, is on
[`docs/weather-sources.md`](docs/weather-sources.md); [`docs/backup.md`](docs/backup.md) is the
nightly copy and its restore.

The three design documents disagree in places. [`docs/adr/0001-v1-decisions.md`](docs/adr/0001-v1-decisions.md)
records the call for version 1, the four answers of 2026-12-05 and what would reopen each one, and
[`docs/adr/0002-cloud-run-hosting.md`](docs/adr/0002-cloud-run-hosting.md) supersedes its hosting
row; the documents themselves are in [`docs/`](docs/README.md).

## Layout

Top level only, one line per entry: the detail for a directory lives in that directory's README or
[`docs/`](docs/README.md), because a file list here would grow with the code and date the page.

```
dev                 the local loop: api, web, up, watch, verify, logs, stack, release, down
VERSION             the one version; the API, the bundle, the images and the tests read it
apps/api/           FastAPI service: app/ and tests/, locked with uv
apps/api/app/gpx/   the vendored GPX 1.1 schema and its provenance, checked before any GPX leaves
apps/web/           React, TypeScript, Vite and MapLibre
apps/web/src/vendor/  copies pinned in tools.lock, chart-render's glyph maths among them
compose.yaml        api, web and fixtures, with a named volume for the API's data
compose.dev.yaml    the development overlay, loaded by name and never picked up automatically
deploy/             the Cloud Run entrypoint and the Cloud Build step that builds its image
fixtures/           recorded weather for offline runs, with the URL and retrieval time of each reply
docs/               every long document, indexed in docs/README.md
docs/adr/           the decisions of record, starting with version 1
docs/fixtures/      race documents kept as test fixtures, with provenance
scripts/            rules.py, the generator and checker for the rule files
.rules/             the rule layers; the agent files are generated from them
.github/workflows/  rules check, the gates, and the image builds beside a stack smoke test
```

## Running it

The whole stack, from a fresh clone, with Docker and Compose installed:

```sh
docker compose up --build
```

- the run page is at <http://localhost:8080>;
- the API's health check is at <http://localhost:8000/health>, and the web container proxies it at
  <http://localhost:8080/health>. It names the build and, for each data source the settings name,
  whether it is present: a recording directory or constraints file that is missing on disk is a
  `503` rather than a hidden `200`;
- the JSON API is under <http://localhost:8000/v1> (proxied at `/api/v1`): boats and their sail
  inventory; polar sets — seeded with the generic J/120 table, imported from CSV or Excel, or
  estimated from hull dimensions — with their speed lookup; events with legs; `GET /v1/conditions`
  (wind, current, tide and waves from free sources, each with its provenance); courses drawn mark by
  mark or imported from a SI/NOR document (`POST /v1/legs/<leg>/courses/import`) and turned into a
  verified version by `POST /v1/courses/<id>/confirm`; the place library at `/v1/places`; plans (a
  given track walked with wind and current sampled at each leg from a fetched series, or one typed
  reading per plan — giving a sail and an arrival time per leg) with their GPX 1.1, CSV and
  printable-PDF exports; the isochrone route mark to mark (`POST /v1/legs/<leg>/routes`, and
  `/routes/gpx` for its file); the constraints check (`POST /v1/legs/<leg>/validation`); the capped
  PDF extraction (`POST /v1/documents/extract`); and runs that pin the values they were planned
  from and import or export a document;
- the fixtures service serves the race documents at <http://localhost:8001/documents/> and the
  recorded weather at <http://localhost:8001/weather/>.

The API calls nothing on the internet while a recorded source is named: the fixtures service stands
in for the documents and the weather archive. The page's map is the one part that loads from
outside, from the chart and imagery services its picker names.

## The development loop

`./dev` is the entry point, and it exists because the quickest loop should also be the easiest to
type:

| Command | What it runs | Rebuild on an edit? |
| --- | --- | --- |
| `./dev api` | the API on the host, `uvicorn --reload`, port 8000 | no |
| `./dev web` | the Vite dev server on the host, port 5173, proxying to the API | no |
| `./dev up` | the API and Vite in containers, source bind-mounted, `--reload` and HMR | no |
| `./dev watch` | the same, syncing saves into the running containers (Compose 2.22+) | no |
| `./dev verify` | every gate CI runs: rules check, ruff, mypy, pytest, ESLint, tsc, vitest | no |
| `./dev stack` | the production-shaped stack: nginx on 8080 over the built bundle | yes |
| `./dev release` | tags `master` or the testing branch as `v<version>-<sha>` from `VERSION` and `docs/release-notes.md` | no |

`./dev web` and the `web-dev` service reinstall the web dependencies with `npm ci` when
`apps/web/package.json` or `apps/web/package-lock.json` has changed since the last install. The stamp
is `apps/web/node_modules/.install-stamp`, so a checkout installed before a dependency change heals
itself instead of failing on the first CSS import with a message about a missing plugin (SCRUM-711).
A tree that carries the stamp but has lost `@tailwindcss/postcss` is reinstalled as well, because a
pruned install (`npm ci --omit=dev`) keeps the stamp a complete one wrote (SCRUM-831). `./dev up`
checks 5173 and 8000 before it starts and names the process holding either port: a host `./dev web`
left running answers on the container's port from its own tree, and the page that loads is that one
(SCRUM-831).

`./dev logs` follows the development containers and `./dev down` stops what the repository
started. Only `./dev stack` bakes the source into an image. The overlay it leaves out,
`compose.dev.yaml`, is loaded by name (`docker compose -f compose.yaml -f compose.dev.yaml`) rather
than as `compose.override.yaml`, so a plain `docker compose up` and the CI smoke test still run what
a release runs.

**Build identity.** The top bar prints the stamp — `VERSION`, a hyphen, the short commit, and
`-dirty` when the tree has uncommitted changes — and `/health` reports the same string, read when
it is asked, so a screenshot and a health check name one build and a pull shows after a refresh.
On the host the API reads `VERSION` and asks git, and every compose stack mounts the checkout
read-only at `/repo` so its API does the same: a pull changes the stamp without a rebuild. A linked
`git worktree` checkout names its commit too: its `.git` is a small file, and the API follows the
`gitdir:` line it holds; where that directory is not beside the container, the stamp the image was
built with names the commit (SCRUM-733). The image
has no repository, so its stamp is baked from `APP_VERSION` and `APP_BUILD_SHA`, which `./dev stack`
and the images workflow pass at build time. Testing a feature uses `./dev api` and `./dev web` (or
`./dev up`/`./dev watch`); only the image is baked and needs a rebuild. A test keeps `VERSION`,
`apps/api/pyproject.toml` and `apps/web/package.json` in step. The last merge of an iteration moves
`VERSION` and writes that version's section in `docs/release-notes.md` (SCRUM-922), so the number in
the top bar names the iteration and the hash after it still names the exact commit. A release tags the version `develop` carries on the `testing/<version>` branch during a manual round and
`./dev release` writes `v<version>-<sha>` from [docs/release.md](docs/release.md), the procedure; the testing branch then merges into `develop`.
`0.1.0` was the first release.

The top bar carries the build stamp beside its title (SCRUM-772), and the stamp is the way into
feedback (SCRUM-657): where the deployment can file, clicking `v<stamp>` opens the copied dialog and
files the report against `POST /api/feedback`, with the stamp, the page URL, the timezone, the
browser and the viewport travelling with it. Where it cannot file — `GET /api/feedback` answers whether it can — the stamp
keeps its other job and copies `v<stamp>` with the timezone and the browser, so a report never
arrives without the build it came from. While the dialog is open the same copy sits under its panel
(SCRUM-817), so the build can be pasted into a chat as easily as into a ticket. The four tracker settings it needs are listed in
`.rules/stack.md` and `docs/deploy.md`.

Without Docker at all, the two halves run on their own:

```sh
uv --directory apps/api sync && ./dev api      # or: uv --directory apps/api run uvicorn app.main:app --reload
npm --prefix apps/web install && ./dev web     # or: npm --prefix apps/web run dev
```

## Gates

The same commands run locally and in CI (`.github/workflows/gates.yml`); `.rules/stack.md` is the
profile that documents them, and `python3 scripts/rules.py check` verifies the generated rule files
still match their source.

| Gate | API | Web |
| --- | --- | --- |
| Install | `uv --directory apps/api sync --frozen` | `npm --prefix apps/web ci` |
| Build | none — the service is interpreted | `npm --prefix apps/web run build` |
| Lint and format | `uv --directory apps/api run ruff check .` and `uv --directory apps/api run ruff format --check .` | `npm --prefix apps/web run lint` |
| Types | `uv --directory apps/api run mypy .` | `npm --prefix apps/web run typecheck` |
| Test | `uv --directory apps/api run pytest --cov=app --cov-report=term-missing --cov-fail-under=100` | `npm --prefix apps/web run test:coverage` |
| Vendored tools | `uv --directory apps/api run pytest feedback` and `python3 -m unittest discover -s scripts/tests`; `python3 scripts/tools.py check` refetches the tagged files (network, CI only) | — |
| Audit | `uv --directory apps/api run pip-audit` | `npm --prefix apps/web audit --audit-level=high` |

The API's coverage floor is 100 %, its measured baseline, and it only ratchets up. There is **no
declared frontend gate**: `apps/web/vite.config.ts` holds a local threshold at 66, the web's
measured baseline rounded down, because `MapCanvas` cannot be exercised in jsdom — declaring the
gate needs a real browser suite and the 80 the upstream manifest asks for. The audits and the image
builds need the network and stay in CI.

**The browser suite** (SCRUM-1060) covers what jsdom cannot: the WebGL chart, a pointer pick, layout
at a window size, print and a downloaded file. It runs in Chromium only for now. `./dev e2e` starts
the API on 8000 and Vite on 5173 itself, then runs `apps/web/e2e` with Playwright:

```sh
npm --prefix apps/web run e2e:install   # once per machine
./dev e2e                              # or: npm --prefix apps/web run e2e
```

A failed spec keeps its trace under `apps/web/test-results/`, and `npx playwright show-trace` opens
it. The suite is not a gate yet: it becomes an advisory CI job in the phase that adds it, and a
required check only after ten green runs (SCRUM-1059).

`Nightly browser suite` (`.github/workflows/nightly.yml`, SCRUM-1449) runs the suite once a night
against `develop`, and on manual dispatch against any ref (a round's `testing/<version>` branch,
for example). It is not a pull-request check and blocks no merge. The run page shows the
pass/fail list in the job summary, and keeps the HTML report and traces as a `playwright-report`
artifact for 14 days; nothing is posted to Jira.

`Images` (`.github/workflows/images.yml`) builds every image shape on every pull request — the API,
the bundle behind nginx and the deploy target — so a broken Dockerfile or base tag fails in CI
rather than on someone's laptop. A second job boots that stack on the runner and checks `/health` on
8000 and through nginx on 8080, that `/` serves HTML, and that a boat written through 8000 reads back
through `/api/v1/boats` on 8080. It pushes nowhere. Of the three workflows, only `rules check` is a
required status on `develop` and `master`.

## Rules

This repository follows the shared rules at [amesclar/ai-rules](https://github.com/amesclar/ai-rules),
pinned at v0.2.16 and vendored under `.rules/`. `AGENTS.md`, `CLAUDE.md`, `GEMINI.md`,
`.kiro/steering/00-project-rules.md` and `.freebuff/rules.md` are generated: change `.rules/` and run
`python3 scripts/rules.py render`, never edit the generated files by hand.

Every change has a Jira ticket, a branch from `develop` and a pull request into `develop`.
`develop` is the trunk and stays open; each manual round tests a `testing/<version>` branch, and
`master` waits for user-facing deployment.
