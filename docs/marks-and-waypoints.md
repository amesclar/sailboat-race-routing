# Course marks and sailed waypoints

- **Ticket:** [SCRUM-1417](https://nehes.atlassian.net/browse/SCRUM-1417) (5 points), under Router MVP
  (SCRUM-1339), fix version 0.2.7.
- **Status:** agreed contract, 2026-12-28. The owner agreed the design and the child split on
  2026-12-28; this page replaces the design draft of the same day. The decisions are recorded as
  decision 17 in [plans/decisions-0-2-7.md](plans/decisions-0-2-7.md).
- **Inputs:** decisions 12 and 13 in [plans/decisions-0-2-7.md](plans/decisions-0-2-7.md), the owner
  review of 2026-12-28, and the model as built today.

## 1. The problem in one page

Today one list does two jobs. A course mark is also the waypoint the track must touch: the planner
solves leg by leg between marks, passes each mark about 0.02 nm off it, and refuses every grid cell
with no recorded depth or depth below draft × 3. When a mark sits in shallow water or in a place
with no depth data, the plan fails ("can't route here due to depth or don't have depth data").

That is not how a race works. The boat must round the mark on the correct side. The track to the
rounding and the water between the marks are the planner's choice.

The redesign makes two objects:

- **A course mark** is a constraint. It is rounded in order, on its side. It is not a point the
  track must touch. It reads `Mnn` in course order: `M01` to `Mnn` (SCRUM-1462).
- **A waypoint** is a deflection point of the plan: where the boat starts, tacks, gybes, changes
  sail, or where the user makes it pass. The track line connects the waypoints.

## 2. Course marks

- **Fields:** name, latitude, longitude, order, `role`, `rounding`, note. The course keeps its
  marks in order.
- **Roles:** `round` (a mark to round), `start`, `finish`, `log` (a crossing line where the SI asks
  the crew to log a time; not rounded).
- **Rounding:** a red triangle = round to port; a green square = round to starboard. Every `round`
  mark is rounded in order, on its side. `start`, `finish` and `log` marks are not rounded; a `log`
  mark carries a clock glyph. The symbols are in the table below.
- **Real-course check** (from the course fixtures in `fixtures/data/courses/`):
  - Round Whidbey 2026 (`round-whidbey-2026.gpx`): start off Deception Pass (a line between a
    committee boat and an inflatable); four green buoys kept to port (Partridge Point, Double
    Bluff, Scatchet Head, Possession Point); a halfway line to log (Scatchet Head, longitude
    122 26.00 W); finish on latitude 48 15.44 N west of R-2 (a line to log).
  - Round the County 2026 day 1 long (`day-1-long.gpx`): start off Lydia Shoal (a line between
    the buoy and the committee boat); Blakely, James, Kellett Ledge buoy, Kellett Ledge, Davidson
    Rock, Colville and Lopez kept to starboard; the Iceberg Point short-course line to log; Long
    Island and San Juan Island kept to starboard; finish off Mosquito Pass (a line).
  - So a course is not only "round marks": it has start and finish lines and line marks to log.
    The `role` names them. A mark's role is read on import from the name (`Start - ...`,
    `Finish - ...`) and the comment ("This is a time to log", "Keep to port/starboard"), and can be
    changed in the mark dialog. The owner confirmed the roles on both courses.
- **Symbols (agreed 2026-12-28):**

  | Object | Symbol |
  | --- | --- |
  | Round to port | red triangle with the mark's frame `Mnn` |
  | Round to starboard | green square with the mark's frame `Mnn` |
  | Mark with no side | small neutral circle with the mark's frame `Mnn` |
  | Start | a short line across the course with a flag, labelled **Start** and `Mnn` |
  | Finish | the same line with a checkered flag, labelled **Finish** and `Mnn` |
  | Log line | a thin dashed line, labelled with the name, `Mnn` and a clock glyph |
  | Comment on a mark | a small amber dot badge beside the symbol (the shape now carries the side only) |
  | Waypoint (`start`, `user`) | a small circle with its id `WPnn` |
  | Tack or gybe | no marker and no `WPnn` label; the track turns at the point (SCRUM-1514) |
  | Sail change | a star with its id `WPnn` |
  | User-moved waypoint | a lock glyph badge on the waypoint symbol |

  **Readable ids and shared points (SCRUM-1461):** mark and waypoint ids draw at `0.72rem` (the
  lock badge at `0.65rem`) so they read at 100% zoom; selected and pending rings stay as before.
  When a waypoint shares a position with a course mark, the mark stays at the point and the
  waypoint is offset `26 px` below it with a thin leader line back to the point. When a
  sail-change star shares a position with a course mark, the star takes the next slot, with the
  same leader. Coordinates and the mark and waypoint data do not change. The selected, pending
  and locked states remain on the offset symbol.

  Tack and gybe waypoints draw no chart marker and no `WPnn` label (SCRUM-1514): the track turns
  at the point, and the schedule and the tack and gybe key record them. They stay in the plan
  data, the print view and the exports. A line is drawn across
  the course through the mark's point. Storing the two ends of an SI line is a later refinement.
