# GPX export and import granularity

SCRUM-1481, 5 points. This page records what this app writes to a GPX file and what it reads from
one, for each export and import intent. It builds on the course import contract in
[gpx-import.md](gpx-import.md), the two objects in
[marks-and-waypoints.md](marks-and-waypoints.md) and the download menu shipped in SCRUM-1491.

## The rule

Each GPX file has one intent. The intent chooses which of the two objects it carries: **course
marks** in `wpt`, or **waypoints and the planned line** in `trk`. The file never mixes two meanings
in one track.

- `wpt` is a course mark. Its `<name>` is the short plotter label `Mnn`, its `<cmt>` carries
  `role: <role>; side: <side>`, and its `<desc>` is the readable mark name.
- `trk` is either the list of plan waypoints (one point per waypoint, `<name>` = `<kind> <id>`), or
  the planned line (the track the plan solved, with `<time>` on each point and the waypoint points
  named where they sit on the line).
- `rte` is read from other tools on a course import, but this app never writes `rte`.
- Only a **plan export** carries `plan export` in `<metadata><desc>`. A file without that marker is
  a course marks file, never a saved plan.
- An export never leaves this app smaller than the screen: files over the limits are refused with a
  clear message, not trimmed.

## Export choices

The Plan Results download menu holds these entries (SCRUM-1491). A saved plan uses the same entries;
**Planned route** renders the stored numbers and carries the saved plan's own payload.

| Export intent | Menu entry | GPX shape | Marker | File name | Import result |
| --- | --- | --- | --- | --- | --- |
| Course marks only | **Marks for course** | `wpt` marks only; no `trk`, no `rte` | none | `<name>-marks-<YYYY-MM-DD>.gpx` | Course marks: reads the `wpt`, asks before ignoring anything else |
| Waypoints only | **Waypoints for track** | one `trk` whose points are the plan waypoints (`<name>` = kind and id); no `wpt`, no planned line | none | `<name>-waypoints-<YYYY-MM-DD>.gpx` | Waypoints only: reads the named track points as plan waypoints (SCRUM-1492) |
| Plan with marks and waypoints | **Marks and waypoints** | `wpt` marks plus one `trk` whose points are the waypoints; no planned line | none | `<name>-marks-waypoints-<YYYY-MM-DD>.gpx` | Course marks: reads the `wpt` and asks before ignoring the waypoint track |
| Sailable route plan | **Planned route** | `wpt` marks plus one `trk` of the planned line, with times and named waypoint points | `plan export` | `<name>-planned-route-<YYYY-MM-DD>.gpx` | Saved plan when the plan payload is present (below); otherwise the clear "saved plan export not supported" refusal |

A **saved plan** export uses the **Planned route** shape and adds the plan payload below. **Marks
and waypoints** is a transfer of the two objects to another plotter or planner; it is not a saved
plan and does not round trip the schedule.

### The planned line shape

A plan export writes, in GPX 1.1 schema order:

1. `<metadata>`: `<name>` as `<boat> - <course>`, `<desc>` as `plan export`, `<time>` as the plan's
   start in UTC, and `<extensions>` with the plan payload when a saved plan is exported.
2. One `<wpt>` per course mark, in order, with `<name>Mnn</name>`, `<cmt>role: ...; side: ...</cmt>`
   and `<desc>` the readable mark name.
3. One `<trk>`: `<name>` as `<boat> - <course>`, `<desc>` with the navigation notice, provenance and
   warnings, and one `<trkseg>` with a `<trkpt>` for each solved track point. Each point carries
   `<time>`; a mark's label is the `<name>` of the point where the line meets it, and a plan
   waypoint is named `<kind> <id>` (`start WP01`, `tack WP02`, `user WP03`, and so on). Points
   past a finish mark remain on the track with no name.

### The plan payload

Only a saved plan export carries the payload. It sits in `<metadata><extensions>` as one text
element in its own namespace, so other plotters ignore it and the file stays GPX 1.1 valid:

```xml
<extensions>
  <plan xmlns="https://github.com/amesclar/sailboat-race-routing/gpx/plan/1" version="1"><![CDATA[{
    "format": "sailboat-plan-export/1",
    "name": "Saturday",
    "created_at": "2026-12-07T10:00:00Z",
    "inputs": { "course_name": "...", "request": { "...": "..." }, "...": "..." },
    "plan": { "legs": [], "waypoints": [], "depth_plans": {} }
  }]]></plan>
</extensions>
```

- `format` and the namespace version both say 1. The reader refuses any other version with a
  clear message and changes nothing.
- `inputs` and `plan` are the stored `saved_plans` payload, frozen as saved. The importer never
  re-evaluates weather, and it does not trust the stored boat, polar, course or leg ids to point at
  rows on another stack. The marks and waypoints already appear in standard GPX elements; the JSON
  is the exact schedule and the metadata needed to show it as a saved plan.
- The payload is small JSON, but the whole file stays under the 2 MiB import limit. An export that
  would exceed that limit is refused at the source with a clear 422, not truncated. The server
  writer (`gpx_document`, SCRUM-1505) checks both the waypoint and route-point limits and the whole
  file size before the response leaves.

## Import choices

**Upload GPX** in Plan Setup is one pulldown. The list grows as each import path lands; the entry
chosen says the intent, and the file is checked against that intent before anything changes on the
chart.

