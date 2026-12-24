# Plan Results: the schedule as collapsible leg sections

Design note for SCRUM-1264. No app code changes in this ticket. The wireframe is
[plan-results-leg-sections-mockup.html](plan-results-leg-sections-mockup.html).

**Status:** proposal for the owner to agree. It is drawn beside the open SCRUM-1312 mockup
review (revised 2026-12-24, SCRUM-1349). That review keeps the ten-column table and adds the
**Tack** column and the row options for sail changes. This note tests the other shape the owner
asked for on 2026-12-20: one collapsible section per leg instead of the table. The owner decides
which shape Plan Results takes. Nothing here is agreed until the owner marks the numbered parts of
the wireframe.

## What the drawer shows today

The description is `apps/web/src/Schedule.tsx`, with the clock behaviour in
[plan-timeline.md](plan-timeline.md).

- A **Schedule** heading, a conditions line ("Wind and current: …" or "entered by hand for this
  plan."), a gap box when the plan has one, and a reading line that names the leg under the time
  bar ("Reading at 07:24 — leg 2 of 5: WP02 → WP03.").
- Plain course warning sentences above the table (SCRUM-1096).
- One **ten-column table**: Leg (WP labels and mark names), Sail, distance, Wind (heading follows
  the Bearings setting), TWS, TWA, Current with its drift, Boat speed, Ground speed and Arrive
  (time and date). Each leg is one row; its warnings sit in a row under it; a leg off the polar's
  grid is tinted. The leg under the time bar is marked `aria-current="step"` and highlighted.
- The row follows the time bar: the boundary minute belongs to the leg ahead, and past the last
  arrival the last leg is marked. The drawer is 30 rem wide today, so the table scrolls sideways.
- A totals sentence, the off-sheet warning and **Show all marks**, and the export and print buttons.

At 30 rem the table needs a sideways scroll, and the SCRUM-1312 review widens the panel to 52 rem
(or 66% of the window) so it fits. This note tests whether a reader learns more from sections.

## The proposal: one collapsible section per leg

Each leg becomes one section with a header a reader can open and close. The drawer shows no table
of its own. Print and the PDF keep the compact table (see below).

**The summary row (always visible).** A button across the panel width:

| Item | Content | Source |
| --- | --- | --- |
| Leg | `WP02 → WP03` and under it `Point No Point → Skunk Bay` | `from_waypoint`, `to_waypoint`, `from_mark`, `to_mark` |
| Sail | the sail the leg starts with | `sail` |
| Distance | `3.10 nm` | `distance_nm` |
| Arrive | `07:55` and `Sat 7 Nov` under it | `arrived_at` |
| State | no mark for planned; `Gap` or `Estimated` | `state` |
| Warning mark | `⚠ 1` when the leg carries a warning or is off the polar's grid | `warnings`, `outside_range` |
| Disclosure | `▸` closed, `▾` open | page state |

The summary row answers "which leg, how long, when, and is anything wrong". A reader who opens
nothing still sees the whole schedule.

**The expanded leg (when open).** Three groups, then the list rows:

| Group | Fields |
| --- | --- |
| Wind at start | direction, TWS, TWA; then **at arrival** when `end_wind_from_deg` and `end_tws_knots` are stored (SCRUM-1103) |
| Current | set (direction) and drift |
| Speeds | boat (through the water) and ground |
| Sail changes | each change inside the leg: the new sail, how far along the leg and how long after the leg starts; none draws no row |
| Warnings | each warning sentence on its own line, in the app warning style |
| Leg course | the leg's bearing, `bearing_deg`, as "Course"; the owner asked for tack P/S in the SCRUM-1312 review, and the bearing is the other half of that label |

Each field is a label and a value in two columns, so a value never needs a tooltip. Units and
rounding come from the Units and Bearings settings in the browser, the same as the table today.

**The leg under the time bar.** Its summary row carries the accent bar at the left and the text
`now`, and the reading line above still names it. Moving the time bar moves the mark. The scrub
does **not** force a section open or closed: the reader's open sections stay as they left them.
The proposal also keeps the time bar's own readout unchanged (the leg's start wind and current,
waves as `ref. only`) so the section and the readout cannot disagree.

**Start state and opening.** When the schedule first draws, one section is open: the first leg
that is not complete (a gap, or the first planned leg before it is sailed), which on a fresh plan
is leg 1. More than one section may be open. The open set is page state only and is not saved with
the plan.

**Gap and Estimated legs.** The gap sentence stays at the top of the drawer in the warning style,
as today. A gap leg's summary row shows `Gap`, opens to the gap reason in place of the numbers,
and a leg after a gap shows `Estimated`. Both keep their warning sentences.

**Accessibility.** The summary row is a `<button>` with `aria-expanded` and `aria-controls`; the
section is a labelled region. Enter and Space toggle it. The current leg keeps
`aria-current="step"`. A touch screen has no hover, so no reading is behind a tooltip only: the
warning mark carries its count in text.

## Field list: value, source, unit and rounding

Units come from the browser settings (SCRUM-708): distance (`nm` by default), speed (`knots`), and
Bearings (`degrees`, `cardinal` or `barbs`; SCRUM-874, SCRUM-1272). The plan stores none of these
formats; it stores the numbers below.

