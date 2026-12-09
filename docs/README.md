# Documentation

The pages here are the contracts, the reference race and the decisions the code is held to. None of
them is a plan of record: the tracker is.

## Architecture documents

Not in this directory any more. All of them are attached to epic
[SCRUM-695](https://nehes.atlassian.net/browse/SCRUM-695), together with
`freebuff-architecture-refactor.md`, the review that produced it. Their conclusions live in the
tracker, which is the plan of record; this directory keeps only what the code is held to.

## Contracts and reference pages

| Page | What it fixes |
| --- | --- |
| [si-nor-intake.md](si-nor-intake.md) | The prompt, the ten questions and the JSON template a crew uses to turn a NOR and SI into an importable course, with the field rules, the post-import checks, the place library that turns a named mark into a captured coordinate, the server-side rule that every documented mark is placed or declared unplaceable, and the follow-up question to ask when a reply comes back wrong. |
| [gpx-import.md](gpx-import.md) | The GPX course import (SCRUM-747 measured it, SCRUM-736 built it): what the five fixtures actually contain, which elements are read and in what precedence, how several segments and repeated points become one course, the naming and note rules, the 2 MiB and 100-point limits, every refusal, why the file is not schema-validated, the control beside the sample course, and the courses a leg keeps — listed in the modal with select and delete, stored from an upload or a confirmation (SCRUM-766) — with the fixtures and their checksums at `apps/web/src/fixtures/gpx`. |
| [navigation-notice.md](navigation-notice.md) | The sentence the page and both GPX files carry about a plan (SCRUM-823): that a planned route is a suggestion and not a navigation instruction, both renderings of it and why they differ, and per source why public charts and forecast models cannot be sailed by. |
| [manual-checks.md](manual-checks.md) | The checks only a person's eyes can make, and how to keep them honest: which port serves what (`./dev up` on 5173, `./dev stack` on 8080 and rebuilt after a pull), why the badge names the repository rather than the bundle, and   one section per recent change — the SCRUM-745, 788 and 819 pass over the map, SCRUM-735's zoom and compass, SCRUM-823's notice, SCRUM-843's time cursor, SCRUM-830's printed plan, SCRUM-738's chart readout, SCRUM-839's saved plans, SCRUM-817, SCRUM-812, the am-I-testing-this-commit checklist (SCRUM-868), `./dev checks` for a copy with `✅ / ❌` prefilled (SCRUM-870), and the standing pass before a release cut (SCRUM-826). The browser suite that takes them over is SCRUM-827. |
| [saved-plans.md](saved-plans.md) | Saved plans (SCRUM-839): the decision that a plan freezes its numbers and its provenance together in one new `saved_plans` row rather than re-evaluating on open, the API's six routes and three exports, why an anonymous save is named for its start, why the work path counts against the planning budget, what opening one does to the chart and the form, why editing makes a new plan instead of rewriting this one, and what the ticket deliberately leaves out (accounts, sharing, comparison, version history). |
| [route-validation.md](route-validation.md) | The route check on the chart (SCRUM-659): the panel beside the map that lists every blocking finding and warning with the API's code and words, the markers at the positions the API names, the painted stretches of the drawn route (blocking red, warnings amber, blocking wins a stretch), the deliberate Check press that names a stored, confirmed course and sends the drawn marks, why `checked_against: null` prints the API's own sentence and never reads as clear, and what the screen deliberately does not do (gate an export, re-check in the background). |
| [chart-readout.md](chart-readout.md) | The chart's conditions without a plan (SCRUM-738): the place it reads (the start mark once a course is drawn, the chart's centre while none is) and the hour the time bar names, the four values with their source, mode and age, why the nearest sample is shown rather than an interpolation, the six-hour window, what a refusal says and what Try again does, and what the readout is not — the plan's samples, the layer control (SCRUM-709) or the plan's clock (SCRUM-843). |
| [paid-extraction.md](paid-extraction.md) | The capped API path from a race's PDFs to the same SI/NOR document: the provider settings, the cost per race, the document-hash cache, the two caps, every refusal and what is not verified yet. |
| [reference-round-the-county-2026.md](reference-round-the-county-2026.md) | The reference race the planner is measured against: Margaret II's PHRF 2 and ORC 3 lines, the day scores, the scoring rules, the comparison caveats and the provenance of the results pages. |
| [weather-core.md](weather-core.md) | The seam with the shared `weather-core` package (SCRUM-699): what the package owns and what a consumer may not put in it, what the planner still decides (models, stations, windows, provenance, cache and spend), how a pin bump is made and what `tools.lock` does not cover, the two-clients/two-budgets consequence, and where the source list is owned. |
| [weather-sources.md](weather-sources.md) | Where wind, current, tide and waves come from, each source's resolution, archive depth and licence, the window rules, what the API refuses to call data, how the plan samples wind and current leg by leg, and what the shared `weather-core` package owns versus what the planner still decides (SCRUM-693) — with the 2026-11-03 model change, HRRR's survival and the archive boundaries re-checked live (SCRUM-688), and the crew's own choice of wind model — the list it comes from, the refusal that names a chosen model and where the choice is recorded (SCRUM-842). Checked 2026-12-07. |
| [print-plan.md](print-plan.md) | The printed plan (SCRUM-830): the print view's picture — the chart canvas plus the marks, sail changes and weather glyphs projected onto it — the per-mark list and the schedule's own tables, why the copy is a licensed redistribution and so refuses Esri and Google by name, the picture's real resolution, and what the print deliberately is not (a server-side map, a vector chart, a page-size picker). |
| [plan-timeline.md](plan-timeline.md) | The plan's clock (SCRUM-843): the time cursor over the shown plan, which reading comes from the leg's own sample and which from the fetched wave series, why nothing is interpolated between legs, how the boat walks the drawn track and what the ribbon draws, what a scrub deliberately does not fetch, and what it does not do at all (animation, grid overlay, model choice). |
| [router.md](router.md) | The isochrone router: the time-stepped frontier, the cone of headings and the polar boatspeed with the current added as a ground vector, the cell that keeps the first arrival, the horizon and the caps that bound the search, the route solved mark to mark with a sail plan per leg (SCRUM-644, SCRUM-867), the route saved as a run, every refusal, and what is left to SCRUM-605. |
| [backup.md](backup.md) | What copies the planner's database, by shape: the Litestream replica in the deployed Cloud Run service, whose restore lives in [deploy.md](deploy.md), and the dated copy `scripts/backup.py` makes on a long-lived host from SQLite's own backup API — with its cron entry, what a copy carries, and a restore drill that has not been run yet. |
| [fixtures/southern-sound-series-2026-2027/README.md](fixtures/southern-sound-series-2026-2027/README.md) | The first course fixtures: the 2026–2027 Southern Sound Series NOR and SI, with retrieval date, checksums, and what the SIs settle for the planner. |
| [deploy.md](deploy.md) | Where the planner runs: one Cloud Run service in `route-planner-516903`, the one container that serves the page and the API, Litestream and its bucket, the project setup, the build and deploy commands, the restore drill, the cost to watch, and what is deliberately manual. |
| [rules/](rules/README.md) | The rule files, for a person: one generated page per rule file, each carrying the rules an agent reads plus the explanation kept out of the machine copy (SCRUM-751). The rule files themselves are `.rules/stack.md` and its layers; a page here is rebuilt by `python scripts/rules.py render` and `rules check` fails when one is stale. |

