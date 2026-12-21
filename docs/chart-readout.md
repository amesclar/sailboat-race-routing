# The chart's conditions, before a plan (SCRUM-738)

The chart greets the crew with its wind, current and waves. Until SCRUM-738 those words were the only
weather on the landing page: the tide and wave values lived in `ConditionsPanel`, inside the planning
modal, and existed only after a fetch — so a crew that had planned nothing saw no numbers at all. The
readout answers the other question: **what is it doing here, at this hour**, for the place on screen.

## The place and the hour

- **The place** is the start mark once a course is drawn, and the chart's centre while none is.
  `CourseMap` reports the settled camera on its own `moveend` (a pan or a zoom), so a crew that moves
  the chart reads the weather where they are looking rather than where the page opened. The centre
  the map opens on is `START_CENTRE` in `mapView.ts`, the same point the readout asks about until the
  camera moves.
- **The hour** is the time bar's step: the page's clock rounded down to the hour, plus the step's
  offset (`stepHour` in `chartConditions.ts`). Rounding down is deliberate — a page opened at 10:59
  and one opened at 10:01 both read the 10:00 hour, so the numbers do not change while a crew reads
  them. The footer names the hour as well as the step, because a bar that says `+2h` and a readout
  that says `12:00` are only reassuring when both are visible.
- **The window** is the shown hour and the five after it (`conditionsWindow`), the same six-hour shape
  the planning form asks for.

## What it shows

One panel, `ChartReadout`, four values:

| Row | Value | Provenance |
| --- | --- | --- |
| Wind | speed from a direction | `report.wind` — source, mode, resolution, age |
| Current | drift setting a direction | `report.current` — its stations are the source |
| Waves | height, period, `ref. only` | `report.waves`, or the API's sentence about why there is none |
| Tide | height at a named station and datum | `report.tide.provenance` |

Each row prints `source · mode[, resolution] · N h old` under the number. The mode is the API's own
word — `forecast`, `archived`, `prediction` — and it is not decoration: an archived reconstruction and
a live forecast read alike on a chart unless the page says which one it is showing.

The reading is the report's **nearest sample**, not an average of two neighbours. Interpolating would
produce a number no model published, and a tide read between two predictions is exactly the kind of
plausible invention this page refuses elsewhere.

## How a direction reads

The readout's wind and current directions follow the **Bearings** choice in Settings (SCRUM-874):
whole degrees, the nearest of sixteen compass points, or the barb and chevron glyphs with the
spoken direction kept for a screen reader. The schedule on screen and the printed plan follow the
same choice and name it in their Wind and Current headings (SCRUM-1272). The plan's numbers and the
stored values never change with the choice.

## What it is not

- **Not the plan's samples.** The plan samples wind and current at each leg's start and its schedule
  is the authority once one exists; the readout is the weather at a place and an hour, before and
  independent of any leg.
- **Not the layer control.** The bar's **Overlay** picker (SCRUM-709) is the page's one weather-layer
  switch; it keeps the choice in the browser and does not change what the chart draws yet, so the
  readout feeds it nothing and restyles nothing.
- **Not a fetch per scrub.** The panel refetches when the hour, the place or **Try again** changes,
  and on nothing else. Panning refetches because the place changed; a plan's time cursor does not
  move the readout, because the plan's own clock is SCRUM-843's.
- **Not interpolated, not forecast beyond the report.** A step whose hour has no answer from the
  service says so instead of holding the previous value.

## A failed fetch says why

`readableReport` refuses a body without wind and current hours, so an API that answers with something
else is a refusal rather than four blanks: the panel prints the API's sentence where the values would
be, with **Try again**. A successful answer is kept under the hour it was asked for, so a step change
never leaves last hour's numbers under this hour's clock while the new fetch is out.

## Tests

`chartConditions.test.ts` proves the hour, the window, the nearest sample, the missing series and the
formatting; `ChartReadout.test.tsx` proves the panel's values, provenance, units, missing rows and
failure state; `RunPage.test.tsx` proves the mount fetch with no plan, the hour the shell passes, the
start mark winning over the centre, and the retry. The one thing no unit test holds is the panel's
position over a real chart: jsdom has no WebGL, so that is `manual-checks.md`'s.