- **No line connects the marks.** The course is not a drawn route. The only drawn line is the
  plan's track.
- **The rounding is part of the track** (SCRUM-1485): each rounded mark with a side draws a small
  arc in the side colour on the correct side: red for port (the boat passes right of the course)
  and green for starboard (left). The arc has a minimum on-screen size (16 px); when the real
  rounding on the track is larger, the true track near the mark is coloured. Both the baseline
  and the alternate plan show it. The mark symbol stays above the track and no object covers the
  arc. A start, finish, log or no-side mark draws no arc. The arc is a symbol, not a measurement:
  it carries no distance, and the planner, the route check, the exports and the print do not
  change.
- **The plan always routes over water** (SCRUM-1465, owner decision 2026-12-29): the Route along
  the water checkbox and the plan request's `route` flag are removed; a request with `route: false`
  has no effect. The track covers every leg, including legs between marks. Straight lines between
  marks show only when the router cannot find a route; each such leg and the plan carry a warning
  that says the plan uses straight lines between the marks.
- **The track ends across the finish line** (SCRUM-1465, relates SCRUM-1434): when the last mark
  has role `finish`, the last leg runs to the finish line and the track ends 0.05 nm past the
  finish mark, at the point on the line that suits the last waypoint best. There is no finish
  waypoint. When the course has no finish mark, the track ends at the finish mark.

## 3. Waypoints and the track

- **Generated waypoints:** the first waypoint sits somewhere behind the start line; then a waypoint
  at each tack, gybe and sail change. The track line connects the start, the waypoints, the
  roundings and the finish. The finish mark is never a waypoint.
- **Sail changes are recorded at the leg they change on** (SCRUM-1460, owner decision 2026-12-29):
  when a leg's start sail differs from the sail the leg before finished with, the change is
  recorded once at the leg's start (the mark or rounding point, 0 nm, the leg's start moment), on
  the leg that sails with the new sail. A change a final hop into an arrival mark would create
  belongs to the next leg's start, and the finish has no change. A change the boat makes inside a
  leg keeps its own position, distance and time.
- **Waypoint fields:** id, latitude, longitude, kind (`start`, `tack`, `gybe`, `sail_change`,
  `user`), order, `user_moved` (true or false).
- **A generated waypoint** is where the planner turns. The planner may move it on a replan.
- **A user-moved waypoint** is a hard point. The plan must pass through it. It shows the lock glyph.
- **A waypoint added by a chart click** (with a plan on screen) has kind `user` and `user_moved`
  true. It is locked at once, with the next free `WPnn` (SCRUM-1466). A click on the water or on
  the track line adds one; a click on any marker (mark, waypoint, sail-change star, finding, glyph,
  boat) adds nothing. With no plan a bare chart click adds no mark: marks come from GPX import,
  **Convert to Mark**, or the course editor.
- **Convert to Mark:** the waypoint dialog has **Convert to Mark** with an i note that a waypoint
  is a point on the plan's track while a mark is part of the course. The point becomes the next
  course mark (`Mnn`, added in course order), leaves the waypoint draft, and the same **Changing
  the course** alert as a mark move asks before the plan is lost: Save or Save as solves the plan
  again; Cancel restores the mark and the waypoint.
- **Delete waypoint:** the waypoint dialog has **Delete `WPnn`** with a confirm question (SCRUM-1468).
  Delete removes the waypoint from the plan draft and adds the change to the pending edits, as a
  waypoint drag does; Cancel keeps it. The deleted id stays reserved for the next user waypoint
  until the next Replan, and after Replan the waypoint is gone from the chart, the Plan waypoints
  table and the exports.
