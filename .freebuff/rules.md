<!-- GENERATED FILE. Do not edit by hand. -->
<!-- Source of truth: the .rules/ layers (core at https://github.com/amesclar/ai-rules v0.2.4, stack python-react, then group and local).
     Change a rule there, then run: python scripts/rules.py render -->

# Project rules for AI coding tools

You must follow every rule below for every task, without waiting to be asked. Every agent tool this
repository supports reads the same generated body.

---
<!-- from .rules/core/01-git.md -->

<!-- rule: git -->
# Git, tickets and branches

Stack-blind: these hold whatever the language, the framework or the tracker. A repository fills the
placeholders from `rules.json`; it does not rewrite them.

- **A ticket first.** Every change — code, documentation, configuration and these rule files — has a
  ticket in Jira. If it has none, create one with a story point estimate before you create the branch.
- **"Create ticket to …" means plan, not do.** Create it with a thorough plan — scope, steps, decisions
  needed, tests, acceptance criteria and an estimate — and put the same plan in your reply. Creating the
  ticket, its links and its child tickets is allowed; questions about unclear scope go in the reply.
- **Then wait for direction.** Do not implement, branch or change files for that ticket until the user
  explicitly says to proceed (for example "implement SCRUM-123" or "go ahead").
- **Name the owning repository in the tracker's system field.** A ticket carries the repository its change
  lands in, in the field the tracker keeps for it (`System` in Jira), and the value is one the field
  already offers. Read the field's options before the write: if the owning repository has no option,
  stop, say which option is missing and which repository needs it, and leave the field unset. Do not
  invent the option, create it, substitute a near match or fall back to a retired one; a person adds the
  option in the tracker's field configuration first, and the value is set once it exists.
- **The value comes from the ticket, not from the checkout.** The repository is the one that owns the code
  the ticket changes; the repository the working copy happens to be is not evidence of it.
- **The ticket appears in the branch, the commit and the pull request.** The project key is
  `SCRUM`.
- **Branch naming:** `feature/SCRUM-123-<description>` or `fix/SCRUM-123-<description>`,
  created from an up-to-date `develop`.
- **Commit messages:** `SCRUM-123: <summary>` — the key, a colon, then what changed.
- **Pull request titles:** `[SCRUM-123] <summary>`.
- **Every change goes on a branch** and is merged through a pull request. Never commit directly to
  `develop` or `master`, not even for a one-line or rules-only change. If you notice uncommitted
  work on either branch, create the branch first and commit there.
- **Nothing is complete until the required checks pass.** Merge only when every check branch protection
  requires is green: rules check. Do not use an administrator bypass; if a bypass seems necessary,
  ask.
- **Mark the ticket done when the checks pass,** before the merge. Skip a ticket that is already done,
  and do not mark one done when the pull request only partly delivers it — comment why instead. If a check
  fails afterwards or the pull request is closed unmerged, move the ticket back and say why.
- **Record the merge hash.** Right after the merge, comment on the ticket:
  `Merged PR #<n> into <target> as <short-hash>`, where the hash is the merge commit on the target branch,
  not the branch commit.
- **Delete the branch after its merge,** locally and on the remote, as part of completing the merge. Do
  not wait to be asked. Verify first that it is fully merged (`git merge-base --is-ancestor`, then
  `git branch -d`, never `-D`); if the check fails, report it and ask instead of forcing.
- **Stacked pull requests:** retarget the dependent pull request to `develop` before deleting the branch
  it was based on, or the merge closes it.
- **Never delete** `develop` or `master`.
- **Estimate every ticket** with Fibonacci story points (1, 2, 3, 5, 8, 13) when you create it, and
  estimate a ticket you pick up that has none. Line count is an anchor, not the definition: weigh
  complexity, uncertainty and work that is not code. Split anything above 8 points.
- **Give the estimate a rationale:** one line at the end of the description,
  `Estimate: <n> points. <why>.`
- **Create an epic when a ticket is split** into two or more tickets and no existing epic covers the
  work: unpointed, titled for the outcome, listing every child with its estimate, the scope boundary and
  what is out of scope. Set the parent on every resulting ticket, the spike included; a `Relates` link
  between the pieces does not replace it. A fitting epic wins — use it rather than making another, but do
  not force pieces into an unrelated epic to avoid creating one.
- **Dependencies are links, not prose.** When one ticket cannot start or finish before another, link them:
  `Blocks` when one must be done first (the blocker points at the blocked ticket, which then "is blocked
  by" it), `Relates` for loose or parallel connections. Hierarchy is the parent field, not a link.
- **Check the blockers first.** When you pick up a ticket, read its "is blocked by" links; if a blocker
  is not done, say so before starting and ask how to proceed.
- **Say what you unblocked.** When you finish a ticket, name the tickets it blocked in your summary.

---
<!-- from .rules/core/02-tests.md -->

<!-- rule: tests -->
# Tests and gates

The policy here is stack-blind. Which command runs is the stack profile's business: this file says
"your gates", the profile says which command they are, and a stack is named in one place only.

- **Tests ship with the change.** Create or update unit tests for every functional code change without
  waiting to be asked.
- **A task is complete only when the declared gates run and exit 0.** No gates, no completion: a
  repository whose gate commands are unknown is not finished, whatever the code looks like.
- **Run the same checks CI runs before you push.** The commands come from the stack profile
  (`.rules/stack.md`), not from memory.
- **Branch protection is the enforcement.** `develop` and `master` require the checks to pass;
  do not push through them and do not use an administrator bypass without asking.
- **Fix findings; do not hide them.** Never make a check pass by disabling it, lowering a coverage
  threshold or adding a blanket suppression. A suppression needs a one-line reason next to it, in the
  code or the config.
- **Coverage thresholds ratchet up.** Each coverage gate a profile declares in its `coverage-gates`
  line sits at that gate's measured baseline rounded down, so it fails on a drop instead of tolerating
  one. The threshold is that gate's own parameter in `rules.json` — `backend_coverage` for a declared
  backend gate, `frontend_coverage` for a declared frontend gate — and a copy sets only the gates it
  has: no frontend gate, no `frontend_coverage`, and no sentence here claiming one. Raise a threshold
  with the release in which the baseline rises above it; lower one only with a linked ticket that
  states why, and record the new numbers in that release's notes.
- **One source, generated files.** A value that appears in more than one file is generated from one
  source, and a test fails when a generated file drifts. Do not edit a generated file by hand; change the
  source and regenerate.
- **A how-to is a skill, a what is a rule.** A reusable workflow (a skill, a runbook) explains how to do
  something and stays tool-neutral; a rule says it must be done. Keep the two consistent, and never put
  the same command in both places with different flags.
- **A profile that names no gates cannot satisfy this rule,** and there is no profile that can excuse it.

---
<!-- from .rules/core/03-docs.md -->

<!-- rule: docs -->
# Documentation

- **Documentation moves with the code.** Update the documentation in the same change, before or alongside
  the code, never afterwards.
- **The requirements record is live.** A capability that arrives, changes or leaves gets its requirement
  written down in the project's requirements file, naming the ticket that did it. The section titles are
  fixed by the repository's documentation rule: a new capability joins the matching group rather than
  adding a group.
- **Never complete a change of scope or of a technical dependency without the documentation for it.**
- **The front page stays a front page.** The README says what the project is, shows it, maps its
  architecture and links to the detail; longer material lives in `docs/`, whose index lists every page,
  and every relative link and image path resolves. The repository's documentation rule names the pages
  and the size limit.

---
<!-- from .rules/core/04-review.md -->

<!-- rule: review -->
# Release review

What the periodic deep review is, when it runs and what it must leave behind. It is not a release gate:
CI gates the release, the review produces tickets.

- **Every release is reviewed automatically.** The gates already run the documented tests, the linters,
  the dependency audits and the image scan; the review adds no blocking step to that list.
- **The deep review runs on a cadence:** every minor release, and any patch that touches dependencies,
  authentication or the content security policy. A handful of times a year.
- **Never by version parity.** An even-numbered patch is not structurally different from an odd one, and
  gating on parity would skip exactly the releases that change dependencies.
- **Between releases,** dependency updates and a periodic audit pass cover drift; the deep review is
  about structure, not advisories.
- **Documentation:** the documentation tests are green, the front page is inside its size limit and names
  only files that exist, every documentation page is still true, and nothing points at a file, route or
  setting that has gone.
- **Dependencies:** every audit is clean or every finding has a ticket; the dependency queue has been read
  and anything stale was merged or closed with a reason.
- **Maintainability on five axes.** *Size* — every source file under about 400 lines (list the
  largest); *duplication* — a helper used twice is shared, not copied; *coupling* — a module's imports
  stay inside its layer, and a service does not reach into the web layer; *coverage and tests* — the gates
  are at or above the measured baseline and no test only asserts a mock; *churn* — the files changed most
  often since the last minor are the ones worth splitting next.
- **Security and configuration:** headers on every response, every exception still justified in a
  comment, rate limits on the proxied endpoints, no secret in the repository or in a client bundle, and
  the deployed service still reporting its configured keys.
- **Record the outcome in one line, in the release notes,** and open every ticket it names before the
  release is tagged:

  ```
  Review: YYYY-MM-DD — clean
  Review: YYYY-MM-DD — follow-ups SCRUM-123, SCRUM-124
  ```

  A clean review says so; it never leaves the line out.
- **Read the override list.** Once a quarter, read every override in `rules.json`; an override nobody can
  explain any more is a rule waiting to be written upstream or dropped.

---
<!-- from .rules/core/05-release.md -->

<!-- rule: release -->
# Releases and versions

- **One source for the version.** A `VERSION` file holds plain semver `MAJOR.MINOR.PATCH` with no `v`.
  Nothing else is the version.
- **Keep the manifests in sync with it** using the mechanism the stack profile names. A test fails when
  they disagree, and the version is never hardcoded in code or markup: the build reads the file.
- **Release notes for every release,** one file per version, covering features, fixes, performance and
  rules, committed with the version bump. A release whose notes are missing is not a release.
- **Tag from the release branch,** `v` plus the contents of `VERSION`, with the notes as the tag message.
- **Dependency updates ride the next release.** They merge into `develop` like any other change, and
  `develop` deploys nothing.
- **A security fix may go straight to production:** cherry-pick the bump onto a
  `fix/SCRUM-123-<description>` branch from `master`, open the pull request against
  `master`, and cut a patch release so the image tag and the health endpoint stay traceable.
- **Dependency updates are scheduled, grouped and reviewed:** a weekly bot opens pull requests against
  `develop`, routine minor and patch bumps grouped per ecosystem, a major version on its own. The queue is
  read at review time rather than left to age.
- **Deploys are deliberate.** Nothing deploys `develop` automatically; a release is the only routine way
  production changes. A deploy from anywhere else is asked for by name, and the repository's deployment
  rule says where that is allowed.

---
<!-- from .rules/stack.md (python-react) -->

<!-- profile: python-react -->
<!-- coverage-gates: backend_coverage -->
# Stack profile: python-react (FastAPI and React, one repository)

`apps/api` is a FastAPI service on Python 3.12, locked with uv (commit `uv.lock`, install with
`--frozen`). `apps/web` is React 19 with TypeScript, built by Vite, styled with Tailwind CSS 4, and
the map is MapLibre GL JS.
`compose.yaml` runs both beside a fixtures service that serves `docs/fixtures` and `fixtures/`,
so the stack needs no network.

Storage is SQLite through SQLAlchemy (`2.1.10`), opened by `app/db.py` from `DATABASE_URL`. It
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

Two tables are seeded. The **generic J/120** comes from WindRegatta's class page, imported
2026-12-05, sampled at its angular rows over 4–20 kt and 52–150°; its 24 kt column is left out on
purpose — every value in it jumps by about two knots over the 20 kt column and its run angle steps
back ten degrees, so it reads like a different run or an extrapolation. It carries `generic` as its
confidence and the ORC rating 1.1772 beside it, and it is never presented as a certificate. The
**parametric estimate** borrows that shape and scales it by √(LWL / 10.8 m) with LWL = 0.90 LOA: the
first version multiplied hull speed by a hand-picked fraction per angle and came out 30–40% slow
against the class polar, so it was replaced rather than shipped slow. It is labelled `estimated`
wherever it appears.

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

`app/routing.py` answers a different question from the evaluator: not "when would this track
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
  tests hold.
- **The field is held over the course.** `HeldField` is one reading everywhere; `SeriesField` samples
  a fetched forecast in time but not in place, and both say which they are, in `field` and in the
  warnings. No gridded wind or current product is built yet.

`POST /v1/legs/<leg>/routes` takes a confirmed course, one polar and the conditions, solves it mark
to mark — one leg per mark pair, each from the arrival of the leg before it, with one sail per leg
from the crossover table and its change penalty — and stores the answer as a run whose `pins` carry
the grid, the path, the sail of each leg and every warning. The legs carry the plan's `WP01..WPn`
labels, so a mark is named the same way on the map and in the files. The router does not check
legality —
land, shoals, restricted areas, rounding sides and the start and finish lines are SCRUM-605's
validation route — and it does not plan: the plan walks the posted course mark to mark.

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

**The polygons are an operator's file, not a chart.** `CONSTRAINTS_PATH` names one JSON document —
`{"source", "retrieved_at", "obstacles": [{"name", "kind", "ring"}]}`, each ring closed and each
point `[latitude, longitude]`, each kind `land`, `shoal` or `restricted`. A file that does not match
that shape is refused by field. The only polygon file in the repository is the synthetic set in
`apps/api/tests/fixtures/obstacles.json`, labelled as invented, and the OSM seamark and NOAA ENC
adapters are SCRUM-658. With the setting unset the check still answers about the marks and the
lines, and warns that shoals and restricted areas were not read; it never reports clear water it
did not look at.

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
this grid rather than just "land" and why SCRUM-658 still matters.

**Findings, not a verdict.** Each finding carries `level` (`blocking` or `warning`), a code, a
message and the position on the chart it is about, so a screen can mark the place rather than print
a paragraph: `crosses_land`, `crosses_shoal`, `enters_restricted_area`, `wrong_rounding_side`,
`mark_not_rounded`, `line_not_crossed`, `line_already_passed`, `line_crossed_backwards`,
`line_without_course`, and the warnings `rounding_not_stated`, `shoals_not_checked` and
`land_not_checked`. A mark is
rounded when the route passes within `ROUNDING_RADIUS_NM` (0.05 NM, about 90 m) of it and on the
named side, computed as the sign of the cross product of the nearest segment and the mark.

**The geometry is planar and local.** Points are projected to nautical miles east and north of one
reference latitude, which is good to about a metre per mile of northing over a leg or two and wrong
over a degree. Polygon holes, self-intersection, the antimeridian and a spatial index are not
handled; they belong with the chart adapters, and the module says so. The response carries locations
but **the screen does not yet draw them** — the map side of "flagged on the map" is SCRUM-659.

**Nothing invalid reaches the plotter.** `xmlschema` moved from the development group to a runtime
dependency at the same pin (4.3.2), the GPX 1.1 schema is shipped at `app/gpx/gpx.xsd` with its
provenance and checksum beside it, and `app/gpxcheck.py` validates both GPX documents before they
are returned — a document that breaks the schema is a 422 naming the schema's own reason. The two
files are now distinct: `/plans/gpx` on a leg is the official course and `/routes/gpx` is the
route through the solved points, and each says in its track description which one it is.

## Conditions

`apps/api/app/weather.py` is the only place that talks to a weather service. `GET /v1/conditions`
asks Open-Meteo for hourly wind — HRRR at 3 km first, GFS at 0.11° when HRRR has no answer, and the
switch is a warning rather than a silent fallback — and NOAA CO-OPS for harmonic current predictions
(the two nearest stations within 20 nm, blended as vectors) and the tide at Friday Harbor above
MLLW. Waves come from the 0.25° GFS Wave grid and are shown for reference only.

Three rules shape the code:

- **A series is a `Provenance` plus samples.** `source`, `mode`, `detail`, `resolution_km` and
  `retrieved_at` travel with every number; `age_hours` is computed when the body is built. The modes
  are `forecast`, `archived` and `prediction` — there is no `measured`, because none of these
  sources measures anything, and an archived model hour is a reconstruction, not an observation.
- **Windows are refused, not approximated.** At most 7 days; the archive starts 1940-01-01; the
  horizon is 16 days; a window that straddles now is refused because one body cannot carry two
  modes. Every refusal names the rule it broke.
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
carrying the brand, the copied version badge, a location search, the weather-layer toggle and the model
selector; a time bar of forecast steps along the bottom; and a right-hand drawer holding the
results — the schedule, its warnings and the exports.

**The chart is the landing page.** Both surfaces start closed: the crew lands on the map with its
wind, current and waves, and chooses from there — **Route planning** opens the modal where a plan is
set up, **Panels** opens the results drawer. Both are `inert` while closed, so a keyboard cannot
reach a surface nobody can see, and each has its own close control. The two are never open together.

**The search, the layer toggle, the model selector and the forecast steps are placeholders.** They
render disabled and say why, because the shared weather series is SCRUM-693 and the glyphs a map key
would describe are SCRUM-697 — so the shell carries no key at all rather than inventing a scale. A
phone gets one notice instead of the planner: a viewport under 768 px (`viewport.ts`) reads "Route
planning on phones is not currently supported. Please use a tablet or laptop", and no phone layout
is built for the page. The chrome is dark. SCRUM-706 landed the redrawn shell: the modal holds the
setup and the drawer the results, so the drawer is no longer temporary — what it carries is the
schedule, its warnings and the three exports.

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
than on the server. Its one setting is the units group (`settings.ts`, SCRUM-708): lengths, speeds,
distances and depths are read in one system, so a crew that reads a hull in feet reads the numbers
beside it in the units that go with it. The nautical preset — metres, knots, nautical miles — is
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
step into the **Route planning** modal (SCRUM-706), opened from the top bar: the course, the boat,
the polar, and the conditions the plan is posted with. Escape closes the
topmost dialog — the gear opens over the modal without dismissing it — and the focus goes back to
the control that opened it. The confirmation gate is unchanged: nothing is routable before a
confirmed course, and an edit after the confirmation disables planning again. The schedule, the
per-leg warnings and the GPX, CSV and PDF exports live in the results drawer, which **Plan** opens
as it closes the modal; the modal and the drawer are never open together. One body still feeds both
surfaces and all three files: the page owns it, and the exports post what produced the table.

The boat is chosen from the saved boats, the class `J/120` first (`boats.ts`); **Add boat** opens
the form beside the list, and choosing another boat starts a fresh polar set and a fresh plan,
because a schedule belongs to the boat it was made for.

The SI/NOR pane above the course table is the other way a course arrives: the prompt and the JSON a
chat returned are pasted in, every mark is listed beside the SI/NOR sentence that named it, and a
mark the document left blank reads "not placed" until the crew types a chart position and a rounding
side. Nothing is routable before **Confirm course**: an edit afterwards clears the confirmation and
disables the plan button, and the server refuses an `official` course with 409 regardless. The pane
repeats the checks the import returned; the seamark and chart cross-check is still missing its
source, as the contract page says.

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
presented as document-supplied. The map's click is not unit-tested — jsdom has no WebGL — and a
person checks it in a browser.

Two labels are not decoration. Every number derived from hand-entered wind and current carries
"illustrative", and the polar's `generic`/`estimated` confidence travels from the polar panel onto
the schedule, because a seed or an estimate is not a measurement. When conditions were fetched, the
banner names the source and the schedule says the wind and current were sampled at each leg's
start; the tide-and-waves panel beside the form shows what was fetched but not planned with. The
sail-change margin is entered as a percentage and sent as a fraction; each leg's own `warnings`
render directly beneath that leg, while `PlanOut.warnings` keeps the whole list, including the
course-level one.

The map's interaction cannot be tested here: jsdom has no WebGL, so the canvas is never instantiated
under `MODE === "test"`, and click, drag and renumbering are checked by a person in a browser. What
is testable lives in pure modules and is tested: the waypoint operations, the percent-to-fraction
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
production-shaped stack. `compose.dev.yaml` is loaded by name, never as `compose.override.yaml`, so
neither `docker compose up` nor the CI smoke test changes because of it. The Vite dev server drops
the `/api` prefix the way nginx does, so `/api/v1/boats` on 5173 reaches `/v1/boats` on 8000; a
proxy without that rewrite answers every page request with a 404. Both web dev servers reinstall
before they start when `apps/web/package.json` or `package-lock.json` has changed since the last
install, stamped at `apps/web/node_modules/.install-stamp`: a tree installed before a dependency
change is otherwise reused, and Vite reports that as a missing PostCSS plugin rather than as a stale
install (SCRUM-711). The API creates the folder its
SQLite URL names (`./data/app.db`): SQLite creates the file and not the directory, so a fresh
checkout runs `./dev api` without a folder made by hand. Only the stack loop bakes the source into
an image, which is why it is the slow one. The development overlay mounts `VERSION` and `.git`
read-only, so its API names the commit it is serving when asked; the production-shaped stack and
the image have no repository and carry the stamp they were built with. Every loop exports that
stamp from `scripts/stamp.py --sha`, the one command line over `app/version.py`, so `./dev api` and
`./dev web` name the merge they serve too, and a container that mounts the repository without a git
CLI reads `.git/HEAD` and its ref instead of answering `unknown` (SCRUM-713). A bare
`docker compose up`, or a build submitted without `--substitutions=_SHA=…`, is the one way to get
`v0.0.0-unknown`; the page draws that in the warning colour and says why on hover, because a stamp
that cannot name its commit must not look like one that can. `-dirty` covers tracked changes only, so
an untracked scratch folder does not mark a build that matches its commit as edited (SCRUM-714).

`./dev verify` runs the gates below with the same command strings this page and
`.github/workflows/gates.yml` carry, so a green run locally is the check to make before a
push. It runs every gate even when one fails and names them all at the end; the audits and
the image builds need the network and stay in CI.

## The vendored tools

`feedback` is copied from [`amesclar/repo-tools`](https://github.com/amesclar/repo-tools) at its tag
`feedback-v0.1.0`, the whole directory and unmodified. `apps/api/feedback/` holds the FastAPI router,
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
`chart-render` group names `amesclar/wind-map` at its tag, and SCRUM-697 fills it when the four pure
modules move into `packages/chart-render` (SCRUM-700).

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
and the screen's stamp come from the same code the other app runs. `App.tsx` puts the badge where the
build stamp used to be and the button beside the settings gear; the button renders only when
`GET /api/feedback` answers `enabled: true`, and the dialog's submit path is asserted against a mocked
endpoint in `App.test.tsx`, because a test never files a real issue.

They are copied, not adopted into this app's habits: their imports carry the `.ts` extension (that is
what `allowImportingTsExtensions` in `apps/web/tsconfig.json` is for), they keep their own quoting, and
`eslint.config.js` ignores `src/vendor` rather than reformatting them. They are unstyled as well — the
dialog ships no classes — so `App.tsx`'s `FEEDBACK_PANE` dresses it from the outside with arbitrary
variants on one wrapper, and the button inherits the top bar's type and colour. Their own suites run
inside the app's `vitest` run, so there is no second job and no second copy of the tests: the pin
proves the bytes and the suite proves the behaviour.

## Gates

1. **Build** — `npm --prefix apps/web run build` runs `tsc --noEmit` and then emits the bundle to
   `apps/web/dist`. The API has nothing to build: it is interpreted, and its container's last step
   is `uvicorn`.
2. **Test** — `uv --directory apps/api run pytest --cov=app --cov-report=term-missing
   --cov-fail-under=100` and `npm --prefix apps/web run test:coverage`
   (`vitest run --coverage`, thresholds in `apps/web/vite.config.ts`, which also collects the copied
   web suites from `apps/web/src/vendor`), plus the copied tool's own API suite,
   `uv --directory apps/api run pytest feedback`.
3. **Lint and format-check** — the API: `uv --directory apps/api run ruff check .` for lint and
   `uv --directory apps/api run ruff format --check .` for formatting, with
   `uv --directory apps/api run mypy .` in strict mode for types. The web:
   `npm --prefix apps/web run lint` (ESLint, flat config) and
   `npm --prefix apps/web run typecheck` (`tsc --noEmit`).
4. **Audit** — `uv --directory apps/api run pip-audit` and
   `npm --prefix apps/web audit --audit-level=high`. Both cover the whole tree, development
   tooling included, and both are run in CI at every pull request.

The `rules check` workflow stays the required status on `develop` and `master`; `Gates` runs beside
it (see `.rules/local/quality-gates.md` for what branch protection does and does not enforce yet).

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

One gate is declared: `backend_coverage` at 100%, the API's measured baseline on
2026-12-05. It is high because the skeleton is small, and it only ratchets up, so the first slice
that adds code adds its tests in the same change.

**No frontend coverage gate is declared.** The web's measured baseline is 67% — `App.tsx` is fully
covered, and `MapCanvas.tsx` cannot be exercised in jsdom, which has no WebGL — and the upstream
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

---
<!-- from .rules/local/quality-gates.md -->

# Quality gates

- **The required check on `develop` and `master` is `rules check`**, the job in
  `.github/workflows/rules.yml`.
- **Branch protection requires it on both branches (set 2026-12-05, SCRUM-594 and SCRUM-595).** Each
  branch requires the `rules check` status from the GitHub Actions app (`app_id 15368`); force pushes and
  branch deletion are blocked, and administrator enforcement is off so the single maintainer keeps the
  only bypass. There is no branches-up-to-date requirement, so a green run on an older base still counts.
- **A pull request is required before merging, on both branches (set 2026-12-05, SCRUM-596).** A direct
  push to `develop` or `master` is rejected, so the check cannot be bypassed by pushing past it. The
  requirement asks for 0 approving reviews: the repository has one maintainer and GitHub does not let an
  author approve their own pull request, so a higher count would block every merge. The rule against
  direct pushes is now enforced rather than remembered.
- **The product gates exist from SCRUM-602.** `.github/workflows/gates.yml` runs build, lint, types,
  tests with coverage and the dependency audit for both apps, in the exact form `.rules/stack.md`
  documents. They run on every pull request and on every push to `develop` and `master`.
- **The images build in CI from SCRUM-622.** `.github/workflows/images.yml` builds `apps/api` and
  `apps/web` with Buildx on every pull request and on every push to `develop` and `master`, with no
  registry credentials and a layer cache per app. It is advisory for the same reason as the gate jobs.
- **The stack is smoke-tested in CI from SCRUM-625.** The `stack smoke test` job in the same workflow
  boots the compose stack on the runner and asserts `/health` on 8000, `/health` through nginx on 8080
  and an HTML `/` on 8080, dumping `docker compose ps` and the logs when an assertion fails and always
  bringing the stack down. It proves the containers serve; it does not exercise the map or any path
  that needs a browser.
- **The smoke test creates and reads a boat through `/v1` from SCRUM-627.** After the health checks it
  POSTs a boat to 8000, asserts the 201, the echoed name and the default sail inventory, then lists
  boats through nginx on 8080 at `/api/v1/boats` and asserts the row is there. That covers the router,
  the SQLite write on the `api-data` volume and the `/api` proxy. The stack is torn down with `-v`, so
  the row never outlives the run.
- **The gates run locally from SCRUM-627.** `./dev verify` runs `rules check`, `ruff check`,
  `ruff format --check`, `mypy`, `pytest` with the coverage floor, ESLint, `tsc --noEmit` and `vitest`
  with coverage — the same strings as `gates.yml` and `.rules/stack.md`. It is a convenience, not an
  enforcement: branch protection still requires `rules check` alone.
- **The copied tools are pinned and tested from SCRUM-650.** `.github/workflows/tools.yml` runs
  `python3 scripts/tools.py check`, which refetches every file `tools.lock` names and compares its
  sha256 with the copy, and the copied tool's own suite. SCRUM-700 added `tools tests` to the same
  workflow — `python3 -m unittest discover -s scripts/tests` — which holds each copy against its pin
  without the network, and `./dev verify` runs it. All three are advisory, like the gate jobs.
- **Only `rules check` is required by branch protection.** The `api gates` and `web gates` jobs are
  advisory until the branch-protection rule lists them, so a red product gate does not block a merge
  on its own; the reviewer is currently the enforcement for those. Adding them to the required checks
  changes the repository's merge rules, so it waits for the owner's word.

---
<!-- from .rules/local/release.md -->

# Releases here

- **Release notes live in `release-notes/<X.Y.Z>.md`** (owner decision, 2026-12-06), one file per
  version, named for the contents of `VERSION`, committed in the pull request that sets it. The
  procedure is `docs/release.md`, and `./dev release` performs its tagging step.
- **The tag carries the commit:** `v<X.Y.Z>-<short sha>`, cut on `master` with the notes as its
  message. The core release rule's tag is the version alone; the owner added the short commit on
  2026-12-06 so a tag names exactly one build and reads as the stamp `/health` reports. A tag is never
  moved or reused.
- **The first release is `0.1.0`,** cut when the first map is available to a user or the first artifact
  is out for a user's review, carrying the `develop` slice at that moment. `0.0.0` is handed to nobody:
  the patch digit moves when a build goes to someone to review.
- **Every release's notes end with a `Review:` line** — `clean`, or the follow-up tickets opened before
  the tag — and `./dev release` refuses notes without one.

---
<!-- from .rules/local/trunk.md -->

# Trunk

- **Trunk is `develop`; the release branch is `master`.** Every change branches from `develop` and
  merges back into it through a pull request. `master` receives a release merge; work does not land
  there.
- **`develop` is the repository's default branch**, so a fresh clone with no arguments lands on the
  maintained tree.
- **The split exists from the start, on purpose.** The repository has no code yet; without the split the
  first feature would land on the release branch and every release would need a branch cut from it.
- **The history before this split is pre-convention:** one `Initial commit` with no ticket key and no
  pull request, then the onboarding merge. That is the shape the repository was created in, not drift.
  The convention starts at the onboarding epic in Jira; every change after it carries its ticket key.
- **Why:** one integration branch takes many small merges; the release branch takes only reviewed
  releases.

---

# Workflow inventory for Freebuff

Freebuff has no project hooks and does not discover a workflow on its own: this section is generated
from the paths `rules.json` names.
