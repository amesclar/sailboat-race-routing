# Sailboat race routing

A race planner for one boat at a time: give it a boat profile, a race date and a published course,
and it returns a verified course, the real wind and current for the day, an optimised route, a
time-based sail plan, and GPX plus a printable plan for the cockpit.

The first boat is a J/120 racing in the Pacific Northwest — Puget Sound, the Salish Sea and the
Strait of Juan de Fuca. The reference race is the [2026 Round the County](docs/reference-round-the-county-2026.md),
held in San Juan County over 7–8 November 2026.

**Status: documents only.** There is no code yet. The first code increment is SCRUM-602, the
repository skeleton and the real quality gates; the prioritised increments, their estimates and
their dependencies live in epic [SCRUM-597](https://nehes.atlassian.net/browse/SCRUM-597).

## What it will do

- **Boat performance** from a polar table: a generic J/120 seed first, the boat's own ORC certificate
  when it exists, both labelled with their provenance.
- **The course** from the Notice of Race and the Sailing Instructions, with a mandatory human check
  on the map before anything routes from it.
- **Conditions**: wind, current and tide from free public sources, each value carrying its source,
  mode and age — measured or archived for a past race, forecast for a near one, refused beyond the
  forecast window.
- **The route**: an isochrone solver scored on elapsed time, with land and restricted areas excluded.
- **The sail plan** as a time schedule rather than a single choice, so a sail change has to earn its
  place.
- **Deliverables**: a standards-valid GPX 1.1 file and a printable plan for the cockpit.

## Architecture, in one screen

- Python backend (FastAPI), React front end, MapLibre for the map, SQLite for storage, one small
  virtual machine running Docker Compose behind Caddy.
- Geometry in Shapely; no spatial SQL on the version 1 path.
- The official course, the crew-verified course and the optimised route are separate objects, and
  the optimised one never overwrites the other two.
- Free and public met-ocean data only.
- No accounts: an unlisted URL, per-address rate limits and a daily run cap.

The three design documents disagree in places; the decision register on epic SCRUM-597 records the
call for version 1 and what would reopen each one. The documents themselves are in [`docs/`](docs/README.md).

## Layout

```
docs/               every long document, indexed in docs/README.md
docs/fixtures/      race documents kept as test fixtures, with provenance
scripts/            rules.py, the generator and checker for the rule files
.rules/             the rule layers; the agent files are generated from them
```

## Running it

Nothing to run yet. The only command is the rules check, and it verifies that the generated rule
files match their source:

```sh
python3 scripts/rules.py check
```

## Rules

This repository follows the shared rules at [amesclar/ai-rules](https://github.com/amesclar/ai-rules),
pinned at v0.2.4 and vendored under `.rules/`. `AGENTS.md`, `CLAUDE.md`, `GEMINI.md`,
`.kiro/steering/00-project-rules.md` and `.freebuff/rules.md` are generated: change `.rules/` and run
`python3 scripts/rules.py render`, never edit the generated files by hand.

Every change has a Jira ticket, a branch from `develop` and a pull request into `develop`.
`develop` is the trunk; `master` receives releases and nothing else.
