# Sailboat race routing

A race planner for one boat at a time: give it a boat profile, a race date and a published course,
and it returns a verified course, the real wind and current for the day, an optimised route, a
time-based sail plan, and GPX plus a printable plan for the cockpit.

The first boat is a J/120 racing in the Pacific Northwest — Puget Sound, the Salish Sea and the
Strait of Juan de Fuca. The reference race is the [2026 Round the County](docs/reference-round-the-county-2026.md),
held in San Juan County over 7–8 November 2026.

**Status: first vertical slice.** The repository holds the documents, the decision record
([ADR 0001](docs/adr/0001-v1-decisions.md)), and a working slice of the application. The API
persists the domain model (boats and their sails, polar sets, events, legs, courses and runs pinned
to their inputs) and plans a leg from a track and one wind and current — typed in, or fetched by
the run page from NOAA's models and CO-OPS predictions, with the source, mode, resolution and
retrieval time printed on the schedule and in the PDF. The web page
draws the course mark by mark on the map, shows the boat polar, turns the entered conditions into a
timed schedule with a sail per leg — and that schedule leaves as GPX 1.1, CSV or a printable PDF
whose first page is a cockpit sheet. What is missing is the rest of the promise: the
isochrone router answers a route between two marks and saves it as a run
(`POST /v1/legs/<leg>/routes`), but the page does not call it yet, and it does not yet exclude
land (SCRUM-605), so the route the page shows is not optimised. The free models are
too coarse to see a pass even though every number now names the
model it came from. The prioritised increments, their
estimates and their dependencies live in epic
[SCRUM-597](https://nehes.atlassian.net/browse/SCRUM-597).

## What it will do

- **Boat performance** from a polar table: a generic J/120 seed first, the boat's own ORC certificate
  when it exists, both labelled with their provenance.
- **The course** from the Notice of Race and the Sailing Instructions, with a mandatory human check
  on the map before anything routes from it.
- **Conditions**: wind, current and tide from free public sources, each value carrying its source,
  mode and age — archived for a past race, forecast for a near one, refused beyond the forecast
  window — with the tide and the reference-only waves shown beside the track and the plan walking
  wind and current leg by leg.
- **The route**: an isochrone solver scored on elapsed time, with land and restricted areas excluded.
- **The sail plan** as a time schedule rather than a single choice, so a sail change has to earn its
  place.
- **Deliverables**: a standards-valid GPX 1.1 file and a printable plan for the cockpit.

## Architecture, in one screen

- Python backend (FastAPI), React front end, MapLibre for the map, SQLite for storage, one Cloud
  Run service in `route-planner-516903` from a single container that serves the page and the API,
  with the database replicated to a bucket by Litestream; `docker compose` stays the local and CI
  shape ([docs/deploy.md](docs/deploy.md)).
- Geometry in Shapely; no spatial SQL on the version 1 path.
- The official course, the crew-verified course and the optimised route are separate objects, and
  the optimised one never overwrites the other two.
- Free and public met-ocean data only.
- No accounts: an unlisted URL, per-address rate limits and a daily run cap.

Where the conditions come from, and what they cannot see, is on
[`docs/weather-sources.md`](docs/weather-sources.md).

The three design documents disagree in places. [`docs/adr/0001-v1-decisions.md`](docs/adr/0001-v1-decisions.md)
records the call for version 1, the four answers of 2026-12-05 and what would reopen each one; the
documents themselves are in [`docs/`](docs/README.md).

## Layout

```
apps/api/           FastAPI service: app/ and tests/, locked with uv
apps/web/           React, TypeScript, Vite and MapLibre
compose.yaml        api, web and fixtures, with a named volume for the API's data
deploy/             the Cloud Run entrypoint and the Cloud Build step that builds its image
fixtures/           recorded weather for offline runs, with the URL and retrieval time of each reply
docs/               every long document, indexed in docs/README.md
docs/adr/           the decisions of record, starting with version 1
docs/fixtures/      race documents kept as test fixtures, with provenance
scripts/            rules.py, the generator and checker for the rule files
.rules/             the rule layers; the agent files are generated from them
```

## Running it

The whole stack, from a fresh clone, with Docker and Compose installed:

```sh
docker compose up --build
```

- the run page is at <http://localhost:8080>;
- the API's health check is at <http://localhost:8000/health>, and the web container proxies it at
  <http://localhost:8080/health>;
- the JSON API is under <http://localhost:8000/v1> (proxied at `/api/v1`): boats and their sail
  inventory, polar sets (imported from CSV or Excel with a column mapping, seeded with the generic
  J/120 table, or estimated from hull dimensions, each carrying its source and confidence), events
  with legs, `GET /v1/conditions` (wind, current, tide and waves from free sources, each with its
  provenance), courses, plans (a given track walked with wind and current sampled at each leg from a
  fetched series, or one typed reading per plan — giving a sail and an arrival time per leg) and
  their GPX 1.1, CSV and printable-PDF exports, and
  runs that pin the values
  they were planned from and export to a document;
- the fixtures service serves the race documents at <http://localhost:8001/documents/> and the
  recorded weather at <http://localhost:8001/weather/>.

Nothing in the stack calls the internet: the map has no tile source, and the fixtures
service stands in for the documents and the weather archive.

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
| `./dev release` | tags `master` as `v<version>-<sha>` from `VERSION` and `release-notes/` | no |

Only `./dev stack` bakes the source into an image. The overlay it leaves out, `compose.dev.yaml`,
is loaded by name (`docker compose -f compose.yaml -f compose.dev.yaml`) rather than as
`compose.override.yaml`, so a plain `docker compose up` and the CI smoke test still run exactly what
a release runs.

**Build identity.** The footer prints the stamp — `VERSION`, a hyphen, the short commit, and
`-dirty` when the tree has uncommitted changes — and `/health` reports the same string, read when
it is asked, so a screenshot and a health check name one build and a pull shows after a refresh.
On the host the API reads `VERSION` and asks git; the development overlay mounts the repository
read-only so its container does the same. The production-shaped stack and the image have no
repository: their stamp is baked from `APP_VERSION` and `APP_BUILD_SHA`, which `./dev stack` and
the images workflow pass at build time, so testing a feature uses `./dev api` and `./dev web` (or
`./dev up`/`./dev watch`) and only the baked stack needs a rebuild. A test keeps `VERSION`, `apps/api/pyproject.toml` and
`apps/web/package.json` in step. Bump the patch digit in `VERSION` when a build is handed to
someone to review; every other build is already distinguished by its hash. A release sets `VERSION`
with its notes in `release-notes/<version>.md`, merges into `master` and is tagged
`v<version>-<sha>` by `./dev release`: [docs/release.md](docs/release.md) is the procedure, and `0.1.0`
is the first release.

The masthead's **Send feedback** link is a `mailto:` whose subject and body carry the same stamp,
the page URL, the timezone and a short user agent. The address comes from `VITE_FEEDBACK_EMAIL` at
build time and is never committed: put it in a local `.env` (compose reads it) or export it before
`./dev web`. Unset, the link is not rendered at all rather than pointing at a dead address.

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
| Test | `uv --directory apps/api run pytest --cov=app --cov-report=term-missing` | `npm --prefix apps/web run test:coverage` |
| Audit | `uv --directory apps/api run pip-audit` | `npm --prefix apps/web audit --audit-level=high` |

`Images` (`.github/workflows/images.yml`) builds every image shape on every pull request — the API,
the bundle behind nginx and the deploy target — so a broken Dockerfile or base tag fails in CI rather than on someone's laptop. It pushes nowhere. Of the
three workflows, only `rules check` is a required status on `develop` and `master`.

## Rules

This repository follows the shared rules at [amesclar/ai-rules](https://github.com/amesclar/ai-rules),
pinned at v0.2.4 and vendored under `.rules/`. `AGENTS.md`, `CLAUDE.md`, `GEMINI.md`,
`.kiro/steering/00-project-rules.md` and `.freebuff/rules.md` are generated: change `.rules/` and run
`python3 scripts/rules.py render`, never edit the generated files by hand.

Every change has a Jira ticket, a branch from `develop` and a pull request into `develop`.
`develop` is the trunk; `master` receives releases and nothing else.
