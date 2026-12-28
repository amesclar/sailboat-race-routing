# Course marks and sailed waypoints — design for owner review

- **Ticket:** [SCRUM-1417](https://nehes.atlassian.net/browse/SCRUM-1417) (5 points), under Router MVP
  (SCRUM-1339), fix version 0.2.7.
- **Status:** draft for the owner review on 2026-12-28. No app code until the owner agrees this page
  and the child ticket split. On agreement this page becomes the contract page
  `docs/marks-and-waypoints.md`.
- **Inputs:** the owner answers of 2026-12-27 (decision 12 in
  [decisions-0-2-7.md](decisions-0-2-7.md)), decision 13, the owner input of 2026-12-27 (the
  unknown-depth note, the two courses, the key list), and the model as built today.

## 1. The problem in one page

Today one list does two jobs. A course mark is also the waypoint the track must touch: the planner
solves leg by leg between marks, passes each mark about 0.02 nm off it, and refuses every grid cell
with no recorded depth or depth below draft × 3. When a mark sits in shallow water or in a place
with no depth data, the plan fails ("can't route here due to depth or don't have depth data").

That is not how a race works. The boat must round the mark on the correct side. The track to the
rounding and the water between the marks are the planner's choice.

The redesign makes two objects:

- **A course mark** is a constraint. It is rounded in order, on its side. It is not a point the
  track must touch.
- **A waypoint** is a deflection point of the plan: where the boat starts, tacks, gybes, changes
  sail, or where the user makes it pass. The track line connects the waypoints.

## 2. Course marks

- **Fields:** name, latitude, longitude, order, `role`, `rounding`, note. The course keeps its
  marks in order.
- **Roles:** `round` (a mark to round), `start`, `finish`, `log` (a crossing line where the SI asks
  the crew to log a time; not rounded).
- **Rounding:** a red triangle = round to port; a green square = round to starboard. Every `round`
  mark is rounded in order, on its side. `start`, `finish` and `log` marks are not rounded.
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
    changed in the mark dialog.
- **Start, finish and log symbols (proposal):**

  | Object | Symbol |
  | --- | --- |
  | Round to port | red triangle with the mark's name or number |
  | Round to starboard | green square with the mark's name or number |
  | Mark with no side | small neutral circle with the mark's name or number |
  | Start | a short line across the course with a flag, labelled **Start** |
  | Finish | the same line with a checkered flag, labelled **Finish** |
  | Log line | a thin dashed line, labelled with the name and a clock |
  | Comment on a mark | a small amber dot badge beside the symbol (the shape now carries the side only) |

  A line is drawn across the course through the mark's point. Storing the two ends of an SI line
  is a later refinement.
- **No line connects the marks.** The course is not a drawn route. The only drawn line is the
  plan's track.

## 3. Waypoints and the track

- **Generated waypoints:** the first waypoint sits somewhere behind the start line; then a waypoint
  at each tack, gybe and sail change. The track line connects the start, the waypoints, the
  roundings and the finish.
- **Waypoint fields:** id, latitude, longitude, kind (`start`, `tack`, `gybe`, `sail_change`,
  `user`), order, `user_moved` (true or false).
- **A generated waypoint** is where the planner turns. The planner may move it on a replan.
- **A user-moved waypoint** is a hard point. The plan must pass through it.
- **Not waypoints:** course marks and log lines. They are constraints, not track points.

## 4. Depth: baseline plan and the note

Owner input: the system picks one path and shows it with a note. The system really builds two
plans and displays one.

- **Land:** never crossed. No change.
- **Known shallow water:** recorded depth below the boat's depth criteria (draft × 3,
  [ADR 0004](../adr/0004-depth-against-draft.md)): never crossed in either plan. Agreed by the
  owner on 2026-12-27.
- **Unknown depth:** no recorded depth (inside a depth box with no value, or outside the boxes).
- **Baseline plan:** fastest elapsed time under the rules above. It may cross unknown depth.
- **Clear plan:** fastest plan that also uses only water with known depth clearance. The system
  computes it and does not draw it.
- **The note:** when the baseline crosses unknown depth, the plan shows:
  "This plan is based on sailing through water of unknown depth that may not be sailable. Choosing
  a path with known depth clearance will take X min longer." X is the clear plan's elapsed time
  minus the baseline's, to the nearest minute. When no clear plan exists: "Choosing a path with
  known depth clearance: no such path was found."
