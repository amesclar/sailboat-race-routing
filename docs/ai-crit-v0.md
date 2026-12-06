# The planner as built: an architecture on free and open-source software

Written by Buffy · 2026-12-06 · answers [the brief](ai-crit-doc.md) · SCRUM-691

## What this page is

The brief asked for a proposed and documented architecture for the application, built on
open-source or free-tier software, after up to five clarifying questions. Three documents answer
it — ChatGPT's, Claude's and Gemini's, each kept twice, as a first draft and a `v0` revision written
after the questions — and all three were written before there was code.

This page answers the same brief from the code that exists. It is not a fourth proposal: where a
question was open when the others were written, this page states what the repository settled, why,
and what would reopen it. The decisions of record are [ADR 0001](adr/0001-v1-decisions.md) and
[ADR 0002](adr/0002-cloud-run-hosting.md); the delivered behaviour is described in
`.rules/stack.md`; the money is in [deploy.md](deploy.md). Where those and this page ever disagree,
they win.

## The five questions, and what the build answered

The brief's role section asks for up to five questions, answered one at a time, with the answers
collected into a summary. They were asked once, before the first line of code; the answers are in
the discovery sections of the three documents. Repeated here, with what the build did about each.

1. **What kind of courses, and does the app plot or does the crew?** Coastal and offshore
   point-to-point courses; the route solved, the sail plan wanted but optional. The build does
   both and keeps them separable: `POST /v1/legs/<leg>/plans` walks a track the crew drew and
   returns an arrival time and a sail per leg, and `route: true` in the same body — or the route
   checkbox on the page — solves each leg between the marks instead
   ([router.md](router.md)). One request body drives the screen, the GPX, the CSV and the PDF, so a
   file cannot describe a different course from the table above it.

2. **How does the course get in, and can the crew edit it?** Ideally from the SI and NOR behind the
   race URL, with direct URLs or an upload as fallback, and waypoints created, moved and deleted by
   hand. The build takes the documents as text, not as a URL: one chat is given the
   [prompt and JSON template](si-nor-intake.md) and its answer is pasted into the page, or the two
   PDFs go through the capped extraction route. Every mark is then placed on the chart or written
   down as unplaceable with a reason, and nothing routes before **Confirm course**. The marks
   re-index `WP01..WPn` as they are added, moved or removed. **No scraper reads a race URL** — see
   the list at the end.

3. **Past, present or future dates?** Archived weather for a past race, forecasts inside their
   window for a future one. The build carries the three modes in one type — `forecast`, `archived`,
   `prediction`, and no `measured`, because none of these sources measures anything — refuses a
   window longer than seven days or one that straddles now, and stamps the source, mode,
   resolution, retrieval time and age on every series ([weather-sources.md](weather-sources.md)).

4. **What constrains the route, and what if the boat has no polar?** Constraints from the SI and
   NOR and from charts that carry "not for navigational purposes"; a missing polar estimated from
   hull dimensions; the sail chosen by true wind angle and speed. The build has an
   operator-supplied polygon file for land, shoals and restricted areas, a check that reports
   findings rather than a verdict, and three polars — the generic J/120 seed, an import from CSV or
   Excel, and an estimate scaled from length on the waterline — each labelled `generic`, `imported`
   or `estimated`. **No chart data ships**; the adapters are the open piece (SCRUM-658).

5. **How is it hosted, shared and exported?** A light local Docker setup for iteration, simple
   shared access on Google Cloud for the crew, GPX for a chartplotter, and a printable plan.
   The build runs both halves in `docker compose` locally and as one Cloud Run service for the
   crew, exports a GPX 1.1 file validated against the
   [vendored schema](../apps/api/app/gpx/gpx.xsd) before it leaves, a CSV, and a PDF whose first
   page is the cockpit sheet ([deploy.md](deploy.md)).

## The shape of the system

```
        browser (one page, MapLibre canvas, no tile source)
                              │  same origin: /  and  /api/v1/…
                              ▼
  ┌──────────────────────────────────────────────────────────┐
  │ one container: FastAPI (WEB_DIST serves the built page)  │
  │  intake · polars · evaluate · routing · constraints      │
  │  exports (GPX/CSV/PDF) · places · limits · weather       │
  └───────────────┬──────────────────────────┬───────────────┘
                  │ SQLAlchemy               │ HTTPS, free sources
                  ▼                          ▼
        /data/app.db (SQLite)      Open-Meteo (HRRR → GFS),
                  │                NOAA CO-OPS (current, tide),
                  │ Litestream     GFS Wave (reference only)
                  ▼
        bucket: the database's WAL, replayed on cold start
```

One page, one origin, one process, one file. There is no router in `apps/web` and no second
service to deploy: the page was built to ask `/api/v1/...`, the same paths nginx proxies in the
composed stack, so the production container registers the routers under `/api` and keeps `/v1` for
callers that talk to the API directly. The map has no tile source in the stack, which is why the
repository runs offline.

