# Architecture documents

Three design conversations produced this application. Each exists twice: the first draft, and a
`v0` revision written after the five discovery questions were answered. The `v0` pair is current;
the earlier draft is kept for the reasoning trail.

| Page | Written by | What it decides |
| --- | --- | --- |
| [chatgpt-v0-sailing_race_planner_architecture.md](chatgpt-v0-sailing_race_planner_architecture.md) | ChatGPT | Modular monolith on React, FastAPI and PostgreSQL/PostGIS with MapLibre; requirements FR01–FR26; seven-stage roadmap; provenance and confidence on every input. **Current.** |
| [chatgpt-sailing_race_planner_architecture.md](chatgpt-sailing_race_planner_architecture.md) | ChatGPT | Earlier draft of the same design, before the discovery answers. Superseded. |
| [claude-v0-Sailboat%20Race%20Planner%20Requirements%20and%20Architecture.md](claude-v0-Sailboat%20Race%20Planner%20Requirements%20and%20Architecture.md) | Claude | One free e2-micro VM with SQLite and no sign-in; four delivery phases; a fixed-track evaluator before the isochrone router; the ten-question SI/NOR extraction contract. **Current.** |
| [claude-Sailboat%20Race%20Planner%20Requirements%20and%20Architecture.md](claude-Sailboat%20Race%20Planner%20Requirements%20and%20Architecture.md) | Claude | Earlier draft of the same design. Superseded. |
| [gemini-v0-sailboat_race_routing_sail_plan_architecture.md](gemini-v0-sailboat_race_routing_sail_plan_architecture.md) | Gemini | FastAPI with React and Leaflet over SQLite/SpatiaLite; waypoint create, move and delete with `WP01..WPn` re-indexing; GPX, CSV and PDF exports; sail-change markers. **Current.** |
| [gemini-sailboat_race_routing_sail_plan_architecture.md](gemini-sailboat_race_routing_sail_plan_architecture.md) | Gemini | Earlier draft of the same design. Superseded. |

## Contracts and reference pages

| Page | What it fixes |
| --- | --- |
| [si-nor-intake.md](si-nor-intake.md) | The prompt, the ten questions and the JSON template a crew uses to turn a NOR and SI into an importable course, with the field rules, the post-import checks and the follow-up question to ask when a reply comes back wrong. |

## Where the three disagree

The documents agree on the shape of the product and differ on the stack and the build order. The
decision register in epic [SCRUM-597](https://nehes.atlassian.net/browse/SCRUM-597) records the call
for version 1 and the condition that would reopen each one, so a reader does not have to re-derive
it from three documents.

## Where the work is tracked

The same epic holds the prioritized increments, their estimates and their dependency links. Nothing
in this directory is a plan of record; the tracker is.