- **Where it shows:** the Plan Results warning block, the route check as a warning row, the print
  when present, and the stored plan.
- **Cost:** one extra solve, only when the baseline crosses unknown depth. I will measure it; a
  slow clear plan gets a cap or a cached result.
- **Route check:** unknown-depth stretches are warnings on the leg. They no longer block the plan.

## 5. User moves

1. Start state: a loaded course (marks only), a boat and a start time give the first plan.
2. The user drags one or more waypoints. They highlight on the screen. The system asks:
   "Replan through these (highlighted on screen) waypoints (yes | no)".
3. **Yes:** those waypoints become user-moved hard points. The planner replans through them in
   order for shortest elapsed time. **No:** the waypoints go back, and there is no replan.
4. A user-moved waypoint gets a lock glyph. Its dialog shows the checkbox **User moved waypoint**,
   checked.
5. Right-click the waypoint and uncheck **User moved waypoint**. The lock goes and the next replan
   treats the waypoint as a free generated waypoint.
6. Drag a mark: this changes the course definition. The plan is solved again for the changed
   course.
7. Drag a waypoint: this changes the plan only.

Details I will settle in the build: the drag question appears once for a multi-select drag; a
cancelled drag moves nothing; a user-moved waypoint keeps its id across replans.

## 6. Data model and API

- **Course spine unchanged:** Event → Leg → Course → Mark. `Mark` gains `role` (`round`, `start`,
  `finish`, `log`). `rounding` stays `port` or `starboard`, and is empty for the other roles.
- **Plan request:** `PlanIn` and `RouteIn` gain an optional `hard_waypoints` list: id, latitude,
  longitude. The course, boat and start time are unchanged.
- **Plan response:** gains `waypoints`: id, latitude, longitude, kind, order, user_moved. It also
  gains the depth note (baseline elapsed time, clear elapsed time, the note text).
- **Saved plan and run:** the stored plan JSON carries the same waypoints and note; the inputs
  snapshot is unchanged. No new table. `planning_model_version` goes from 2 to 3, so an older saved
  plan shows the re-plan note.
- **Route check input:** carries the plan's waypoints (with ids and kinds) and the marks. Each
  finding carries an anchor: mark, waypoint or leg, with its id.

## 7. Route check and Move waypoint

- **Anchors:** a finding sits on a mark (rounding codes), a waypoint (a waypoint-level finding,
  such as a waypoint in a restricted area), or a leg (land, shoal, restricted area, unknown
  depth).