## The components

| Layer | What it is | Where it lives |
| --- | --- | --- |
| Page | React 19, TypeScript, Vite, MapLibre GL JS; one `RunPage` owns the request body a plan is made from | `apps/web/src` |
| API | FastAPI on Python 3.12, every route in one transaction | `apps/api/app` |
| Storage | SQLite through SQLAlchemy; boats, sails, polar sets and points, events, legs, courses, marks and their quoted SI/NOR text, the place library, source documents, runs — plus a table each for the plan limiter and the extraction cache | `app/models.py`, `app/db.py` |
| Polars | CSV/Excel import with a header and column mapping, bilinear interpolation, clamp past the edge with `outside_range` | `app/polars.py` |
| Evaluator | A given track to a schedule: wind and current sampled per leg, a crossover table with a change margin | `app/evaluate.py` |
| Router | Isochrone frontier: 0.1 NM cells, headings 15° apart, deterministic, bounded by horizon and candidate budget | `app/routing.py` |
| Constraints | Planar local geometry over an operator's polygon file; findings with levels and positions | `app/constraints.py` |
| Intake | JSON import with strict field checks, the confirmation gate, and the capped PDF extraction | `app/intake.py`, `app/extract.py` |
| Places | Captured chart positions with a short GPX code, precision, aliases and a venue | `app/places.py` |
| Conditions | The only module that talks to a weather service; recordings are a source, not a mock | `app/weather.py` |
| Exports | GPX 1.1 validated against the vendored XSD, CSV, and a PDF whose page 1 is the cockpit sheet | `app/exports.py`, `app/pdf.py`, `app/gpxcheck.py` |
| Limits | Per address per minute, per UTC day, and a maximum course size, counted in the database | `app/limits.py` |
| Container | Two shapes from one Dockerfile: `api` for Compose, `deploy` for Cloud Run with the page and Litestream | `apps/api/Dockerfile` |

## One plan, end to end

1. **Boat and polar.** A boat profile and its sail inventory; a polar set from the seed, an import
   or an estimate. A crossover rule naming a sail the boat does not carry is refused by name.
2. **Course.** Drawn mark by mark, imported from a SI/NOR answer, or extracted from the two PDFs.
   A documented mark is placed or declared unplaceable, never dropped.
3. **Confirm.** `POST /v1/courses/<id>/confirm` turns the placed marks into a `verified` course
   version. An edit afterwards clears the confirmation; the server refuses an `official` course for
   planning, routing and export with 409.
4. **Conditions.** `GET /v1/conditions` for the point and window: wind, current and tide, each with
   its provenance. The page sends the series along with the plan, so the evaluator samples wind and
   current at each leg's start rather than holding the gun reading.
5. **Plan.** The evaluator walks the track, or the router solves it mark to mark from the previous
   leg's arrival, and each leg gets a sail and an arrival time.
6. **Check.** `POST /v1/legs/<leg>/validation` reports crossings, rounding sides and line crossings
   against the polygon file — and says so, as a warning, when no polygon file is configured.
7. **Export.** GPX, CSV and PDF from the same body that produced the schedule; a flagged leg is
   marked in the file rather than dropped.
8. **Record.** `POST /v1/runs` stores the grid, path, sail per leg and every warning, so a plan can
   be read back and exported as a document.

## Three habits that shape the code

- **Determinism.** No wall clock and no randomness in the router: headings are generated centre
  first, one node per coarse cell, and a tie goes to the first generated. The same inputs give the
  same route, which is what makes a stored run reproducible. The grid is part of the answer, not a
  hidden detail — 0.1 NM and 15° travel with the route and appear in its warnings.
- **Provenance on every number.** A series is a `Provenance` plus samples; the plan prints the
  source, mode, resolution and retrieval time, and the polar's `generic` or `estimated` confidence
  travels from the panel onto the schedule and into the PDF.
- **Refuse rather than guess.** Past the polar's edge the speed is clamped and the leg flagged;
  an all-zero wave series is refused as land rather than printed as calm; a mark the documents do
  not position is unplaced, not approximated; exceeding a limit is a message naming the setting and
  the wait, not a silent failure.

## Storage and the one writer

SQLite, not PostgreSQL: the workload is one boat and a few crew members for a few days around a
race, the data is a handful of tables, and a single file is a backup, a restore and a development
database without a server to run. The cost is one writer, and the design accepts it openly — the
deployed service pins `--max-instances=1`, because a second container would be a second writer.

