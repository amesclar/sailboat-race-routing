# The isochrone router

SCRUM-642 and SCRUM-644, two of the three pieces the epic's tenth increment (SCRUM-601) was split
into; the third is SCRUM-643's bounded frontier. The fixed-track evaluator answers what a known track
costs; the router answers where the track should go. This page records what these pieces decide, so
nobody has to read the expansion loop to find out.

## What it does

`app/routing.py` expands a frontier from the start mark in fixed time steps. Each step, every
position in the frontier tries a fan of headings within 90° of the bearing to the finish; the polar
gives a boatspeed at the true wind angle and speed where and when the boat is, the boat carries that
speed along its heading, and the current at that place and hour is added as a vector. The sum is the
ground vector, and the position moves along it — so the line bends where the water pushes it. The
first frontier to reach the finish gives the route: the chain of positions back to the start, each
carrying the heading, true wind angle and speed that put it there.

`POST /v1/legs/<leg>/routes` solves a confirmed course mark to mark: each leg is the same expansion
run from the arrival of the leg before it, so the second leg is searched in the water the first one
arrives in rather than at the gun. It saves the answer as a run whose `pins` carry the grid, the path,
the sail of each leg and every warning, so the result and the inputs stay together. Its
`route.inputs` block is the other half: the start moment, the wind and current vector, the search
settings, the change penalty, and a posted series hour by hour with its provenance — because a prose
description of the weather is not a number a replay can use, and fetching the series again would
answer from a forecast that has moved since.

## The four decisions

| Decision | Why it is that way | What would change it |
| --- | --- | --- |
| The frontier advances in time (120 s per step), not in distance | A building or backing forecast changes the step's direction mid-leg; the conditions are read where and when the boat is, not once at the gun | a leg short enough that the step overshoots a mark |
| Boat speed is through the water; the ground vector is the sum | The heading is the course through the water, so the set pushes the boat off that line — unlike the evaluator, which resolves the current along a track it was handed | a current model fine enough to be steered against |
| A cell (0.1 NM) keeps the first position to arrive, compared on arrival time | Without it the frontier fills the disc and no leg finishes on a small VM. The record is the arrival, never the distance still to go: a boat that reaches the same cell later is behind at that place with no better water ahead. It is a coarse dominance test, not a proof: a position reached later through another neighbourhood is dropped with it | a finer cell, which is a dearer answer; the fixtures show the pruned route is the one a grid too fine to prune returns |
| 15° of heading inside a 90° cone on the bearing to the finish | A finer fan is a staircase the crew would not sail, a coarser one misses the band a favourable current sits in, and a heading more than 90° off the mark never makes ground on a boat that has to get there | the 30 s budget a 20 NM leg is held to, measured |

Measured on the fixtures: a 20 NM leg solves in about five seconds on the free VM, inside the 30 s
budget the tests hold, and the cell keeps the frontier at one node per place rather than filling the
disc.

**The step is sized by the leg, not by the polar's best heading** (SCRUM-1080). `route_course` takes
the caller's step and the polar's fastest cell as the floor, then lifts it to the whole seconds one
0.1 NM cell needs at the speed the leg is sailed at, with that leg's sail factor applied
(`step_for_speed`). The cell is why: an arrival in a cell the frontier already claimed is dropped, so
a step that covers less than a cell at the leg's own speed drops every candidate it makes. A J/120
needs 34 s for a cell at its 10.75 kn best angle and 62 s at the 5.81 kn a light-air leg gives; with
the 34 s step the frontier ended on the second step of a four-mile leg, and the refusal named a
600-step horizon the search never used.

**The step answers for the ground, not the water** (SCRUM-1084). The current is added to the boat's
vector, so a heading that fights it makes less than the boat's own speed: a leg beating north into a
3 kn south-setting tide covers 0.06 NM of the cell in the 50 s its 7.3 kn asks for. The leg's step is
therefore sized at `sailed − drift`, the worst ground speed any heading can make, and capped at the
longest step the 48 h horizon carries (288 s at 600 steps). Without it every candidate that fought
the current was dropped as dominated, and no plan could sail up-current — the line could not climb
north off Salmon Bank against a south-setting tide. When the current is at least as fast as the boat,
the slowest heading makes no ground at all, so the leg is stepped at the boat's own speed and searched
on the headings that do make ground. A leg whose speed is unknown or zero keeps the floor, and `route`
still refuses a step no heading can move.

