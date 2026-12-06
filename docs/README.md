# Documentation

Three design conversations produced this application. Each exists twice: the first draft, and a
`v0` revision written after the five discovery questions were answered. The `v0` pair is current;
the earlier draft is kept for the reasoning trail. A fourth page answers the same brief from the
delivered code, so it describes the architecture the repository chose rather than one it might.

## Architecture documents

| Page | Written by | What it decides |
| --- | --- | --- |
| [chatgpt-v0-sailing_race_planner_architecture.md](chatgpt-v0-sailing_race_planner_architecture.md) | ChatGPT | Modular monolith on React, FastAPI and PostgreSQL/PostGIS with MapLibre; requirements FR01–FR26; seven-stage roadmap; provenance and confidence on every input. **Current.** |
| [chatgpt-sailing_race_planner_architecture.md](chatgpt-sailing_race_planner_architecture.md) | ChatGPT | Earlier draft of the same design, before the discovery answers. Superseded. |
| [claude-v0-Sailboat%20Race%20Planner%20Requirements%20and%20Architecture.md](claude-v0-Sailboat%20Race%20Planner%20Requirements%20and%20Architecture.md) | Claude | One free e2-micro VM with SQLite and no sign-in; four delivery phases; a fixed-track evaluator before the isochrone router; the ten-question SI/NOR extraction contract. **Current.** |
| [claude-Sailboat%20Race%20Planner%20Requirements%20and%20Architecture.md](claude-Sailboat%20Race%20Planner%20Requirements%20and%20Architecture.md) | Claude | Earlier draft of the same design. Superseded. |
| [gemini-v0-sailboat_race_routing_sail_plan_architecture.md](gemini-v0-sailboat_race_routing_sail_plan_architecture.md) | Gemini | FastAPI with React and Leaflet over SQLite/SpatiaLite; waypoint create, move and delete with `WP01..WPn` re-indexing; GPX, CSV and PDF exports; sail-change markers. Superseded as the stack, kept as the waypoint interaction design. |
| [gemini-sailboat_race_routing_sail_plan_architecture.md](gemini-sailboat_race_routing_sail_plan_architecture.md) | Gemini | Earlier draft of the same design. Archived. |
| [ai-crit-v0.md](ai-crit-v0.md) | Buffy | The same brief answered from the delivered code: the five questions as the build settled them, the components, one plan end to end, the storage and its one writer, the free-tier ledger, and a table of what the brief asked for that is not built with the ticket that owns each. A description, not a proposal. |
| [ai-crit-doc.md](ai-crit-doc.md) | The owner | The original brief: the inputs, the outputs, the intended users and the instruction to propose an open-source or free-tier architecture. Archived context for why the three documents exist. |

## Contracts and reference pages

| Page | What it fixes |
| --- | --- |
| [si-nor-intake.md](si-nor-intake.md) | The prompt, the ten questions and the JSON template a crew uses to turn a NOR and SI into an importable course, with the field rules, the post-import checks, the place library that turns a named mark into a captured coordinate, the server-side rule that every documented mark is placed or declared unplaceable, and the follow-up question to ask when a reply comes back wrong. |
| [paid-extraction.md](paid-extraction.md) | The capped API path from a race's PDFs to the same SI/NOR document: the provider settings, the cost per race, the document-hash cache, the two caps, every refusal and what is not verified yet. |
| [reference-round-the-county-2026.md](reference-round-the-county-2026.md) | The reference race the planner is measured against: Margaret II's PHRF 2 and ORC 3 lines, the day scores, the scoring rules, the comparison caveats and the provenance of the results pages. |
| [weather-sources.md](weather-sources.md) | Where wind, current, tide and waves come from, each source's resolution, archive depth and licence, the window rules, what the API refuses to call data, and how the plan samples wind and current leg by leg. Checked 2026-12-05. |
| [router.md](router.md) | The isochrone router: the time-stepped frontier, the cone of headings and the polar boatspeed with the current added as a ground vector, the cell that keeps the first arrival, the horizon and the caps that bound the search, the route solved mark to mark with one sail per leg (SCRUM-644), the route saved as a run, every refusal, and what is left to SCRUM-605. |
| [backup.md](backup.md) | What copies the planner's database, by shape: the Litestream replica in the deployed Cloud Run service, whose restore lives in [deploy.md](deploy.md), and the dated copy `scripts/backup.py` makes on a long-lived host from SQLite's own backup API — with its cron entry, what a copy carries, and a restore drill that has not been run yet. |
| [fixtures/southern-sound-series-2026-2027/README.md](fixtures/southern-sound-series-2026-2027/README.md) | The first course fixtures: the 2026–2027 Southern Sound Series NOR and SI, with retrieval date, checksums, and what the SIs settle for the planner. |
| [deploy.md](deploy.md) | Where the planner runs: one Cloud Run service in `route-planner-516903`, the one container that serves the page and the API, Litestream and its bucket, the project setup, the build and deploy commands, the restore drill, the cost to watch, and what is deliberately manual. |

## Releases

| Page | What it fixes |
| --- | --- |
| [release.md](release.md) | Where the notes live (`release-notes/<X.Y.Z>.md`), why the tag is `v<X.Y.Z>-<hash>`, the steps from a `develop` slice to a tagged `master`, the `Review:` line every release carries, and the trigger for the first release, `0.1.0`. |

## Decisions of record

| Page | What it settles |
| --- | --- |
| [adr/0001-v1-decisions.md](adr/0001-v1-decisions.md) | The version 1 stack and planning semantics: the epic's decision register as a table, the four answers of 2026-12-05 (elapsed time, one plan per leg, the crew confirms the start, UTC storage with the zone pinned per fixture), and the condition that reopens each call. Its Hosting row is superseded by ADR 0002. |
| [adr/0002-cloud-run-hosting.md](adr/0002-cloud-run-hosting.md) | Hosting: one Cloud Run service in `route-planner-516903`, one container, SQLite replicated to a bucket by Litestream and restored on cold start — superseding ADR 0001's e2-micro with Caddy — with what it removes, what it adds and what would reopen it. |

## Where the three disagree

The documents agree on the shape of the product and differ on the stack and the build order. The
decision register in epic [SCRUM-597](https://nehes.atlassian.net/browse/SCRUM-597) records the call
for version 1, the four further answers given on 2026-12-05, and the condition that would reopen
each one, so a reader does not have to re-derive it from three documents.

## Where the work is tracked

The same epic holds the prioritized increments, their estimates and their dependency links. Nothing
in this directory is a plan of record; the tracker is.