- **Changing waypoints never starts a replan.** A chart click and a waypoint drag change the plan
  only and wait for the user to press **Replan** (section 5).
- **Not waypoints:** course marks and log lines. They are constraints, not track points.
- **Mark frames and waypoint ids (owner decision, 2026-12-29):** a course mark is `Mnn` in course
  order (`M01`..`Mnn`); a plan waypoint is `WPnn` in track order (`WP01`..`WPnn`). A mark never
  uses `WP` or `W`. A waypoint added by a track-line click gets the next free `WPnn`: the highest
  number on screen plus one (for example `WP05`), skipping any mark frame on screen. A user
  waypoint keeps its id across moves and replans; a move changes its `order`, not its id. On a
  replan, generated waypoints take `WPnn` in track order and skip any id a user waypoint already
  holds. The two ids can never be equal, so a leg `M02 → M03` names marks and a waypoint `WP04`
  names a point on the track. The finish is always a mark (`Mnn`), never a waypoint. A saved plan
  made before SCRUM-1462 opens and exports its stored labels unchanged. `Wnn` (dropping the `P`) is
  deferred to 0.2.8.
- **The finish stays a mark:** no waypoint sits at the finish. The track runs to the finish line
  and ends a short distance past it, at the point on the line that suits the last waypoint best.
  If the finish has no line, the track ends at the finish mark.

## 4. Depth: baseline plan and alternate plan

- **Land:** never crossed. No change.
- **Known shallow water:** recorded depth below the boat's depth criteria (draft × 3,
  [ADR 0004](adr/0004-depth-against-draft.md)): never crossed in either plan. Agreed by the owner
  on 2026-12-27.
- **Unknown depth:** no recorded depth (inside a depth box with no value, or outside the boxes).
- **Baseline plan:** the fastest plan that uses only water with known depth clearance. The system
  shows it by default.
- **Alternate plan:** a faster plan that may cross unknown depth. The system builds it when a
  faster unknown-depth route may exist.
- **When the alternate is faster:** the plan shows the message "The course could be finished HH:MM
  sooner, but the track touches areas not covered by existing reference data." and a button **Show
  alternate plan**. A toggle **Baseline | Alternate** switches the shown plan. HH and MM are the
  time saved, to the nearest minute.
- **While the alternate is shown:** a warning appears in the results table, the print, the CSV and
  the GPX.
- **When no baseline exists:** the alternate is the only plan shown, with the warning.
- **When neither plan exists:** there is no plan; the current refusal rules apply.
- **Where the warning shows:** the Plan Results warning block, the route check as a warning row,
  the print when present, the exports, and the stored plan.
- **Cost:** the alternate is solved only when the baseline can be beaten by an unknown-depth route.
  I will measure it; a slow alternate solve gets a cap or a cached result.
- **Route check:** unknown-depth stretches are warnings on the leg. They no longer block the plan.

## 5. User moves

The owner agreed this flow on 2026-12-28.

1. Start state: a loaded course (marks only), a boat and a start time give the first baseline plan.
2. **Click the chart:** with a plan on screen, adds a locked user-moved waypoint at that point at
   once (on the track line or on the water). No alert. No replan. The user may add several
   waypoints. A click on a marker adds nothing; with no plan a click adds no mark.
3. **Drag one or more waypoints:** the waypoints move, highlight and become user-moved hard points.
   No alert. No replan. A multi-select drag moves all selected waypoints.
4. **Replan:** the user presses **Replan**. The planner solves through all user-moved waypoints in
   order for shortest elapsed time. The plan then updates. Pending waypoints highlight before the
   replan.
5. A user-moved waypoint shows the lock glyph. Its dialog shows the checkbox **User moved
   waypoint**, checked.
6. Right-click the waypoint and uncheck **User moved waypoint**. The lock goes and the next replan
   treats the waypoint as a free generated waypoint.
7. **Drag a mark:** this changes the course definition. The alert appears every time, for every
   mark: "You are changing the course. Your changes will be lost unless you save." with **Save**
   (update the saved plan), **Save as** (make a new saved plan) and **Cancel**. Save and Save as
   then solve the plan for the changed course. Cancel restores the mark and stops the move. There
   is no alert for a waypoint move or a track-line click.