## Releases

| Page | What it fixes |
| --- | --- |
| [release.md](release.md) | Where the notes live (`docs/release-notes/<X.Y.Z>.md`), the rule that every merge into `develop` moves the patch digit (SCRUM-894), why the tag is `v<X.Y.Z>-<hash>`, the steps from a `develop` slice to a tagged `master`, and the `Review:` line every release carries. |
| [release-notes/0.1.17.md](release-notes/0.1.17.md) | The chart draws the line the router solved instead of a chord between the marks, and the time cursor's boat walks it (SCRUM-921). |
| [release-notes/0.1.16.md](release-notes/0.1.16.md) | A six-mark, 4.79 nm course in recorded San Francisco Bay water, whose second leg crosses Alcatraz and a shoal, so the straight chords and the routed line can be compared in seconds (SCRUM-916). |
| [release-notes/0.1.15.md](release-notes/0.1.15.md) | The planning modal's bar is pinned above the footer, so the three ticks and **Plan the leg** stay on screen; the body is the only part that scrolls (SCRUM-911). |
| [release-notes/0.1.14.md](release-notes/0.1.14.md) | The rule copy is at `v0.2.16`: a feedback report's tickets hang off it, the front page states its architecture decisions, and the Rules section names the tag the copy carries (SCRUM-905). |
| [release-notes/0.1.13.md](release-notes/0.1.13.md) | The rules tool is generator 0.2.1, so the copy can take `v0.2.14` and above; the pinned ref stays at `v0.2.13` for this merge (SCRUM-903). |
| [release-notes/0.1.12.md](release-notes/0.1.12.md) | The crew's choice of forecast model gets the manual check SCRUM-842 shipped without: the list, the explanation, the refusal that names the model, and where the choice reads afterwards (SCRUM-902). |
| [release-notes/0.1.11.md](release-notes/0.1.11.md) | The rule copy is at `v0.2.13` instead of `v0.2.10`, and every rendered copy is refetched; `v0.2.14` and above wait for generator `0.2.1` (SCRUM-850). |
| [release-notes/0.1.10.md](release-notes/0.1.10.md) | Three manual checks name what the page has: the dial-size clause is gone, and the suggestion notice and **Plan the leg** have their places (SCRUM-852). |
| [release-notes/0.1.9.md](release-notes/0.1.9.md) | `docs/release.md` puts its `0.1.0` paragraph in the past tense and stops saying the page posts plans rather than routes (SCRUM-689). |
| [release-notes/0.1.8.md](release-notes/0.1.8.md) | The SI/NOR intake page says the capped API path shipped, because it did: the page reads the PDFs at `/api/v1/documents/extract` and the paste-in is the fallback (SCRUM-686). |
| [release-notes/0.1.7.md](release-notes/0.1.7.md) | No page names a region the service does not run in: ADR 0002's URL suffix and its custom-hostname clause name `us-central1`, and the reason there is no hostname is that version 1 does not need one (SCRUM-685). |
| [release-notes/0.1.6.md](release-notes/0.1.6.md) | Every manual test plan opens with one copy-paste start block — the commands, then the traps to rule out — printed ahead of the steps by `./dev checks` (SCRUM-899). |
| [release-notes/0.1.5.md](release-notes/0.1.5.md) | No disabled control names a Done ticket: the model selector's title names the overlay control it waits on (SCRUM-740). |
| [release-notes/0.1.4.md](release-notes/0.1.4.md) | A stated rounding side steers the isochrone route: a constrained mark is passed on the side the course asks for, the marks without a side are named, and the route check agrees (SCRUM-759). Under the rule that every merge moves the patch digit (SCRUM-894), with the notes of the four merges before it. |
| [release-notes/0.1.3.md](release-notes/0.1.3.md) | The day 2 Round the County course joins the import fixtures at 14 marks and 11 keep-to-starboard, and the day 1 short-course mark stops claiming a side its table never gave (SCRUM-898). |
| [release-notes/0.1.2.md](release-notes/0.1.2.md) | A GPX note that names a rounding side now sets it, so an imported course arrives with its "keep to starboard" marks constrained; the Round the County day 1 course joins the import fixtures (SCRUM-895). |
| [release-notes/0.1.1.md](release-notes/0.1.1.md) | The version policy: every merge into `develop` moves the patch digit and brings its notes, so this merge is `0.1.1`, and a release tags the version `develop` carries (SCRUM-894). |
| [release-notes/0.1.0.md](release-notes/0.1.0.md) | First release: chart shell, route planning modal and results drawer, fixed-track evaluator and isochrone router, nautical chart layers, weather glyphs, SI/NOR intake, validation, units preference, place library, polar import, build stamp — and the `VERSION` bump from `0.0.0` to `0.1.0` (SCRUM-715). |