| Import intent | Menu entry | File shape read | What changes | Refusals |
| --- | --- | --- | --- | --- |
| Course marks | **Marks for course** | `rte` / `rtept`, else two or more `wpt`, else `trk` / `trkpt`; the course import rules in [gpx-import.md](gpx-import.md) | The course marks on the chart and the leg's stored course; asks first when the file holds a part the chosen intent ignores | The course import refusals and the 2 MiB / 100-point limits in [gpx-import.md](gpx-import.md) |
| Course waypoints | **Waypoints for track** | One `trk` whose points are named `<kind> <id>`; no `wpt` | Adds the plan waypoints with their ids and kinds (SCRUM-1492) | A file with no named waypoints, a marker file, or more than the point limit says what is missing or too large |
| Sailed route data | **Waypoints for track** (same upload, when the `trk` is a sailed line) | One `trk` / `trkpt` with positions and optional times | Stores the leg's `sailed_track` (name, points, source file), draws it as a grey dashed line, does not use it in the planner and does not export it (SCRUM-1492) | A file with fewer than two track points, or a file declaring the saved-plan marker, is refused |
| Saved plan | **Planned route** | A GPX with `<metadata><desc>plan export</desc>` and the versioned plan payload above | Restores the marks, the waypoints (including the user-moved lock) and the frozen schedule on the current leg, then saves it as a new saved plan with a new id (SCRUM-1426, SCRUM-1504, SCRUM-1505) | A marked file without the payload (an older export), a bad or unsupported payload, or a payload over the limit is refused with a clear message; no saved row is written |

A marked file is never read as a course. A file without the marker is never read as a saved plan.
An upload that is refused changes nothing on the chart, the leg or the saved plan list.

## User flow

1. **Download.** In Plan Results, press **Download** and choose one entry. The app checks the
   choice first: **Marks for course** needs at least one mark; **Waypoints for track** needs a plan
   with waypoints on screen; **Marks and waypoints** stops only when there are no marks and no
   waypoints; **Planned route** needs a fresh or saved plan on screen. When the screen holds a part
   the chosen file does not carry, the app asks once before it writes the file (the SCRUM-1491
   confirmation). The file is named as in the table above and downloads in the page, except
   **Planned route**, which comes from the server.
2. **Upload course marks or waypoints.** In Plan Setup, press **Upload GPX**, choose the entry and
   pick the file. The app reads the file in the page, shows what it read and what it ignored, asks
   before replacing marks already on the chart, and fits the chart to the result. Course marks are
   stored as a course on the leg; waypoints and a sailed track are stored on the leg without
   changing the course.
3. **Upload a saved plan.** Choose **Planned route**, pick the file and read the summary: plan name,
   marks, waypoints and start. Press **Restore plan** to open the frozen schedule on the chart and
   save it as a new saved plan on the current leg. The app never overwrites an existing saved plan
   and never re-plans the legs.

The words **upload** and **download** are used in the controls, questions and messages; the page
names `docs/gpx-import.md` and this page keep their names.

## Limits and refusals

| Item | Limit | Why |
| --- | --- | --- |
| Any GPX upload or export | 2 MiB | Parsed in the page; a normal course is a few kB and a dense track is hundreds of kB |
| Course marks in a GPX | 100 | Matches `MAX_GPX_WAYPOINTS`; a course that cannot come back should not go out |
| Planned route points | 2 000 | Matches `MAX_ROUTE_POINTS`; far past a coastal race |
| Course marks import | At least 2 points after the 3 m collapse | One point is not a course |
| Plan payload | `format` and namespace version 1 | A newer file is refused by name, never partly read |
| Plan export size | Must stay under 2 MiB | The importer limit is the same on both sides |

## Child tickets

Each child is 8 points or less. **Done** items are already in the code; the rest are open and
linked to SCRUM-1481.

| Ticket | Scope | Points | Depends on |
| --- | --- | ---: | --- |
| SCRUM-1491 (Done) | Download and Upload GPX pulldowns; the four download entries and their shapes; course marks upload | 5 | — |
| SCRUM-736 (Done) | The course import contract and the **Marks for course** path | 5 | — |
| SCRUM-1492 | Upload a named waypoint track and a `trk` as the leg's sailed track; add **Waypoints for track** to Upload GPX | 5 | — |
| SCRUM-1505 (Done) | Plan export payload: write the versioned plan JSON in `<metadata><extensions>` and keep the canonical planned-line shape; add the 2 MiB export refusal | 5 | — |
| SCRUM-1504 | Import API: store an imported saved plan as a new saved plan on the leg without re-evaluating | 5 | SCRUM-1505 |
| SCRUM-1426 | Saved plan upload flow: recognise the marker and payload, restore marks, waypoints and frozen plan, and save the new row through SCRUM-1504 | 5 | SCRUM-1505, SCRUM-1504 |

Total open work: 20 points.

- The **Course marks** import and the four download entries are already delivered by SCRUM-736 and
  SCRUM-1491; this design records their shapes and adds no new ticket for them.
- SCRUM-1492 covers both the **Course waypoints** and **Sailed route data** intents because one
  `trk` file carries both the named points and the sailed line.
- SCRUM-1426 remains the user flow; the export payload and the server store are split out so each
  ticket stays at 5 points.

## Tests

- Export shapes: the four download entries produce the elements and markers in the table; the
  planned route validates against GPX 1.1; a saved plan export carries the versioned payload; an
  export over 2 MiB is refused.
- Import: each intent reads its own shape; a marked file is refused without the payload; a bad or
  newer payload writes nothing; a restored plan contains the frozen numbers unchanged; course
  imports keep the [gpx-import.md](gpx-import.md) tests.
- Documentation: `python3 scripts/rules.py check` passes.
