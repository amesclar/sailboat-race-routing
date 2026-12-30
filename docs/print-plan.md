# The printed plan

A print-only copy of the plan (SCRUM-830): the chart as one picture — the track, every mark with its
symbol, the sail changes and the weather glyphs — followed by a per-mark list and the schedule's own
tables. The control is **Print the plan (map and tables)** in the drawer, beside the three exports; it
is `apps/web/src/PlanPrint.tsx`, and what the copy reads is decided in `apps/web/src/printing.ts`.

The PDF export is unchanged and remains all tables: this is the browser's print, for a crew that wants
the picture on paper. Nothing new is served, and the print is a file the crew saves, not a delivery.

## What the copy carries

| Part | Where it comes from |
| --- | --- |
| The chart picture | The live MapLibre canvas, captured at the moment of printing |
| The marks on it | The chart's own markers, projected to fractions of the picture |
| The sail changes | The plan's legs where the sail differs from the leg before |
| The weather glyphs | The chart's own SVG, placed where the plan sampled wind and current |
| The marks table | `markRows(course)`: frame, name, five-decimal position, constraint, comment |
| The plan's numbers | The `Schedule` component itself, so the paper and the screen cannot disagree |

The schedule's current direction prints in the **Bearings** format chosen in Settings — degrees,
compass points, or the same chevron glyph the chart readout draws (SCRUM-1272). The sheet carries
the screen's table since SCRUM-1355: Leg, Sail, Tack, SOG, TWS, TWA, SOW, CUR, distance and ETA,
with no Wind ° column and no totals sentence under it. A leg that changes sail carries one row per
change under its leg row on paper too (SCRUM-1122), because the sheet draws the same component.
The API's PDF download is unchanged.

The line is a layer in the canvas, so the sheet carries the line the screen draws — the route the plan
solved when it has one (SCRUM-921), and the chords between the marks when it does not.

The marks, sail changes and glyphs are DOM markers over the canvas, not layers in it, so the canvas
alone would print a track on a chart with nothing on it. The capture therefore returns the image plus
each marker's position as a fraction of the picture's width and height, and the print view draws them
back over the image at any size. The canvas is created with `preserveDrawingBuffer`, because a copy
taken after the browser has cleared the drawing buffer can come back empty.

The picture's resolution is the canvas's own: its CSS size times the device pixel ratio. On a typical
laptop screen that is about 2 400 px across, which at A4's printable width is roughly 300 dpi — a
screen capture, not a re-render at a print DPI.

## The base it may use

A print is a **copy**, not a display, and the two are licensed differently. The rows this app may
capture are the ones it licenses for redistribution — NOAA, CHS, Open Waters Seamap (with
OpenStreetMap) and the plain water — and each carries its own credit line, which the figure prints
with the account's own "Not for navigation" notice.

Esri's basemap terms cover a live display and Google's terms do not allow its tiles to be stored or
printed outside a live Google map, so those two rows are marked `printable: false` in
`apps/web/src/chartSources.ts`, with the reason in the service's own terms. `chartPrintable` reads
that flag; printing on one of them is not attempted, and the copy says why in place of the picture.

The print itself is never blocked by that flag (SCRUM-872): the tables, the marks list and the
schedule are the page's own work, so the press always opens the dialog and the sheet always prints.
Only the label and the picture follow the chart: **Print the plan (map and tables)** on a chart the
licence lets the page copy, **Print the plan (tables)** on one it does not.
The tables still print: the refusal is about the image, not the plan.

## A mark off the chart (SCRUM-1098, SCRUM-1332)

The picture is the chart's view, not the course. If a mark is outside that view, the pinned Plan
Results action bar says so beside the export and print buttons, in an orange warning with the count
(SCRUM-1463; it stays visible while the panel scrolls):

`2 of 12 marks are off the chart and will not print. Adjust the view, or press Show all marks.`

The warning and the **Show all marks** button share one row in the pinned action bar immediately
above the export and print buttons (SCRUM-1334, SCRUM-1463): the warning text on the left, the
button on the right. The print sheet is unchanged and carries no actions. **Show all marks** fits the chart
to the whole course, leaving room for the drawer. The warning and the button show while at least one
mark is off the chart, and both go
when every mark is in view. A plan whose marks are all in view prints as it did before: no warning,
one page, no extra button.

Printing is never blocked: the press takes the chart as it is, one page. When a mark is off the chart,
the sheet carries the count too — `2 of 12 marks are off the chart and are not in the picture.` The
tables, the copy, the caption and the sail chips do not change.

The chart is drawn only where the capture had water, so a mark the camera left out of the view stands
on the white of the page if the crew prints without showing all marks.

## What it does not do

- **No print-resolution re-render.** The picture is the canvas at its own size, captured once.
- **No second capture for a mark off the view.** The parts and the smaller picture move and scale the
  one capture; water the chart did not draw is white on the sheet.
- **No server-side map.** The API's PDF stays tables; drawing and licensing tiles server-side is not
  part of this change.
- **No page-size control.** The sheet sets its own page (SCRUM-1048): an `@page` rule at the foot of
  `index.css` names letter portrait and a 12 mm margin, so the plan looks the same on any printer.
  The browser's print dialog still owns the headers.
- **No vector chart export** and no change to the GPX or CSV.
- **No new mark list on screen.** SCRUM-819 removed it; it returns here because a print is the one
  place it can be read without the map.

## Checking it

`apps/web/src/printing.test.ts` proves the sail-change rule, the constraint wording and the mark
list, including a 20-mark course. `apps/web/src/PlanPrint.test.tsx` proves the copy's numbers, the
picture and its overlays, the refusal for Esri, the missing-picture case, and that the widest table
takes the page's width with no minimum. `scripts/tests/test_print_page.py` reads the stylesheet and
holds the `@page` rule at its size and margin (SCRUM-1048), because a page size is not something the
browser runner can measure.
`apps/web/src/RunPage.test.tsx` proves the button prints once and the copy leaves the document when
the dialog closes. `apps/web/src/chartSources.test.ts` holds the two unprintable rows. The count, the wording, the three
choices and the parts are proved by `apps/web/src/printing.test.ts` and
`apps/web/src/PlanPrint.test.tsx` (SCRUM-1098); where the marks land on the paper is the eye check in
[manual-checks.md](manual-checks.md). What only a
person's eyes settle — whether the marks land on their marks, whether the page breaks fall between the
picture and the tables — is in [manual-checks.md](manual-checks.md), under SCRUM-830.

**The three states are on the picture** (SCRUM-1107). The picture is the chart's own canvas, so a
planned leg prints as a solid line, a gap as short dashes and the legs after it as long dashes. The
key that names them is a screen control and does not print; the schedule on the sheet names the same
states beside their legs.

**A gap prints** (SCRUM-1105). The sheet prints the plan's warnings, so a plan with a gap carries the
leg's sentence and the owner's line (`These legs are estimated. Please update the segment marked
"Gap" and replan.`) under the schedule. The print is for reading; the exports are the files that
refuse while the gap is open, because a chartplotter cannot sail a hole.