## Decisions of record

| Page | What it settles |
| --- | --- |
| [adr/0001-v1-decisions.md](adr/0001-v1-decisions.md) | The version 1 stack and planning semantics: the epic's decision register as a table, the four answers of 2026-12-05 (elapsed time, one plan per leg, the crew confirms the start, UTC storage with the zone pinned per fixture), and the condition that reopens each call. Its Hosting row is superseded by ADR 0002. |
| [adr/0002-cloud-run-hosting.md](adr/0002-cloud-run-hosting.md) | Hosting: one Cloud Run service in `route-planner-516903`, one container, SQLite replicated to a bucket by Litestream and restored on cold start — superseding ADR 0001's e2-micro with Caddy — with what it removes, what it adds and what would reopen it. |
| [adr/0004-depth-against-draft.md](adr/0004-depth-against-draft.md) | Water depth against the boat's draft (SCRUM-845): the source (NOAA ENC DEPARE, public domain, MLLW, 1:12,000–1:22,000), the 1 km grid aligned with the land grid and the offline build from the committed recording, the threshold kept out of the file as draft × 3, the decision to fail closed inside the recording's box and to have no jurisdiction outside it, the three recorded boxes with their own days (SCRUM-914 adds Admiralty Inlet and Puget Sound), and the alternatives CUDEM, CHS NONNA and GEBCO with what each would cost. |
| [route-planner-layout.md](route-planner-layout.md) | The route planning modal reviewed twice: the fourteen notes of the four screenshots on SCRUM-856 (SCRUM-881) and the six notes of the annotated wireframe read on 2026-12-09 (SCRUM-882), each with its answer and size — from the copy fixes and the removal of the SI/NOR pane and of the manual wind and current boxes to the boat row of three ways and the plan button in the readiness bar — the one-column layout those answers give, its [wireframe](route-planner-mockup.svg) and the commit that holds the earlier one, and what each change costs. Built in SCRUM-892, except note 9's removals (the wind and current boxes stay until SCRUM-891) and the class search of note 13, which is SCRUM-889. |
| [adr/0003-two-repos-and-a-pinned-weather-package.md](adr/0003-two-repos-and-a-pinned-weather-package.md) | Where shared weather code lives: the package in wind-map, the planner consuming a tag pinned in `pyproject.toml`/`uv.lock`, each application keeping its own policy, and the alternatives weighed (monorepo, third repository, runtime call, copy-and-pin, shared store) with what would reopen each. |

## What the earlier documents settled

The attached documents agree on the shape of the product and differ on the stack and the build
order. The
decision register in epic [SCRUM-597](https://nehes.atlassian.net/browse/SCRUM-597) records the call
for version 1, the four further answers given on 2026-12-05, and the condition that would reopen
each one, so a reader does not have to re-derive it from three documents.

## Where the work is tracked

The same epic holds the prioritized increments, their estimates and their dependency links. Nothing
in this directory is a plan of record; the tracker is.