- **Panel row:** names the object: "Mark 3", "WP04", "Leg 2".
- **Move waypoint** (warning-panel mock-up, [SCRUM-1173](https://nehes.atlassian.net/browse/SCRUM-1173)):
  - a mark finding selects the mark and starts a mark move: a course change, then a replan;
  - a waypoint finding selects the waypoint; a drag makes it a user-moved waypoint and asks the
    replan question;
  - a leg finding selects the nearest waypoint on that leg; a drag makes it a user-moved waypoint
    and asks the replan question. Please confirm.
- [SCRUM-1173](https://nehes.atlassian.net/browse/SCRUM-1173) and
  [SCRUM-1408](https://nehes.atlassian.net/browse/SCRUM-1408) hold the finding card and the dialog
  block. This design changes what they attach to and the words for the object.
- The unknown-depth note from section 4 is a warning row, not a blocker.

## 8. Exports, print and saved plans

| Output | Marks | Waypoints | Track | Depth note |
| --- | --- | --- | --- | --- |
| GPX export | `wpt` only: every mark, its role and its side in the comment | named track points (`<name>` = kind and id) | one `<trk>`, the planned track | in the track description when present |
| CSV | a row per rounding mark, start, finish and log mark | a row per waypoint, with its kind | the leg samples as today | a note line when present |
| PDF and print | rounding symbols, start, finish and log marks; the per-mark list stays for marks | waypoint symbols on the track | the planned track | printed when present |
| Saved plan | the stored mark snapshot | the stored waypoint list, with the lock | the stored track | stored and shown on open |
| GPX import | `wpt` → course marks, with `role` and side from the name and comment | none | a `trk` becomes the sailed track of the leg | none |

- **GPX export** follows the owner's rule: `wpt` = marks, `trk` = the sailed track. The plan's
  track is the sailed track of the plan.
- **GPX import:** a `trk` is real sailed data. It is stored on the leg (`sailed_track`: name,
  points, source file), drawn as a grey dashed line, not used by the planner, and not exported.
- **CSV:** one row per object (mark or waypoint) in order, with an object column; the polar line
  stays.
- **Print:** the chart shows marks with their round symbols, the start and finish symbols, the
  track with the waypoints and the sail changes. The schedule stays one row per leg plus one row
  per sail change.

## 9. Child tickets (proposal for the split)

Each child ticket is 8 points or less. The core is T1 to T3; the others can run in parallel once
T1 has merged.

| # | Scope | Points | Depends on | Parallel |
| --- | --- | ---: | --- | --- |
| T1 | Plan contract and storage: `waypoints` in the plan response, `hard_waypoints` in the request, mark `role`, saved plan and run with the note, planning model version 3 | 5 | — | no, first |
| T2 | Planner core: marks as ordered rounding constraints on their side; the planner's track and waypoints (start behind the line, tacks, gybes, sail changes); hard waypoints; no mark-to-mark solving | 8 | T1 | no |
| T3 | Depth: baseline plan may cross unknown depth; clear plan and the note; unknown-depth warning in the route check and the Plan Results note | 5 | T2 | no |
| T4 | Chart: red triangle and green square, mark roles (start, finish, log, no side), waypoint kinds, the user-moved lock, the comment badge, no course lines, the chart key | 5 | T1 | yes |
| T5 | Waypoint interaction: drag and highlight, the replan question, the **User moved waypoint** checkbox and right-click, mark move versus waypoint move | 5 | T1 | yes |
| T6 | Route check: anchors by object (mark, waypoint, leg), row words, the Move waypoint action per anchor | 5 | T1, T2 | yes |
| T7 | Exports and print: GPX `wpt`/`trk`, CSV object rows, PDF and print note and symbols, saved plan exports | 5 | T1 | yes |
| T8 | GPX import: mark roles from the file; a `trk` stored as the sailed track of the leg | 3 | T1 | yes, optional |

Total 41 points if all eight land. The owner noted that other chats can help: T4, T7 and T8 are
the independent tickets I would offer to `0.2.7-other` (and `0.2.7-ux` when its review queue
frees up). App code is dev-owned, so the split adds one ownership line for those tickets.

**Sequencing for option A (the owner's choice):**

- **Mon 28 Dec:** the owner reviews this page; we agree the design and the split; I create T1 to
  T8 the same day.
- **Mon to Tue:** T1, then T2, then T3. T4 to T8 start after T1. Helper chats take T4, T7 or T8.
- **Wed 30 Dec, morning:** what has merged to `develop` is in the frozen build. Any child ticket
  not merged follows path B: an agreed cherry-pick into `testing/0.2.7`, `freeze-exception`, new
  hash recorded, affected keys re-run.
- **If T1 to T3 are not merged by Wednesday morning**, I will bring the fallback choice to you on
  Tuesday evening: open the round on the current build and follow path B, or move the redesign to
  0.2.8.

## 10. Test impact

- **Automated tests:** API and web suites around the router, route checks, validation, planning,
  saved plans, exports, print, GPX and the mark model change with each ticket. New tests cover
  the marks as constraints, the hard waypoints, the two-plan note and the user-moved flow.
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

## 11. Questions for the owner at the review

Agreed before the review:

- Known shallow water stays a no-go in both plans (owner, 2026-12-27).

1. **Roles and symbols:** start, finish and log marks are not rounded and draw as line symbols.
   Confirm on Round Whidbey and Round the County day 1 (section 2).
2. **Symbols table** in section 2 and the waypoint glyphs: accept or change.
3. **Leg finding and Move waypoint** selects the nearest waypoint on that leg. Confirm.
4. **GPX import of a `trk`** (sailed track): keep in 0.2.7 as T8, or move to 0.2.8?
5. **Helper chats:** name T4, T7 and T8 as eligible for `0.2.7-other` (and `0.2.7-ux`) in the
   split, with one ownership line.