## The leg-by-leg schedule (SCRUM-644)

`route_course` walks the marks in order, one leg per pair, each solved by the same expansion from the
arrival of the leg before it. Each leg gets one sail from the editable crossover table, chosen for the
leg's own bearing and the reading at its start, with the evaluator's change penalty between legs, and
the polar is scaled by that sail's factor for the whole leg. The leg displays that choice as a plan —
`Main + Genoa 1` upwind, `Main + Spinnaker light` on a run (SCRUM-867) — because the main is up on
every leg and a crew flies a headsail or a kite with it; the table's 0–52° band names the largest
headsail the boat carries rather than the main alone. That factor is the one approximation
here — the sail is held along the leg rather than re-chosen at each heading — and the leg says so in
its warnings rather than hiding it. The legs carry the `WP01..WPn` labels of the plan's GPX and CSV,
so the map, the plotter file and the cockpit sheet name a mark the same way. The boat's inventory no
longer filters the class table, and no leg is refused for a sail the locker does not hold
(SCRUM-976): the conditions name the sail they call for, the leg flies the nearest one the boat
carries, and two sentences say so — "this leg flies Spinnaker medium instead of Spinnaker heavy,
which is not in the boat's inventory" and "the wind is 26 kt, past the 20 kt design range of
Spinnaker medium". A boat whose locker names none of the table's sails keeps the table's own choice
and is told the sail is not on board. The crew accepted the risk; the plan states it rather than
stopping.

**The schedule chooses its sail along the leg too** (SCRUM-1104). The fixed-track plan walks each
leg in steps and reads the series at each step's own moment (SCRUM-1103), so the sail is re-chosen
there as well: the table's best sail on board at that reading, kept unless the next one beats it by
more than the change margin. A leg whose wind backs from a beam reach to a run therefore changes
sail inside the leg, and the plan names the sail, the mile along the leg and the minute. A change the
margin refused is named too, with the gain and the place, so a quiet leg reads as a decision rather
than a missing one. The leg's `sail` is still what it starts with; `sail_changes` holds the changes
after that, and the chart's chips and the printed list read them from there. The cost is one table
lookup per step, which the walk was already making room for.

## What it refuses

- A start or finish outside ±80° or outside −180–180° of longitude, a start without a timezone, a
  step that is not a positive interval, a heading step, cone, cell, step count or evaluation count
  outside its range, and two marks at the same position — each by name, before a candidate is tried.
- A horizon beyond 48 h (`step_seconds × max_steps`), a finish the frontier cannot reach within its
  step horizon, or more candidates than the job budget allows — each by name, so a bound is never
  exceeded silently and a search that gives up says which limit it hit.
- A heading inside the polar's TWA edge is refused and counted in the warnings (SCRUM-1479): the
  table would otherwise clamp it to the edge speed and let a boat sail straight into the wind, so an
  upwind leg tacks and a downwind leg gybes, and a leg whose course lies inside the edge is stepped
  at the ground the boat makes good on one board at the edge angle.
- Nothing is guessed about the water: a wind speed outside the table's range keeps the edge speed
  and is counted in the warnings, a heading the current cancels outright is dropped rather than
  given a zero speed, and the route says which field shape it was given.
- The grid keeps a boat on each tack apart: a position on the other tack in the same cell is not
  dominated by an earlier arrival, because it can point where the first one cannot, and a mark
  counts as reached when the step lands a hand's width past it, so a beat does not sail back to it.
- A candidate whose step would enter a cell the land grid calls land: it is dropped before it joins
  the frontier, counted, and named with the grid and the first point in the warnings. A search with
  no water left says how many ran into land instead of reporting only the horizon.
- A candidate whose step would enter water shallower than the boat's draft times three, or a cell
  inside the depth grid with no recorded depth: dropped before it joins the frontier, counted, and
  named with the point, the recorded depth, the draft and the source. A search with no water left
  says how many were refused for depth (SCRUM-845).