Durability is two mechanisms, neither managed by a cloud provider: Litestream streams the write
ahead log to a bucket and replays it on cold start (`-if-replica-exists`, so an empty archive is not
an error), and `apps/api/scripts/backup.py` writes one dated copy a night through SQLite's own
backup API rather than `cp`, which can capture a torn page ([backup.md](backup.md)). The restore
drill in [deploy.md](deploy.md) is the part that makes either of them a backup.

Geometry is planar and local: positions are projected to nautical miles east and north of one
reference latitude, good to about a metre per mile of northing over a leg or two and wrong over a
degree. There is no PostGIS, no Shapely and no spatial index on the version 1 path; polygon holes,
self-intersection and the antimeridian belong with the chart adapters, and the module says so.

## The free-tier ledger

| Piece | Licence or allowance | What it costs here |
| --- | --- | --- |
| FastAPI, SQLAlchemy, uvicorn | MIT / MIT / BSD-3-Clause | in the image |
| React, Vite, MapLibre GL JS | MIT / MIT / BSD-3-Clause | a static bundle |
| SQLite | public domain | one file |
| Litestream | Apache-2.0 | one process beside uvicorn |
| reportlab, pypdf, xmlschema | BSD / BSD / MIT | the PDF and the GPX check |
| Cloud Run | 2M requests, 180,000 vCPU-seconds, 360,000 GiB-seconds a month, per billing account | ≈ $0 at crew scale |
| Cloud Storage (the Litestream bucket) | 5 GB free | one small object stream |
| Artifact Registry, Cloud Build | 0.5 GiB; 120 build-minutes a day | one image, one build per deploy |
| Open-Meteo, NOAA HRRR/GFS, NOAA CO-OPS, GFS Wave | free and public; each source's licence and attribution are in [weather-sources.md](weather-sources.md) | the internet bill |
| GitHub Actions | included for this repository | the gates and the image builds |

180,000 vCPU-seconds is about fifty hours of one vCPU a month, which is the number to watch rather
than requests: routing is CPU-bound, and a crew plans a handful of legs at a time. The free tier is
granted per billing account and shared with anything else on it. There is no external IPv4 charge,
unlike the VM this replaced.

One component is paid and optional: the PDF extraction path calls a model provider. It is off
unless `EXTRACTION_API_KEY`, `EXTRACTION_API_URL` and `EXTRACTION_MODEL` are set, it is capped per
document and per UTC month, and the paste-in path needs no key at all
([paid-extraction.md](paid-extraction.md)). During development nothing reaches the internet: the
stack serves recorded weather and race documents from `fixtures/`, and a recording is a `Source`
implementation rather than a mock, so the tests read it through the same parser as the live one.

## What the brief asked for that this design does not do

| Asked | Why not (yet) | Where it lives |
| --- | --- | --- |
| Read the NOR and SI from the race URL | A scraper is a per-site maintenance job, and one bad parse silently misplaces marks. The documents go in as text instead — one chat with the [published prompt](si-nor-intake.md), or the capped PDF route — and a person confirms every mark. | SCRUM-604 (Done); a site reader is not planned |
| Exclude land and restricted areas | No chart data ships. The check exists and answers honestly when unconfigured, but the page does not call it and the map does not draw its findings, so a route is optimised for speed and may cross a headland. | SCRUM-605, SCRUM-658, SCRUM-659 |
| Plan with waves | A 0.25° cell over the San Juans answers 0.0 m at every hour, which is land, not calm water. Waves are fetched and shown with a reference-only label, never steered with. | [weather-sources.md](weather-sources.md) |
| Compare a plan with a sailed track | No route has been checked against a race that was actually sailed, so "optimised" means optimised against the model, not proven faster. | SCRUM-607 |
| A public hostname and TLS | The Cloud Run URL is the unlisted address ADR 0001 asked for; a name and a certificate are a later decision. | SCRUM-668 |
| Accounts, sharing, per-crew history | One unlisted URL, no login. The service bounds itself instead: 6 plan requests an address a minute, 100 a UTC day, 500 marks a course, each refusal naming its setting — and the count is rows in SQLite, so a restart is not a fresh day. | `app/limits.py`, [deploy.md](deploy.md) |

## What would reopen a decision

- **A second writer** — a second container, a background job that writes, or more than one boat at a
  time — makes SQLite the wrong store and Postgres the next step. `--max-instances=1` is a
  consequence, not a preference.
- **A chart source** with a licence that allows redistribution turns the polygon file into real
  data, and with it the rounding-side and land checks become a gate instead of a report.
- **A crew that plans underway** ends the one-request-body design, because the page then has to hold
  a plan and reconcile edits rather than re-post it.
- **A paid data source** that shows a pass would be the first recurring bill; the free models are
  the reason a route is honest about what it cannot see.

## Where the work is tracked

The increments, their estimates and their dependency links are in epic
[SCRUM-597](https://nehes.atlassian.net/browse/SCRUM-597). Nothing in `docs/` is a plan of record;
the tracker is.
