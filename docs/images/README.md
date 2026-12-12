# The README's pictures (SCRUM-933)

Three pictures show the page the README describes. Each one is a capture of `./dev stack` on port
8080, so the bundle is the production shape and its stamp is the build's own. The rows here are the
provenance; the [README](../../README.md) keeps only the pictures and a one-line caption.

| File | What it shows | Size |
| --- | --- | --- |
| [landing-page.png](landing-page.png) | the run page on load, the chart at its start centre, the top bar with the stamp, the chart picker and the legend | 143 KB |
| [route-planner.png](route-planner.png) | the route planning modal on a confirmed course: the stored course list, the import row, the boat row of three ways and the readiness bar | 74 KB |
| [planned-route.png](planned-route.png) | a solved route on the chart, the route check's warnings, the plan's clock and the schedule with its sail plan | 135 KB |

Each file is a palette PNG, 1440 px wide, under 400 KB, and the three together are under 1 MB.

## The capture

All three share one build, one browser and one course:

| Row | Value |
| --- | --- |
| Build | `v0.2.0-0c77f61` — `VERSION` 0.2.0, commit `0c77f61`, a clean tree, no `-dirty` |
| Date | 2026-12-10 |
| Browser | Chromium 159.0.8154.6 (Chrome for Testing), headless, driven by Playwright 1.65.2 |
| Viewport | 1440 × 900 at 1× device pixel ratio, 100 % zoom, no devtools, the cursor off the canvas |
| URL | <http://localhost:8080/>, from `./dev stack` |
| Chart | NOAA ENC tiles fetched over the internet, Seamarks on, the Depth grid off |
| Course | `apps/web/src/fixtures/gpx/small-clean-course.gpx` — five marks over 3.4 nm, invented for SCRUM-926 — imported in the modal, stored, and in use |
| Boat | `J/120 - J/120` with the generic seed polar, `generic polar — not verified` |
| Start | 7 November 2026, 10:00, the recorded conditions for 2026-11-07 |
| Route | `Plan the route` on that course: the check found no blocking finding and five warnings (`rounding_not_stated`), and the plan solved |
| Panels | the schedule drawer open; the route check, the clock and the chart legend left as the page drew them |

Picture 3 exists because that route passes the check. The README must not show a route the check
refuses, so a later round that cannot find one drops the picture and the caption with it.

## How to retake them

1. `./dev stack`, then wait for <http://localhost:8080/health> to answer and the chart to paint. The
   tiles come from NOAA, so the capture needs a connection.
2. Open <http://localhost:8080/> at 1440 × 900, dismiss the position notice if the browser is not
   allowed to share a position, and take picture 1 with the cursor off the canvas.
3. Open **Route planning**, save a race if the leg is not there, import `small-clean-course.gpx`,
   set 7 November 2026 and 10:00, and scroll the body so the course list and the boat row are in
   view. Take picture 2.
4. Press **Plan the route**. When the schedule appears, zoom out two steps and take picture 3. The
   footer's stamp must match `/health`, and the top bar carries no build (SCRUM-1020).
5. Compress each file to a palette PNG (256 colours) and check that it stays under 400 KB. Replace
   this table's build stamp, commit and date with the ones the new capture carries.