- A course with no water current station in range (none near any mark, none at a point, or none
  answering for the window) is not refused (SCRUM-1368): the plan runs with zero drift and carries
  the water-current warning, with the water-depth sentence outside the depth boxes. Wind still
  blocks a plan; tide and waves warn only.

## Land (SCRUM-841)

Every admitted candidate is sampled against a land grid before it joins the frontier — the step from
where it came from to where it reached, at the same 0.1 NM spacing the route check uses, so a step
cannot jump over a cell. A step that touches a cell the grid calls land is dropped, counted, and
named in the route's warnings with the grid and the first dropped point, because a detour a reader
cannot explain is one they will not trust. The last straight line to the finish is sampled the same
way except for its own endpoint: a race may put a finish on the shoreline, and the route check
allows a mark in a coastal cell for the same reason. The start is never sampled either — it is a
mark, not a step.

The grid is the GLOBE v1.0 1 km land/sea grid that ships with the image (`app/land_mask.py`,
`app/data/land_mask_1km.bin.z`, pinned by `MASK_SHA256`). The two endpoints that plan load it once
and hand it to the router, so a plan served to the page is checked. **One cell is about a
kilometre**, a cell that touches the shore counts as land, and a breakwater, a rock, a moored
pontoon or a drying shoal is smaller than a cell: this keeps a line off a headland, and it is not a
chart. Tidal depth is not tested — the depth grid is chart datum — and restricted areas and rounding
sides stay with SCRUM-605's check on a saved route,
which reads the recorded OpenStreetMap shoreline and NOAA ENC depth and restricted areas that ship
in the image (SCRUM-658): this grid keeps a line off a headland, and that check is the answer for
anything a boat can hit.
If the grid cannot be read the route still plans and says land was not checked, as the route check
does, rather than claiming clear water.

## Depth against draft (SCRUM-845)

Every admitted step is sampled against a **second** 1 km grid, on the same cells as the land grid,
that holds the shallowest depth the recorded NOAA ENC depth areas give for a cell
(`app/depth_mask.py`, `app/data/depth_1km.bin.z`, pinned by `DEPTH_SHA256`). The asset holds every
recorded box — San Francisco Bay, the San Juan Islands, and Admiralty Inlet and Puget Sound — and a
position is answered by the box
that holds it. The mask holds
depths and the boat supplies the rule: a cell is refused when its depth is below `draft_m × 3`
(`DRAFT_FACTOR`), so one mask serves every boat and a draft change rebuilds nothing. The refusal
names the point, the depth, the draft and what it needs, so a crew can check a detour against the
chart.

- **Source:** NOAA ENC `Depth_Area` (DEPARE), the recordings `app/data/depth/` holds: every depth
  area in `-122.55, 37.75, -122.30, 37.90` (ENC cells US5OAKEF to US5OAKGI) and in `-123.20, 48.35,
  -122.55, 48.85` (round Orcas, San Juan and Lopez islands, the water the reference race is sailed
  in), retrieved 2026-12-08. The bands are the ENC compilation's; `DRVAL1` is the shallow bound.
- **Datum:** chart datum, MLLW. The depth is not tide-adjusted: a rising tide can make a refused cell
  passable and a falling one the reverse, and that is a different ticket.
- **Where the recording has no answer:** inside the box a cell with no depth area is refused, because
  silence is not an answer that the water is deep; outside the box the mask has no jurisdiction, the
  route plans untested, and the warnings say how many sampled points it could not check. The choice
  and its reasons are [ADR 0004](adr/0004-depth-against-draft.md).
- **What it does not catch:** bands, not a continuous surface; a kilometre of averaging, so a channel
  narrower than a cell disappears into its neighbours; no sub-cell precision; and no water outside a
  recorded box. CUDEM at 1/3 arc-second is the finer answer and a new dependency.