8. Drag a waypoint: this changes the plan only. Drag a mark: this changes the course definition.
9. **Convert to Mark:** right-click a waypoint and press **Convert to Mark**. The point becomes the
   next course mark `Mnn`, which changes the course; the course-change alert then asks before the
   plan is lost. Save or Save as solves the plan again; Cancel restores the mark and the waypoint.

Details settled in the build: the multi-select drag; a cancelled mark drag moves nothing; a
user-moved waypoint keeps its id across replans; the pending state on screen until **Replan**.

## 6. Data model and API

- **Course spine unchanged:** Event → Leg → Course → Mark. `Mark` gains `role` (`round`, `start`,
  `finish`, `log`). `rounding` stays `port` or `starboard`, and is empty for the other roles.
- **Plan request:** `PlanIn` and `RouteIn` gain an optional `hard_waypoints` list: id, latitude,
  longitude. The course, boat and start time are unchanged.
- **Plan response:** gains `waypoints`: id, latitude, longitude, kind, order, user_moved. It also
  carries the two depth plans: the baseline and the alternate (elapsed time, track, the message and
  a warning flag), and the plan shown by default is the baseline when it exists.
- **Saved plan and run:** the stored plan JSON carries the same waypoints and depth plans; the
  inputs snapshot is unchanged. No new table. `planning_model_version` goes from 2 to 3, so an older
  saved plan shows the re-plan note.
- **Route check input:** carries the plan's waypoints (with `WPnn` ids and kinds) and the marks
  (with `Mnn` labels). Each finding carries an anchor: mark (`Mnn`), waypoint (`WPnn`) or leg, with
  its id.

## 7. Route check and Move waypoint

- **Anchors:** a finding sits on a mark (rounding codes), a waypoint (a waypoint-level finding,
  such as a waypoint in a restricted area), or a leg (land, shoal, restricted area, unknown
  depth).
- **Panel row:** names the object: `M03` (a mark's frame; an old numeric anchor still reads
  "Mark 3"), `WP04` (a waypoint), "Leg 2".