| Field | Source (plan JSON) | Value, unit and rounding | Where |
| --- | --- | --- | --- |
| Leg labels | `from_waypoint`, `to_waypoint` | `WP02 → WP03`, two-digit labels from the API | Summary |
| Mark names | `from_mark`, `to_mark` | plain text | Summary |
| Sail | `sail` | plan's sail name, e.g. `Main + Genoa 1`; the SCRUM-1312 review proposes codes (J1–J4, SL, SM, SH) with an `i` legend | Summary |
| Distance | `distance_nm` | distance unit, 2 decimals (`3.10 nm`) | Summary |
| Arrive | `arrived_at` | 24-hour clock `HH:MM` and short date (`Sat 7 Nov`), in the event's time zone | Summary |
| State | `state` | `planned` (no mark), `gap` → `Gap`, `provisional` → `Estimated` | Summary |
| Warning count | `warnings`, `outside_range` | count of warning sentences; off-grid legs add the flagged tint | Summary |
| Wind direction | `wind_from_deg` | whole degrees zero-padded (`209°`), 16-point cardinal (`SSW`), or a barb; rounded to the nearest degree | Expanded |
| TWS | `tws_knots` | speed unit, 1 decimal (`11.2 kt`) | Expanded |
| TWA | `twa_deg` | degrees, 1 decimal (`145.0°`) | Expanded |
| Wind at arrival | `end_wind_from_deg`, `end_tws_knots` | same formats as the start wind; omitted when either is null (old saved plans, routed legs) | Expanded |
| Current set | `current_set_deg` | same formats as wind direction | Expanded |
| Current drift | `current_drift_knots` | speed unit, 2 decimals (`0.30 kt`) | Expanded |
| Boat speed | `boat_speed_knots` | speed unit, 2 decimals (`6.00 kt`) | Expanded |
| Ground speed | `ground_speed_knots` | speed unit, 2 decimals (`6.10 kt`) | Expanded |
| Leg course | `bearing_deg` | same formats as wind direction (`135°`) | Expanded |
| Sail changes | `sail_changes[]`: `sail`, `distance_nm`, `from_seconds` | new sail name; distance in the distance unit, 1 decimal (`1.8 nm`); time after the leg start in minutes or `h min` (`24 min after WP02`), from the rounded `from_seconds`; none draws no row | Expanded |
| Warnings | `leg.warnings[]` | the server's sentences, unchanged | Expanded |
| Time-bar reading | the leg's own start readings; waves from the fetched series | unchanged from today (SCRUM-843) | Reading line and time bar |

The same plan numbers as today, so an opened saved plan reads its frozen values.

## Desktop and narrow layout

- **Desktop (panel 52 rem or 66%):** the section list runs the width of the panel. The summary row
  is one line: leg labels and mark names at the left, then sail, distance, arrive, state and
  warning mark at the right. The expanded block is a two-column definition grid: wind, current and
  speeds each as one labelled line; sail changes and warnings across the block's width.
- **Narrow (panel fills the width, under 900 px):** the summary row wraps to two lines: leg labels
  and state on the first, sail, distance and arrive on the second. The expanded grid drops to one
  label-and-value pair per line. Touch targets stay at least 2.5 rem tall. The phone notice below
  768 px is unchanged (SCRUM-1302).

## What stays, and what moves to print only

- **Stays in the drawer:** the header and inputs block (SCRUM-1262), the usage sentence and
  warning block (SCRUM-1349), the gap sentence, the reading line and time bar, the legend `i`
  (SCRUM-1312 part 3), Saved plans (part 7), the export and print bar (part 6), and the totals
  sentence.
- **Print and the PDF keep the compact table.** The printed plan draws the `Schedule` table today
  (`PlanPrint.tsx`; [print-plan.md](print-plan.md)) and the API's PDF has the full plan pages. Both
  keep the table of one row per leg. A printed sheet is read on paper at arm's length; a folded
  section cannot be opened on paper. The API's PDF is out of scope for this design.
- **What the SCRUM-1312 review changes:** the **Tack** column and its legend note, the `Wind °`
  column removal, and the row option for a sail change inside a leg. If sections are accepted,
  tack goes in the summary row (or the expanded "Course" line), and a mid-leg sail change is
  already an expanded row in the proposal.

## How this relates to SCRUM-1312 and the other open tickets

- **SCRUM-1312 (open review, revised as SCRUM-1349):** the panel surface, header, warning block,
  inputs, Saved plans, action bar and states are shared by both shapes. The difference is part 5:
  the ten-column table (with Tack) or these sections. The owner's mark on the mockup and on this
  wireframe decides.
- **SCRUM-1262:** the inputs block sits above the schedule in both shapes; its fields do not change.
- **SCRUM-1326:** folding the repeated weather text under an `i` fits either shape; the sections
  already hold the weather in the expanded leg.
- **SCRUM-1345:** any leg-level hover or tooltip in the map relates to the warning mark and the
  summary row; nothing here adds a second warning view.

## Open questions for the owner

1. Keep the sections in place of the ten-column table, or keep the table and drop this shape?
2. Does the summary row show the tack letter (P/S) when the SCRUM-1312 review's Tack column is
   accepted, or does tack stay in the expanded "Course" line only?
3. Should the scrub open the leg under the time bar automatically, or only mark it as proposed?
4. Is the "Course" line (leg bearing) wanted in the expanded leg, or does tack cover that need?

## Checks

`python3 scripts/rules.py check` and `python3 -m unittest discover -s scripts/tests` run on this
change. The wireframe is static: no script, no network. The page is indexed in
[README.md](README.md).