**Baseline and alternate depth plans** (SCRUM-1419). A routed plan is solved a second time only when
unknown water can make a difference. The baseline plan uses known-depth water only: it refuses
cells below draft × 3, cells inside a box with no depth area, and water outside every box. The plan
shows the baseline by default. The alternate plan may cross unknown depth (inside a box with no
depth area, or outside the boxes) and never crosses land or known shallow water. It is solved only
when a sampled straight leg between the constraints touches unknown depth. When it finishes at
least a minute sooner than the baseline, it travels as `depth_plans.alternate` with
`warning: true` and the message "The course could be finished HH:MM sooner, but the track touches
areas not covered by existing reference data."; otherwise it is dropped. When the baseline does not
exist, the alternate is the only plan shown (`shown: "alternate"`) with the warning; when neither
exists, the baseline's refusal is the answer. A walked plan follows the same rule: its strict walk
is the baseline; when the strict walk's gap is only unknown depth, the looser walk is the
alternate shown with the warning. The extra solve is one more `route` search per leg; on a 2.4 NM
leg with the flat test polar, measured on 2026-12-28, it took about 17 ms. In the route check, a
leg the depth recording does not cover, or water inside a box with no depth area, is a
`depth_gap` warning row on the leg and never a blocker.

**A crew is told when their water is not recorded.** `GET /v1/depth` (`app/depth_api.py`) answers with
every box, its source and its day; the planning modal compares the marks on screen with those boxes
(`apps/web/src/depth.ts`) and shows a notice when a mark lies outside all of them, or when the grid
could not be read. The notice names the recorded water, shows the box it will record and how long
that takes, and its button **Record water depth for this course** starts the recording (SCRUM-917):
`POST /v1/depth/recordings` answers 202 with a job, `GET /v1/depth/recordings/{id}` names its stage
(`queued`, `fetching`, `gridding`, `done`, `failed`), and a finished job adds its box to the grid. The
server fetches NOAA ENC `DEPARE` for the padded box, writes the recording and grids it with
`app/depth_grid.py` — the code `scripts/build-depth-mask.py` calls — and the loader merges the box
with the committed asset, whose pin and boxes stay as they are. `DEPTH_OVERLAY_DIR` names where the
overlay lives; unset, the service takes no recording and says so in one sentence. A box already
recorded, or already running, answers the existing job. One box is recorded at a time, the box is
capped at 4 degrees square, and a failed fetch is retried once and then reported in one sentence.

A boat with no draft on file gets no depth grid, and the route says water depth was not checked rather
than picking a number. A grid that cannot be read says the same; `/health` names it as `missing`.

## Rounding sides (SCRUM-759)

A confirmed course records a side for most of its marks — "leave the green mark to port" — and the
router no longer crosses a mark whose side is stated. The leg that ends there and the leg that starts
there end at a point `ROUNDING_GAP_NM` (0.02 NM, about 37 m) off the mark, square to the direction the
boat travels as it goes by, which is the bisector of the two legs that meet there; a course that runs
dead straight through the mark has no bisector, so the leg it arrives on is the direction. The point
sits on the side that leaves the mark on the side asked for — for `port` the mark is on the boat's
left, so the line passes to its right — and both segments pass it the same way.

The point is chosen so that the check agrees. `_rounding_findings` counts a mark as rounded when the
route comes within `ROUNDING_RADIUS_NM` (0.05 NM) of it, and reads the side from the cross product of
the segment that passes nearest: a track through the mark itself is neither side and is reported as
`rounding_side_mismatch` ("straight through it"). At 0.02 NM on the stated side, the check finds a pass,
not a crossing. The gap is a constant rather than a setting for the reason the land grid is one: it is
the check's radius that fixes it, and the two numbers must not drift apart.

Three things follow, and a reader should not be surprised by any of them.

- **A mark with no side is not constrained.** `null` and `none` leave the mark where it was and assume
  nothing, and the route says nothing about it (SCRUM-1033): most marks in a race carry no side, and a
  sentence listing them buried the marks that matter. A mark is named by its number, `WP01`, never by a
  cardinal position or by a name two marks could share (SCRUM-1031): the schedule, the CSV, the GPX,
  both PDF tables and these warnings use the one label, and a mark outside the course keeps the name
  the crew gave it.
