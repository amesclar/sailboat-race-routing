# The GPX course import contract

GPX was export-only until SCRUM-736: `app/exports.py` writes a course and `app/gpxcheck.py`
validates it against the vendored schema. SCRUM-747 measured real files so the import would be
built against evidence instead of a guess, this page is that decision, and
`apps/web/src/gpx.ts` implements it — parsed in the page, so no file leaves the browser, with the
control in `apps/web/src/GpxImport.tsx` beside the sample course. The fixtures are committed at
[`apps/web/src/fixtures/gpx`](../apps/web/src/fixtures/gpx) with their provenance and checksums
beside them.

## What the files actually contain

Eight files: the crew's own export, this planner's own export, two courses built from NOR/SI tables,
and four written for the shape or the check they exercise. The last column is the rule it forced.

| File | Shape | Points | Per-point elements | Names | What it forces |
| --- | --- | --- | --- | --- | --- |
| `2026-RTC-NOR-SI-course-day1.gpx` (built from a supplied NOR/SI table) | one `<rte>` of `rtept` | 12 | `name`, `cmt` | `Start - Lydia Shoal`, `Blakely Island`, … | a note that names the side to leave a mark on, which the import reads as a constraint (SCRUM-895) |
| `2026-RTC-NOR-SI-course-day2.gpx` (built from a supplied NOR/SI table) | one `<rte>` of `rtept` | 14 | `name`, `cmt` | `Start - Battleship Island`, `Stuart Island`, … | the same prose side, a short-course line that gives no side, and a finish whose note mentions the committee boat's side without naming one for the mark (SCRUM-898) |
| `round-whidbey-2026-navionics-rte.gpx` (the crew's own export) | one `<rte>` of `rtept` | 20 | `name` only | `WP1aba039c-001` … `-020`, 14 characters, numeric suffix out of order | the document order is the only order; no elevation and no timestamps; a `<time>` inside `<rte>` is not in GPX 1.1, so a schema check would refuse the crew's own file |
| `planner-export-sample-course.gpx` (written by this repository's exporter) | `<wpt>` and `<trk>` in one file | 3 + 3 | `name`, `desc` | `WP01` with `<desc>Start</desc>` | both shapes at once: the waypoints are the marks, and the label is not the name |
| `plotter-track-multi-segment.gpx` (invented) | one `<trk>`, two `<trkseg>` | 12, one position repeated | `ele`, `time`, `name`, `cmt`, `desc`, `sym` | `Start`, `Bøje 3`, `Finish`, the rest unnamed | segments concatenate; elevation and time have no place in a course; a description on an unnamed track point is a note |
| `marks-only-wpt.gpx` (invented) | five `<wpt>`, no route or track | 5 | `name`, `cmt`, `desc` | `RC Signal Boat`, `Allen Shoal`, … | a mark list with no order but the document's, and the rounding instructions arrive as comments |
| `empty-track.gpx` (invented) | `<trk>` with an empty `<trkseg>` | 0 | — | — | a well-formed file with no course in it is refused, not imported as zero marks |
| `small-rounding-course.gpx` (invented) | one `<rte>` of `rtept` | 6 | `name`, `desc` | `Start`, `Alcatraz West`, … | a course short enough to test a check in seconds: six marks, 4.79 nm, in water the depth grid records, with the second leg drawn straight across Alcatraz and a charted shoal (SCRUM-916) |

The real course is 63.57 nm open between its points; closing it would invent an 8.85 nm leg, so a
course is never closed. What the files do **not** carry, in any of them, is a comment on every
point: the crew's own file has none at all.

## The decision

### 1. Which points are the course

One shape wins, the others are ignored, and they are never merged:

1. `rte` / `rtept` — a route, in document order. Every `<rte>` in the file, concatenated.
2. otherwise `wpt`, when the file holds two or more — the marks, in document order.
3. otherwise `trk` / `trkseg` / `trkpt` — a recorded line. Every track and every segment,
   concatenated.
4. otherwise the file is refused.

The import says which shape it read and what it ignored ("read 20 marks from the route; the file's
track was ignored"), because a crew that gets the wrong one has to see why. A route is the course
somebody planned; waypoints are the named marks; a track is a line that was sailed and is the only
shape with hundreds of points. Waypoints before tracks is also what makes the planner's own export
round trip with its names, since its `<wpt>` carry them and its `<trkpt>` carry only labels.

### 2. Segments, repeated points and the end

More than one container is one course: several `<rte>`, or several `<trk>` with several `<trkseg>`,
concatenate in document order and the import warns how many it joined, because each join is a
straight line the crew should look at. An empty segment is skipped rather than refused. Two
consecutive points closer than **3 m** are one point: a logger that wrote the same fix twice must
not become a zero-length leg. Points that repeat **non-consecutively** are kept, because a course
legitimately revisits a mark — a start and finish at the same buoy is a course, not a duplicate.

The last point is the finish. Nothing is closed back to the first.

### 3. Labels, names and notes

Labels are generated by position after collapsing, `WP01..WPn`, by the same rule the server uses
(`waypoint_labels`), so the map, the plan, the GPX and the CSV name a mark the same way.

A mark's own name is resolved point by point:

| Case | Name | Note |
| --- | --- | --- |
| `<name>` is present and is not `WP` followed by digits | `<name>` | `<cmt>`, else `<desc>` (the description did not supply the name) |
| `<name>` is `WP` followed by digits and `<desc>` is present | `<desc>` | `<cmt>` only |
| `<name>` is absent and `<desc>` is present, in a route or waypoint file | `<desc>` | `<cmt>` |
| `<name>` is absent and `<desc>` is present, in a track file | `WPnn` | `<cmt>`, else `<desc>` |
| none of them | `WPnn` | none |

The first row is the crew's real file and the second is the planner's own export, so a course that
leaves the app comes back with its readable names. The fourth row is why a track point's
description is a note: a chartplotter writes no names on a log, so what it puts there is what the
crew wrote. Text is trimmed, internal whitespace collapsed, and a name is cut at 120 characters,
which is the column it is stored in.

### 4. What is ignored

Elevation, timestamps, symbols, types, links, metadata and extensions. A course is positions in
order; the planner plans wind and current for a day, it does not replay a recording (epic decision
D3). **The file is not schema-validated.** The crew's real export is not valid GPX 1.1 — it has a
`<time>` inside `<rte>`, carrying epoch seconds — and every routing app reads it. Validating on
import would refuse exactly the file this feature exists for, so the reader is lenient about
everything it does not read. The GPX 1.1, GPX 1.0 and no-namespace forms are all accepted; any
other root element is refused naming what was found.

### 5. Limits

| Limit | Value | Why |
| --- | --- | --- |
| File size | 2 MiB, refused before parsing | A 20-point route is 2.5 kB and a dense track log is hundreds of kB; nothing legitimate for a course is larger, and the file is parsed in the page |
| Fewest points | 2 | One point is not a course |
| Most points | 100 | `MAX_GPX_WAYPOINTS`, the export's own limit: a course that cannot be exported back to the plotter should not be importable |

### 6. Refusals

Every one of them imports nothing — the course is replaced only by a file that was read whole.

| Condition | What the crew is told |
| --- | --- |
| Larger than 2 MiB | the limit and the file's size |
| Not XML, or malformed | the parser's own message with the line |
| Root element is not GPX | the root element that was found |
| No `rtept`, fewer than two `wpt`, no `trkpt` | the file has no course in it |
| A point with no `lat`/`lon`, a value that is not a number, or one outside ±90 / ±180 | the point's position in the file and the value read |
| Fewer than two points after collapsing | a course needs at least two marks |
| More than 100 points after collapsing | the count and the limit |

A malformed file is never half-imported and a warning is never a refusal: joined segments, dropped
duplicates, a truncated note and a substituted name are reported, not rejected.

### 7. A note is carried, and the side it names is obeyed

Round Whidbey carries no comment on any point, so the import must not assume one; when one is
there, rule 3 keeps it, and [SCRUM-758](https://nehes.atlassian.net/browse/SCRUM-758) shows and edits
it.

A note is prose, so only a phrase that reads as an instruction sets a constraint (SCRUM-895): the
words `to port` or `to starboard`, or `port rounding` / `starboard rounding`, anywhere in the note.
"Keep to starboard", "leave Kellett Ledge to port" and "starboard rounding" all set that mark's
rounding side; "the starboard side is shallow" does not, because nothing says to leave the mark that
way. A note that names both sides is ambiguous, so it sets none and the warning names the mark. The
note is never removed or rewritten: it stays the mark's comment as well.

The constraint is stored, so the mark is a diamond with a P or S badge and a course saved from the
chart keeps it. It also steers the route from
[SCRUM-759](https://nehes.atlassian.net/browse/SCRUM-759): the plan passes a stated mark on that side
rather than through it ([router.md](router.md)), so a "leave to port" in the file changes the line.

## What the import does (SCRUM-736)

**Upload GPX**, then **Marks for course** sits under **Available courses** in the planning modal, and before any boat,
polar or race exists (SCRUM-767): the course is page state, so
a crew uploads the course first and plans it once the race and the polar are there. It takes a
`.gpx` file from disk. The file's marks replace the marks on the chart; when some are already
drawn the modal asks once — "Replace the 4 marks on the chart?" — before it does, so the choice
arrives at the moment it matters (SCRUM-892). It then says what it read — "Read 20 marks from the route; the file's 3 track points were ignored." — and what
it had to accept on the way: joined segments, dropped repeats, text cut to a column. `parseCourseGpx`
does everything above: the precedence, the segment joins, the 3 m collapse, the naming table, the
limits and every refusal. A refused file changes nothing on the map, and names the line the parser
stopped on or the point whose position is wrong. A note the file carried is kept on the mark
(`Waypoint.note`), and the side it names becomes the mark's constraint; showing and editing the note
is SCRUM-758. A stored course keeps each mark's note (`MarkNote`, carried in `MarkIn`/`MarkOut`),
so an import keeps its notes, a chosen stored course brings them back, and a new import over the
chart replaces them with the new file's notes.

**Download sample GPX** sits beside **Upload GPX**, then **Marks for course** in the course card (SCRUM-1201) and
saves `sample-gpx-course.gpx`, the five-mark fixture in `apps/web/src/fixtures/gpx/`, without asking
the server. Each mark shows one rule of section 7: a plain comment sets no side, a note leaves James
Island to port, a note keeps Kellett Ledge to starboard, a note naming both sides sets no side and
raises the warning for WP04, and the finish carries a plain note. A press only downloads the file;
it stores no course on the leg.

An import is stored, not only drawn: the file becomes a stored course on the leg with
`Imported from <file name>` as its source line, so it appears in the planning modal's **Available
courses** list and can be chosen again, planned by its id, or deleted (SCRUM-766). Choosing a stored
course replaces the marks on screen, and the list asks first when the chart holds marks nobody has
stored. Deleting refuses with the plan's name when a saved run still pins the course. An import stays one course edit, so SCRUM-743's undo covers it when that lands.

The chart follows the import (SCRUM-754): an organiser's course can be an ocean from the view on
screen — the chart opens at the first mark, or at Centre Start when there is none, and Centre Start
is Puget Sound — so a successful import fits the chart to the course's bounds, with padding so no
mark sits against an edge, and the schedule drawer's own width added to the right edge while it is
open, so a fitted course keeps every mark clear of the panel (SCRUM-1039). The box is measured from
the course the page holds, not from the file, so
an import whose marks were de-duplicated fits what is drawn, and an appending import fits the whole
course rather than the marks that arrived. A refused file bumps nothing and the view holds still.
There is one chart: it is the page's fixed layer under the modal and the results drawer alike, so the
fit is what the crew sees when the modal closes.

A stored course is recognised by what it is, not by its file's name (SCRUM-788): same count, same
order, same names and positions to five decimals (`sameCourse` in `waypoints.ts`). When the leg already
holds the course, the import writes nothing and asks — **Use the stored course** selects it, **Import
it again** stores the file as a second course. Deleting is the leg list's job and merging two courses
is not offered: the question only stops a duplicate being created by accident.

A plotter's file usually says nothing about which side a mark is left on, and a mark whose note names
no side arrives as a plain rounding. Where the note does name one, section 7 reads it. The chart is
where a crew changes either: clicking a marker opens its modal
(SCRUM-745, SCRUM-819) and its **Course routing constraint** — round it, keep to port, keep to
starboard — is a value in a closed set, stored on the mark and read by the planner. The crew's own
words about the same mark go in the modal's **Comments**, which nothing but a person reads. That split
is the point: a rule a routing algorithm can act on is a constraint, and prose is an annotation.

The chart carries no list of the marks (SCRUM-812): a floating list of every `WPnn` and its name
repeated what the markers already said, covered a third of a twenty-mark course, and offered nothing
to click. What replaces it is the import's own confirmation in a `role="status"` line — "Read 20 marks
from the route; the file's 3 track points were ignored." — read while the modal is still open, and
the numbered markers on the fitted course. A mark's name is in the modal its marker opens (SCRUM-745),
and the marker's shape says what it carries before it is opened (SCRUM-819): a circle is a plain mark,
a diamond is a routing constraint in that side's colour with a P or S badge, and an amber square is a
comment (the shapes were swapped in SCRUM-912). The letter sits on the side it names: **P** on the
mark's left, **S** on its right (SCRUM-848). A mark with both reads as constrained — the constraint is what the planner acts on — and the
comment is still in the modal. The chart carries no key of those three shapes (SCRUM-883): the modal
that opens a mark names them, under the line saying what that mark reads as, because a crew reads the
key when it is changing one and not before.

The fit asks the chart for a camera move only when the chart can take one (SCRUM-789, SCRUM-814). A
cold page is still loading its style when the crew imports, and a move asked for then is lost: the
chart draws at the centre the map was constructed with — Puget Sound — and reads as an import that
did not land. So `courseFitter` (`apps/web/src/mapView.ts`) fits straight away once the chart has
drawn its style and otherwise holds the one waiting fit until it has, the later import replacing the
earlier one because a fit is about the course on screen.

Readiness is the first `style.load`, recorded by the map itself — never `isStyleLoaded()`. That one
waits for every source to finish, so a chart fed by a slow external service reports not-loaded for
as long as its tiles stream, and a fit gated on it is held indefinitely (the second attempt at this
defect, SCRUM-789). `style.load` has the opposite property: it fires as soon as the style is built,
which is exactly when a camera move becomes visible. The same fitter frames a course the page
already holds — a reload, or a stored course chosen from the leg's list — once, on the first
`style.load`, so a chart change or a second style load does not undo a view the crew has adjusted.
The canvas follows its layer through a `ResizeObserver`, because MapLibre tracks only the window: a
chart mounted before its layer has a height otherwise draws nothing until something resizes it.

When a fit still does not happen, the page can be made to say why (SCRUM-815): opened with
`?debug-map=1`, the chart records each decision into `window.__mapTrace`, newest last and capped at
200 entries — the mount with its container size, every `style.load`, each fit request with the
token that asked for it, the camera on either side of every `map.fitBounds`, MapLibre's own errors,
resizes, and the moves that follow. `window.__plannerMap` names the map itself, so the console can
also ask it for `getBounds()`, `getZoom()` or `getStyle()`. One paste,
`copy(JSON.stringify(window.__mapTrace, null, 2))`, answers whether the fit was refused, deferred,
or applied and then undone by something else. The flag is read from the query string on every call
and the page keeps nothing without it (`apps/web/src/mapTrace.ts`).

`courseBounds` computes the box and is tested on an empty course, one mark, a course with no spread
in one direction and the extremes of several marks; `courseFitter` is tested against a stand-in for
the map — fitting a chart that has drawn, holding a fit for one that has not and releasing it
unchanged on `style.load`, keeping only the later of two waiting imports, fitting again without
waiting twice, and asking nothing of an empty course. The map itself is not instantiated under test,
so the other half is a browser check: import a course an ocean from Puget Sound on a cold page and
the chart ends on the course.

The tests are the six fixtures read verbatim, the naming cases, the collapse and the kept
non-consecutive repeat, each refusal above, the planner's own export read back to the same three
marks in the same order and positions with the names `Start`, `Peapod Rocks` and `Finish`, the
bounds above (`apps/web/src/waypoints.test.ts`), and the control's two modes
(`apps/web/src/gpx.test.ts`, `apps/web/src/GpxImport.test.tsx`).

For the newer export choices and the saved-plan import flow, see
[gpx-export-import.md](gpx-export-import.md) (SCRUM-1481): it fixes the `wpt` / `trk` shapes for the
four download entries, the versioned plan payload for a saved plan export, and the Upload GPX choices
for waypoints, sailed track data and a saved plan.

## Open

- **A second real organiser file.** Only one real export exists here, and it has no elevation or
  timestamps. A track log from the crew's own plotter would replace an invented fixture and settle
  whether a real log's point count and size match the limits above.
- **Whether the note should steer the route.** SCRUM-759 assumes it should, through the rounding
  side; a note that is only read by the crew would make that ticket unnecessary.
