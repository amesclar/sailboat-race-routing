# Waypoint tracks: GPX import and on-map editing — intake and findings

Epic: SCRUM-741 (held there as a comment; the file itself is in the workspace at `notes/`)
Date: 2026-12-07
System: sailboat-race-routing

## The crew's request

> As a sailboat race planner I would like to upload a set of waypoints in GPX format into sailboat-race-routing application so that the application can connect them showing a track reflecting the race course / nominal track. Once visible in the app I would like to move, delete, add waypoints and have the app update the track. Editing may involve splitting tracks and deleting tracks.

## How the code answers it today

- The course is one `Waypoint[]` held in the page (`App.tsx`), drawn by `CourseMap` as a single GeoJSON `LineString` (`course-line`). A click on the water appends a mark, a dragged marker moves one, and `CoursePanel`'s table edits name, latitude and longitude or deletes a row. That table lives inside the planning modal.
- GPX is **export only**. `apps/api/app/exports.py` writes GPX 1.1 for a planned leg and `app/gpxcheck.py` validates it against the vendored schema; nothing reads a GPX file.
- Nothing is stored server-side: reloading loses the course, so there is no save, reopen or per-device story.
- There is no notion of a selected mark, no split or join, no undo, and the list under the chart is not connected to the markers.

So the request is not a file picker on top of today's page. It needs an editing model (selection, split/join as editorial state), an import path with real fixtures, and map interaction that keeps one track in the end.

## Questions put to the crew, and the answers

**1. A race now seems to hold more than one track ("splitting tracks and deleting tracks"). How should the course be modelled?**

> Splitting/joining tracks is mainly for editing purposes; the final result should be a single track. However we should consider multi-day events with a stop-over — essentially day 1 race followed by day 2 race etc. Should they be separate race plans (probably — let's go with that): one track per race plan, but splitting supported to help with editing.

**2. Which parts of a GPX file do we accept, and what does each become?**

> Not sure — I need to create an example race course and export it to answer the question. Let's create a spike to evaluate GPX file ingestion.

**3. Should an imported and edited course survive a reload or a different device?**

> Session-only for now, like today's course; no save, no export until a follow-up ticket.

**4. When the crew splits a track, where is the cut made and what happens to a plan already computed over it?**

> Cut at the selected waypoint or on the selected leg; the plan is discarded and must be re-planned.

**5. Which existing SCRUM-672 tickets belong in the new epic?**

> SCRUM-736 (GPX import) plus the five waypoint viewing/editing items proposed earlier (none were filed).

## Decisions

- **D1 — One track per race plan.** The race plan owns an ordered waypoint list, as today. Splitting and joining are editorial aids on that single list, not a stored collection of tracks; the course confirmed for planning is one continuous track.
- **D2 — A multi-day event is several race plans.** Day 1 and day 2 are separate plans, not one course with a break at the stop-over. No cross-day ordering, no "whole event" view, in this epic.
- **D3 — Session-only.** Import and edits live in the page exactly as the course does now; no database row, no reopen, no GPX export in this epic.
- **D4 — The cut is explicit and the plan is invalidated.** A split is made at a selected waypoint or on a selected leg, and any computed plan is discarded with the crew told to re-plan. No partial re-planning.
- **D5 — GPX element coverage is decided by evidence, not now.** Whether `wpt`, `rtept`, `trkpt`, multiple `<trk>` and `<trkseg>` are accepted is settled by a spike that uses a real course the crew exports plus organiser files.

## What this changes in the implementation

- The ordered list gains an editorial break: the drawn line stops at a split, the legs on either side are not connected, and confirming the course produces one track again (join). Export and plan labels (`WP01..WPn`) follow the same order.
- The map gains selection: a marker can be chosen without moving it, so a popover or the list can act on it. Clicking to add and dragging to move stay as they are.
- Course editing has to work outside the planning modal, because viewing and correcting marks is not the same act as planning legs. The Course drawer is the precondition.
- A split, join, delete, insert or reorder after planning must invalidate the plan rather than leave a schedule that describes a course that no longer exists.

## Execution tickets

| Ticket | Type | Points | What it does |
| --- | --- | --- | --- |
| SCRUM-747 | Task (spike) | 3 | What race-course GPX files actually contain: the crew's own exported course, organiser files, `wpt`/`rte`/`trk`, segments, timestamps and elevation, names and size; fixtures plus the decision that sizes the import. |
| SCRUM-736 | Story | 5 | Import a GPX course in Route planning, per the spike: names, ordering, duplicate collapse, refusal by line, replace or append, the confirm gate, round-trip test. Moved from SCRUM-672. |
| SCRUM-754 | Task | 2 | Fit the chart to the imported course after a successful import, so the whole route is on screen; a refused import leaves the view untouched. |
| SCRUM-748 | Story | 3 | Course drawer: the marks live in a persistent Course tab in the Panels drawer, editable without the planning modal. |
| SCRUM-745 | Story | 5 | Select a mark to edit in place: popover with name, latitude, longitude and Delete; drag still moves; Escape closes. |
| SCRUM-742 | Task | 2 | Keep the list and the map in step: selecting or hovering a row highlights and pans to its marker, and the reverse. |
| SCRUM-749 | Story | 3 | Insert and reorder marks, renumbering `WP01..WPn` on the map, in the list and in exports. |
| SCRUM-743 | Task | 2 | Undo the last course edit: add, move, delete, rename, import or split. |
| SCRUM-746 | Story | 5 | Split the track at a selected waypoint or leg, and rejoin it; a plan computed before the split is discarded and re-planning is asked for. |
| SCRUM-744 | Task | 2 | ADR 0004: one race plan is one track, a multi-day event is separate plans, splits are editorial, the course is session-only. |

Order: SCRUM-747 → SCRUM-736 → SCRUM-754; drawer → popover → list sync → insert/reorder → undo; split/join after selection exists and after SCRUM-735 (zoom), which blocks SCRUM-746. The ADR can land with any of them.

## Review of SCRUM-672's children

- **Moves:** SCRUM-736 only. It is the import story, which is this epic's first slice.
- **Stays in SCRUM-672:** the chart shell and its polish — SCRUM-709 (overlay control), SCRUM-735 (zoom/compass), SCRUM-737 (place search), SCRUM-738 (values on the chart), SCRUM-739 (geolocation), SCRUM-740 (stale placeholder reasons), and the older backlog items. None of them becomes track editing.
- The five waypoint items were never filed under SCRUM-672, so they are created here rather than moved.
- **Cross-epic dependency:** SCRUM-735 (zoom and compass) stays in SCRUM-672 as chart-shell parity, but it blocks SCRUM-746 — a cut on a leg is not usable without deliberate zoom.

## Out of scope

- Saving or reopening a race plan; GPX export of an edited course (D3).
- A whole-event view across days, or a course that spans a stop-over (D2).
- Re-planning only the legs a split did not touch (D4).
- Track smoothing, simplification, or following a GPX's recorded timestamps.
- Nautical-chart layers, place search and the other SCRUM-672 chart-shell work.

## Still open

- The spike's answer on GPX element coverage (Q2) — it decides the import ticket's scope, not this epic's shape.
- Whether the planning modal survives once the Course drawer exists; not decided here, and no ticket is filed for removing it.