- **The first and last marks are not rounded.** A route begins and ends on them, so a side stated for
  either cannot be sailed: the route reports it in its warnings and leaves that finding to the check,
  which is also why the start and finish lines stay with SCRUM-605.
- **The line bends at the point, not the mark.** A leg's `points` therefore start and end a few tens of
  metres from the marks they join, and the distance and duration carry that difference. The warning
  says so per constrained mark: "… must be left to port: the route rounds it 0.02 NM off the mark on
  that side, so the line passes it rather than through it".

The marks that steered a route travel with the answer: `pins.route.roundings` names each one, its side
and the point it was rounded at, so a saved run says which instructions it obeyed and a changed side is
visibly a different run. Both the routed plan (`PlanIn.route`) and `POST /v1/legs/<leg>/routes` hand
the course's sides to `route_course`, so the screen, the exports and the saved run cannot disagree about
them.

## What is not here

A shoal the boat cannot float on is now refused here, but only where the depth recording reaches
(SCRUM-845), and a stated rounding side steers the line (SCRUM-759). Restricted areas and the start
and finish lines are SCRUM-605's validation route, run on the route this one returns: a route that is
fast and a route that is allowed remain different questions, and the check is still what says whether
the answer is legal. The routed schedule reaches the plan's GPX and CSV exports and the run page
(SCRUM-665): `PlanIn.route` makes `/plans`, `/plans/gpx`, `/plans.csv` and `/plans.pdf` solve the legs
rather than walk the marks, so the screen and the exports are one `Plan` built from one body — the
solved line in each leg's `points`, the GPX drawing that line, and the `WP01..WPn` labels unchanged.
Each leg of a routed plan hands its solved line to the page as `points` (SCRUM-921), so the chart
draws the route the router found rather than a chord between the marks, and the time cursor's boat
walks that line. A plan that walks the marks carries no points, and the chart draws the chords.

