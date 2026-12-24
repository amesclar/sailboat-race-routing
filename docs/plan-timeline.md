# The plan's clock

A time cursor over the plan the page is showing (SCRUM-843): one slider from the start to the finish,
the boat on the chart at the minute it names, and the readings that minute was sailed with. It is
`apps/web/src/PlanTimeline.tsx` on screen and `apps/web/src/timeline.ts` for every number in it.

The slider steps on whole minutes, so its last stop is the plan's duration rounded **down** to a
minute: a 4600 s plan ends at 4560 s, which reads 11:16 on a plan that arrives at 11:16:40
(SCRUM-876). `+10 min` is disabled at that stop, because it is the finish the slider can reach; a
page that names the exact duration shows the same stop rather than a thumb past the end.

The slide is the demo beat the request asks for — "move time forward and back to show updated boat
position and wind/current/wave data" — and it is deliberately arithmetic. Nothing in either file
calls `fetch`: the plan already carries the wind and current it sampled, and the conditions the page
fetched once are already in memory, so a scrub cannot spend quota or land on a model that answered
differently from the plan on screen.

## The readings

| Reading | Where it comes from | How it moves |
| --- | --- | --- |
| Wind direction and speed | The leg's own `wind_from_deg` and `tws_knots`, read at its start | Changes at the mark; the plan also carries the reading at the leg's arrival |
| Current set and drift | The leg's own `current_set_deg` and `current_drift_knots` | Holds for that leg; changes at the mark |
| Sail | The leg's own `sail`, a plan such as `Main + Genoa 1` (SCRUM-867) | Changes at the mark |
| Speed over ground | The leg's own `ground_speed_knots` | Holds for that leg |
| Wave height | The fetched conditions report's `waves.samples` | Interpolated between the samples, held at either end |

The first four are the numbers the schedule prints for that leg, from the same plan body, so the
readout and the row cannot disagree. That is why nothing is interpolated *between* legs: the row
names one reading, and a readout that drifted from the schedule would be a second answer to the same
question.

Since SCRUM-1103 the plan reads the wind along each leg, step by step, so the row's `tws_knots` and
`wind_from_deg` are the reading at the leg's start and `end_tws_knots` and `end_wind_from_deg` are the
reading at its arrival. The slider still names the leg's start reading between the marks, because
that is the number the row prints; a readout that follows the step is not built yet. The arrival time
is now the one the building or backing wind gives, not the one a single hour would have given.

Waves are the one exception the plan itself makes: it samples wind and current leg by leg and never
uses the wave field (`docs/weather-sources.md`), and the wave grid is too coarse to resolve a pass.
The cursor therefore walks the fetched series, which is a point series at the start mark, and the
readout says `ref. only`. With no fetch in the page there is no wave series and the row says
`not fetched`; a fetch whose grid cell is land says `—`.

## The boat

The boat's position is the plan's own `distance_nm` walked along the **drawn** course, not a straight
chord between the marks and not a new route. Within a leg the boat is at the same fraction of the
mileage as the fraction of the leg's minutes; the arrow turns to the bearing of the segment it is on,
so a corner at a mark is visible as the boat crosses it.

A routed plan carries the line the router solved, leg by leg, and the chart draws that line
(SCRUM-921). The boat walks it, so it follows the water rather than a chord between the marks. The
walk is clamped at the last point, so the boat stays on the drawn line rather than running past the
finish into water the page never drew. The glyphs (`apps/web/src/weatherGlyphs.ts`) still sit at the
marks, because a leg's sampled reading is the one at its start.

The ribbon behind the boat is the last five sampled readings, drawn as a faint dashed line with a dot
at each sample, joined to the boat. It is there so the trend along the leg is visible while the
readout names one minute.

## What it does not do

- **No network.** A scrub is derived state; the test in `apps/web/src/RunPage.test.tsx` counts the
  fetches before and after two scrubs and expects the same number.
- **No animation.** Drag and the two ten-minute buttons, nothing that runs on its own.
- **No grid overlay.** The readings come from the samples the plan already stored, which is the
  decision SCRUM-832 records: a grid is more tiles, more quota and a second weather path in the
  planner.
- **No new model choice.** Which model produced the series is the ticket of its own.
- **No second schedule.** The readout is a view of the legs, not a recomputation of them.

## The schedule under the bar

The row the bar names is marked in the schedule and its warnings follow the bar (SCRUM-1024).
SCRUM-1264 proposes to draw the drawer as collapsible sections per leg instead of the table; the
leg under the bar is then a marked summary row and the scrub does not open or close a section.
That shape is a design note for the owner, not built: [plan-results-leg-sections.md](plan-results-leg-sections.md).

## Checking it

`apps/web/src/timeline.test.ts` proves the walk, the leg boundary, the readout matching the leg's
own samples, the ribbon and the wave interpolation. `apps/web/src/PlanTimeline.test.tsx` proves the
panel's numbers, steps and unit conversion. What a person's eyes settle — the arrow on the chart, the
ribbon, and that the network panel stays quiet — is in [manual-checks.md](manual-checks.md),
under SCRUM-843.
