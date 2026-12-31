# The README's pictures (SCRUM-933)

Three pictures show the page the README describes, with the planned course first. Each one is a
capture of `./dev stack` on port 8080, so the bundle is the production shape and its stamp is the
build's own. The rows here are the provenance; the [README](../../README.md) keeps only the pictures
and a one-line caption.

| File | What it shows | Size |
| --- | --- | --- |
| [planned-route.png](planned-route.png) | a planned course on the chart: the solved route and its sail changes, the route check with no blocking findings, the plan's clock and the Schedule drawer with its legs | 141 KB |
| [route-planner.png](route-planner.png) | Plan Setup on a confirmed course: the available courses list, Upload GPX, then Marks for course, the boat field and polar, and the readiness bar with Plan the route | 100 KB |
| [landing-page.png](landing-page.png) | the run page on load, the NOAA chart of Puget Sound at its start centre, the top bar with the stamp, the chart picker and the legend | 146 KB |

Each file is a palette PNG, 1440 px wide, under 400 KB, and the three together are under 1 MB.

## The capture

All three share one build, one browser and one course:

| Row | Value |
| --- | --- |
| Build | `v0.2.5-b3c4a7b` — `VERSION` 0.2.5 (the 0.2.6 iteration; the cut sets 0.2.6), commit `b3c4a7b`, a clean tree, no `-dirty`. The footer stamp and `/health` agree on `0.2.5-b3c4a7b` |
| Date | 2026-12-24 |
| Browser | Chromium 160.0.8195.19 (Chrome for Testing), headless, driven by Playwright 1.66.0 |
| Viewport | 1440 × 900 at 1× device pixel ratio, 100 % zoom, no devtools, the cursor off the canvas |
| URL | <http://localhost:8080/>, the production-shaped stack (`compose.yaml`, the same shape `./dev stack` builds) |
| Chart | NOAA ENC tiles fetched over the internet, Seamarks on, Depth off |
| Course | `apps/web/src/fixtures/gpx/small-clean-course.gpx` — five marks over 3.4 nm, invented for SCRUM-926 — imported in **Plan Setup**, stored and in use (`5 marks · 3.4 nm · v1 · stored …` with source `Imported from small-clean-course.gpx`) |
| Boat | `J/120 - Generic` with the generic seed polar, `generic polar · J/120 class table`, not verified |
| Start | 7 November 2026, 10:00, on the offline recording (`CONDITIONS_RECORDINGS` set): the recorded conditions for 2026-11-07. The plan reads the archived NOAA HRRR series (3 km) through Open-Meteo; tide at Friday Harbor 1.61 m |
| Route | `Plan the route` (the plan always routes over the water): the route check found no blocking findings and no warnings (it notes `No data for: wind and current series.`), and the plan solved the route leg by leg between the five marks, each leg on a 0.1 NM grid at 15° heading steps |
| Panels | the Schedule drawer open with its plan-legs key; the route check, the plan's clock and the sail-change chips left as the page drew them |

Picture 1 exists because that route passes the check. The README must not show a route the check
refuses, so a later round that cannot find one drops the picture and the caption with it.

## How to retake them

1. `./dev stack`, then wait for <http://localhost:8080/health> to answer and the chart to paint.
   The tiles come from NOAA over the internet, and they can be slow: on a slow link the chart needs
   up to half a minute, and the page says so while tiles are missing. Retake the picture only when
   no tile gap and no tile notice remain.
2. Open <http://localhost:8080/> at 1440 × 900 and dismiss the position notice with **Got it**.
   Take picture 3 (`landing-page.png`) on a fresh store, with the cursor off the canvas.
3. Open **Plan Setup**. In **Race** enter `2026 Round Whidbey`, 7 November 2026 and `Leg 1`, and
   press **Save the race**. Press **Upload GPX**, then **Marks for course** and choose
   `apps/web/src/fixtures/gpx/small-clean-course.gpx`; the course stores and comes in use. In
   **Start** set 7 November 2026 and 10:00.
4. Press **Plan the route**. Confirm the **Route check** reads **No blocking findings** with no
   warnings. When the Schedule drawer opens, press **−** on the chart twice and wait for the tiles.
   Take picture 1 (`planned-route.png`).
5. Open **Plan Setup** again and scroll the modal to the top so **Available courses** and **Boat and
   polar** are in view (the top bar reads **Plan Setup** with the feedback, copy and settings icons,
   and has no Find at ORC). Take picture 2 (`route-planner.png`). The footer's stamp must match
   `/health`, and the top bar carries no build (SCRUM-1020).
6. Compress each file to a palette PNG (256 colours) and check that it stays under 400 KB each and
   under 1 MB together. Replace this table's build stamp, commit, date and sizes with the ones the
   new capture carries.