`route_plan` is the same schedule in the evaluator's shape. The router's horizon follows the leg
(three times it at the sail's own speed) because a 12 NM beat is hours, and a fixed 600 steps would
refuse a leg the crew can sail; an explicit `max_steps` is still a limit and is honoured as one.

**The wind is read around the boat** (SCRUM-1082). A plan that fetches its own conditions reads the
wind at five places a leg — the leg's start mark, 3 NM ahead, 3 NM at 30° either side of the bearing
and 6 NM dead ahead — and the points are deduplicated, so a mark two legs share is one call. The
probes are fetched before the search, one wind series each, and the first is answered by the series
the plan already read at its start mark, so a search never makes an upstream call. Each step reads
the nearest two probes and blends them as vectors, the rule the current stations already use.
`ProbeField` is the field behind that (SCRUM-1495: every plan and route fetches its own weather, so
there is no posted body). `HeldField` is one reading over the whole course and `SeriesField` samples
a series in time but not in place; both stay in the router for direct callers and tests, not for a
plan request.
`PlaceField` keeps the current by place (SCRUM-958): the CO-OPS prediction stations within 20 nm of
each step, at the bin nearest the boat's draft, with the series' current held and counted where no
station reaches. A probe the source cannot answer is left out and counted rather than refusing the
course, and the field's own sentence — the count, the spacing, the blend, the model cell and any
probe that went missing — travels in the route's warnings, so a blended step never reads as a
measurement. What this is not: a grid. Five probes are five readings, and the water between them is
interpolation.

**The sail follows the boat's place inside a leg** (SCRUM-1082). The sail for the leg's bearing
still sets the plan and the sheet, and the search then re-chooses it at every step with the same
change margin: a boat carried into better air flies the sail that air earns, and a header costs it
that sail again. A step is two minutes, so the sail can change many times in one leg, and it is
chosen once a step rather than once a heading so the search's five-heading loop stays as cheap as it
was. The route reports the sails it flew in order, and the leg's warning names them, so one sail held
over a whole leg is a fact about the wind rather than an assumption the plan made.

Not verified: no route has been compared with a sailed track — that replay is SCRUM-607 — and the
tests exercise a flat polar and synthetic current bands rather than the class polar over a real
course. The route is the fastest path found on a coarse grid, and it says so.

**The fixed track reads the same water** (SCRUM-1107). A plan that walks the marks checks its chord
against the land grid and the depth recording, so a leg over land or over water shallower than the
boat needs is a gap with the grid's reason. The routed plan does not need that: it searches for a
line in the water both grids call sailable, and the water it cannot cross is why it goes round.

**A gap is a state, not the end of the plan** (SCRUM-1105, ADR 0005 use case 4). When the water will
not let the boat make a step — land, or water shallower than draft times three, or a current that
beats the boat — the schedule records a gap on that leg and carries on. The legs after it are
provisional: their times are a guess, the plan says so in the owner's words, and every export
refuses while the hole is open. The crew closes it by moving a mark, not by editing the numbers.

**The plan contract carries waypoints and depth plans** (SCRUM-1420). A mark carries a `role`
(`round`, `start`, `finish` or `log`; only a `round` mark has a rounding side). `PlanIn` and
`RouteIn` accept an optional `hard_waypoints` list (id, latitude, longitude). The plan response
carries `waypoints` (id, latitude, longitude, kind, order, user_moved) and `depth_plans`: the
baseline and the alternate, each with elapsed seconds, track, message and warning flag, plus
`shown`. T1 stores the plan itself as the baseline, with the baseline shown by default; T2
(SCRUM-1418) generates the waypoints (below); the alternate arrives with T3 (SCRUM-1419). A saved
plan and a route run's `pins.route` carry the same waypoints and depth plans, and the route check
input accepts the plan's waypoints with their ids and kinds.

**The plan's waypoints are not its marks** (SCRUM-1418). A course mark is a constraint: a `round`
mark is rounded in order on its side, and a `start`, `finish` or `log` mark is passed but never
rounded. The plan's `waypoints` are the points the track passes: first `WP01` is the start, about
`0.05` NM behind the start line, then one waypoint at every tack and gybe the track makes, at every
sail change, and at every waypoint the user moved. Each carries its kind, its order along the
track and `user_moved`; a user waypoint keeps the id the request gave it, and every other one is
`WPnn`. Marks never appear in `waypoints`. The routed plan reports its sail changes on the leg and
as waypoints; the fixed-track plan carries its user waypoints and its sail-change points. A
request's `hard_waypoints` are sorted by the request's order into the leg whose chord is nearest,
and the plan passes through them in that order for the shortest elapsed time; the waypoints are
the stops the search solves between, and their positions lie on the leg's track.

**Each route-check finding is anchored to its object** (SCRUM-1421). Every finding in
`POST /v1/legs/<leg>/validation` now carries `anchor: {kind, id}`: `mark` with the mark's 1-based
course number for the rounding findings (`mark_not_rounded` and `rounding_side_mismatch`), `leg`
with the 1-based leg number for land, shoal, restricted-area, unknown-depth and line findings, and
`waypoint` with the waypoint's own id when a requested waypoint lies inside a polygon. The nearest
route point stays in `waypoint` for the screen's older rows. A waypoint-level finding names the
waypoint in its message (`waypoint WP04 lies inside a restricted area at ...`) and blocks like the
leg finding it replaces. The unknown-depth `depth_gap` stays a warning row anchored to its leg.

**The boat's tuning values scale the plan** (SCRUM-1206). A boat carries a boat-and-sail-age
adjustment factor, a sail-change margin, a crew sail-change time and a tack/gybe time; a route or
plan request may override any of them for a what-if run. The router scales the polar once by the
adjustment factor (`PolarTable.scaled`) before step sizing, the search and the mean boat speed, so
the factor is applied exactly once and never to polar confidence. The router charges the effective
tack/gybe time once for each turn that crosses the wind's axis (SCRUM-1207): through the bow is a
tack, through dead downwind is a gybe, and a turn on one side of the wind is free
(`app/manoeuvres.py` `turn_kind`). The first heading from the start mark is not a manoeuvre. The
time is added to the arrival at the next point, including the finish, and the earliest-arrival
search keeps the turn only if it is still earlier; a zero penalty matches the route as it was. A
route that charged one carries a warning with the tack and gybe counts and the seconds added.
Planning model version 4 names the change. The run's pins carry the effective tuning values and
the planning model version.