- **Move waypoint** (warning-panel mock-up, [SCRUM-1173](https://nehes.atlassian.net/browse/SCRUM-1173)):
  - a mark finding selects the mark and starts a mark move: the save alert first, then Save or
    Save as, then a replan (section 5);
  - a waypoint finding selects the waypoint; a drag makes it a user-moved waypoint; the user
    presses **Replan**;
  - a leg finding selects the nearest waypoint on that leg (agreed 2026-12-28); a drag makes it a
    user-moved waypoint; the user presses **Replan**.
  - a chart click with a plan adds a locked user-moved waypoint; no replan.
- [SCRUM-1173](https://nehes.atlassian.net/browse/SCRUM-1173) and
  [SCRUM-1408](https://nehes.atlassian.net/browse/SCRUM-1408) hold the finding card and the dialog
  block. This contract changes what they attach to and the words for the object.
- The unknown-depth warning from section 4 is a warning row, not a blocker.

## 8. Exports, print and saved plans

| Output | Marks | Waypoints | Track | Depth note |
| --- | --- | --- | --- | --- |
| GPX download (SCRUM-1491): CSV, Marks for course, Waypoints for track, Marks and waypoints, Planned route | Marks for course writes `wpt` only: every mark, its role and its side in the comment; Marks and waypoints adds the waypoints track | Waypoints for track writes one `<trk>` whose points are the waypoints (`<name>` = kind and id), no `wpt`; Marks and waypoints adds the marks | Planned route is the server's plan GPX, with the planned track; the other three carry no planned track | warning in the planned-route track description when the alternate is shown |
| CSV | a row per rounding mark, start, finish and log mark | a row per waypoint, with its kind | the leg samples as today | warning line when the alternate is shown |
| PDF and print | rounding symbols, start, finish and log marks; the per-mark list stays for marks | waypoint symbols and the sail-change star | the planned track | warning printed when the alternate is shown |
| Saved plan | the stored mark snapshot | the stored waypoint list, with the lock | the stored track | stored and shown on open, including the alternate warning |
| GPX import (0.2.7) | `wpt` → course marks, with `role` and side from the name and comment; a `plan export` file is refused | none | none in 0.2.7 (sailed track import is T8, 0.2.8) | none |

- **GPX granularity (SCRUM-1481):** [gpx-export-import.md](gpx-export-import.md) records the final
  shape and user flow for every export and import intent, including the versioned saved-plan payload
  and the child tickets (SCRUM-1492, SCRUM-1504, SCRUM-1505, SCRUM-1426).
- **Saved plan GPX payload (SCRUM-1505):** a saved plan export adds `<metadata><extensions>` with one
  `<plan xmlns="https://github.com/amesclar/sailboat-race-routing/gpx/plan/1" version="1">` element
  holding CDATA JSON `{format: "sailboat-plan-export/1", name, created_at, inputs, plan}`. A fresh
  plan export has no payload. An export over 2 MiB, or past 100 marks or 2 000 track points, is
  refused with a 422, not trimmed.
- **GPX download** follows the owner's rule: `wpt` = marks, `trk` = the sailed track. The plan's
  track is the sailed track of the plan. Files are named `<name>-<type>-<YYYY-MM-DD>.gpx` with type
  `marks`, `waypoints`, `marks-waypoints` or `planned-route`; only Planned route carries the
  `plan export` marker.
- **Plan export marker (agreed 2026-12-28):** GPX export writes `plan export` in the GPX metadata
  `<metadata><desc>`. A GPX file with no marker is a course. A file with the marker is refused in
  0.2.7 with "This file is a saved plan export. Importing saved plans is not supported at this
  time." Importing a saved plan is a later ticket and may reshape this marker.
- **GPX upload (0.2.7):** **Upload GPX** is one pulldown whose list holds **Marks for course**. It uploads course marks only. A file that also holds tracks asks first, with Cancel and Upload; only marks are uploaded. Reading a `trk` as the sailed track of the leg
  is T8 and moves to 0.2.8 (noted on SCRUM-1417). The sailed track, when built, is stored on the
  leg (`sailed_track`: name, points, source file), drawn as a grey dashed line, not used by the
  planner, and not exported.
- **CSV:** one row per object (mark or waypoint) in order, with an object column; the polar line
  stays.
- **Print:** the chart shows marks with their round symbols, the start and finish symbols, the
  track with the waypoints and the sail changes. The schedule stays one row per leg plus one row
  per sail change.

## 9. Child tickets

Each child ticket is 8 points or less. The core is T1 to T3; T4, T5, T6 and T7 can run in parallel
once T1 has merged.

| # | Scope | Epic | Points | Depends on | Helper |
| --- | --- | --- | ---: | --- | --- |
| T1 | Plan contract and storage: `waypoints` in the plan response, `hard_waypoints` in the request, mark `role`, saved plan and run with the depth plans, planning model version 3 | Router MVP | 5 | — | dev, first |
| T2 | Planner core: marks as ordered rounding constraints on their side; the planner's track and waypoints (start behind the line, tacks, gybes, sail changes); hard waypoints; no mark-to-mark solving | Router MVP | 8 | T1 | dev |
| T3 | Depth: baseline plan in known-depth water, alternate plan that may cross unknown depth, the message and warning, unknown-depth warning in the route check | Router MVP | 5 | T2 | dev |
| T4 | Chart: red triangle and green square, mark roles (start, finish, log, no side), waypoint circles, sail-change star, the user-moved lock, the comment badge, no course lines, the chart key | UX MVP | 5 | T1 | `0.2.7-other` |
| T5 | Map and results-table interaction: track-line click adds a locked waypoint, drag and highlight, the **Replan** action, the **User moved waypoint** checkbox and right-click, mark move versus waypoint move, the Baseline/Alternate toggle, the **Show alternate plan** button and the warning | UX MVP | 5 | T1, T3 | `0.2.7-ux` |
| T6 | Route check: anchors by object (mark, waypoint, leg), row words, the Move waypoint action per anchor | Router MVP | 5 | T1, T2 | dev |
| T7 | Exports and print: GPX `wpt`/`trk` and the `plan export` marker, CSV object rows, PDF and print symbols and depth warning, saved plan exports | Router MVP | 5 | T1, T3 | `0.2.7-other` |

Total 38 points for T1 to T7.

- **T8 (GPX import: mark roles and a `trk` as the sailed track) moves to 0.2.8** (owner decision,
  2026-12-28: no sailed sample data yet). It is noted on SCRUM-1417; there is no ticket for it yet.
- **Plan import** (open a saved plan export) is a later ticket: Router MVP, 5 points, Delivery
  phase `MVP +1`, no fix version yet (0.2.8 candidate), linked `Relates` to SCRUM-1417. Its shape
  may change.
- **Helper order:** `0.2.7-other` (T4, T7), `0.2.7-mt` (SCRUM-1411), `0.2.7-ux` (T5). App code is
  dev-owned, so T4, T5 and T7 each carry one ownership line with their files. The helper start line
  and hand-off messages are in [helper-handoff.md](helper-handoff.md).
- **Sequencing for option A (the owner's choice):**

  - **Mon 28 Dec:** the owner agrees the design and the split; I create T1 to T7 the same day.
  - **Mon to Tue:** T1, then T2, then T3; T6 with them. T4, T5 and T7 start after T1 (T5 and T7
    also need T3). Helper chats take T4, T5 and T7.
  - **Wed 30 Dec, morning:** what has merged to `develop` is in the frozen build. Any child ticket
    not merged follows path B: an agreed cherry-pick into `testing/0.2.7`, `freeze-exception`, new
    hash recorded, affected keys re-run.
  - **If T1 to T3 are not merged by Wednesday morning**, I bring the fallback choice to the owner
    on Tuesday evening: open the round on the current build and follow path B, or move the redesign
    to 0.2.8.

## 10. Test impact

- **Automated tests:** API and web suites around the router, route checks, validation, planning,
  saved plans, exports, print, GPX and the mark model change with each ticket. New tests cover
  the marks as constraints, the hard waypoints, the two depth plans and the user-moved flow.
- **Manual keys:** several existing keys assume one waypoint list or a mark as a waypoint. These
  will be trimmed, rewritten or dropped from the 0.2.7 package after the split: SCRUM-759
  (rounding side bends the route), SCRUM-659, 1004, 908 and 927 (route-check rows and moving a
  mark), SCRUM-1022 (waypoint modal), SCRUM-912, 849, 847, 848 and 1017 (mark shape and P/S
  letters), SCRUM-895 and 916 (rounding course), SCRUM-921 (routed line and print), SCRUM-1122
  and 1124 (sail change at a mark, tack and gybe badges), SCRUM-1107 (land and shallow gaps) and
  SCRUM-839, 999 and 993 (saved plans). The 19-key package will be pruned and kept within 20 keys,
  with the carried keys SCRUM-1103 and SCRUM-1104 first. New keys for the redesign are named as
  the code lands.
- **Pre-flight:** SCRUM-1414 checks the new steps and words before the round opens and at key
  start.

## 11. Owner decisions of 2026-12-28

- **Roles and symbols:** accepted. Start, finish and log marks are not rounded; the rounding
  sentence names the clock glyph for log marks and points to the symbols table.
- **Symbols and waypoint glyphs:** accepted. A circle is every waypoint (start, tack, gybe, user);
  a star is a sail change. Tack and gybe have no own glyph. Changed 31 December 2026 by
  SCRUM-1514: tacks and gybes draw no waypoint marker or `WPnn` label; the track turns at the
  point. Start and user waypoints keep the circle, and sail changes keep the star.
- **Track-line click:** adds a locked user-moved waypoint at once. No alert, no yes/no prompt, no
  replan. The user adds or moves several waypoints, then presses **Replan**.
- **Depth plans:** baseline = fastest plan in known-depth water, shown by default; alternate =
  faster plan that may cross unknown depth; the message and **Show alternate plan** button; the
  **Baseline | Alternate** toggle; the warning in the results table, print, CSV and GPX while the
  alternate is shown; with no baseline the alternate is the only plan shown, with the warning.
- **Mark move alert:** "You are changing the course. Your changes will be lost unless you save."
  with **Save**, **Save as** and **Cancel**. It appears for every mark move, and not for a waypoint
  move or a track-line click.
- **GPX plan export:** writes the marker `plan export` in the GPX metadata. Import refuses a
  marked file in 0.2.7 with "This file is a saved plan export. Importing saved plans is not
  supported at this time." Plan import is a later ticket.
- **Leg finding and Move waypoint:** selects the nearest waypoint on that leg.
- **T8** moves to 0.2.8.
- **Epics:** Router MVP (T1, T2, T3, T6, T7), UX MVP (T4, T5); no Platform MVP ticket.
- **Helper chats:** order `0.2.7-other` (T4, T7), `0.2.7-mt` (SCRUM-1411), `0.2.7-ux` (T5).
  Hand-off messages are in [helper-handoff.md](helper-handoff.md).
