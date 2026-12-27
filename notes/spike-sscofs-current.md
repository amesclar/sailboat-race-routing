# Spike: the NOAA SSCOFS current against the solve budget — SCRUM-959

**Answer, first:** SSCOFS is not the router's field yet. One hour of its surface current costs
more to read than a whole plan's solve, and at Deception Pass its error is as large as the current
it is meant to describe. The station blend stays the router's current; the model output is a second
opinion that a plan can show, not one it can sail on. Nothing in the router changed.

This page is a measurement, not a decision to build. It answers the three questions SCRUM-959 set,
and it names what would reopen the call.

## What was measured, and how

One model run was read: the 2026-12-05 21:00 UTC cycle, forecast hours 6 and 12, so 03:00 and
09:00 UTC on 2026-12-06 — 19:00 on 2026-12-05 and 01:00 on 2026-12-06 in Pacific time. Three points
were compared with the CO-OPS harmonic prediction at the station that owns each of them — Deception
Pass (`PUG1701`, bin 18) and Wasp Passage (`PUG1721`, bin 11). The station's page is
[tidesandcurrents.noaa.gov/noaacurrents/?id=PUG1701](https://tidesandcurrents.noaa.gov/noaacurrents/?id=PUG1701),
and the rows below are the same request with `bin=18` and `time_zone=gmt`. The current is the surface sigma layer of the 3-D field, `u` and `v` on the FVCOM
elements, read through the CO-OPS OPeNDAP service with `python3` and its own `urllib`: no library
was added, and nothing was merged.

## 1. One hour of the model against the station

| Point | Date and hour (UTC) | SSCOFS | Station prediction | Speed error | Set error | Vector error |
| --- | --- | --- | --- | --- | --- | --- |
| Deception Pass | 2026-12-06 03:00 | 0.72 kn towards 281° | 1.94 kn towards 270° | −1.22 kn | 11° | 1.24 kn |
| 1 nm NE of the pass | 2026-12-06 03:00 | 0.31 kn towards 274° | 1.94 kn towards 270° | −1.63 kn | 4° | 1.63 kn |
| 1 nm SW of the pass | 2026-12-06 03:00 | 0.16 kn towards 182° | 1.94 kn towards 270° | −1.78 kn | 89° | 1.94 kn |
| Deception Pass | 2026-12-06 09:00 | 1.91 kn towards 101° | 2.45 kn towards 96° | −0.54 kn | 5° | 0.57 kn |
| Wasp Passage | 2026-12-06 09:00 | 2.29 kn towards 229° | 2.47 kn towards 259° | −0.18 kn | 30° | 1.25 kn |

The reading at each point comes from the nearest mesh element, 22–26 m from the station's own
position, so the comparison is not blurred by a coarse search.

At strong flow the model has the phase and the direction right and reads about half a knot light.
Near the turn of the tide it reads a different sea: 0.16 kn where the harmonic prediction says
1.94 kn, and 89° apart, a mile either side of the same pass. That is the hour a race is lost to,
and it is the hour the model does worst. Wasp Passage keeps the speed and loses the set by 30°.
Two sample hours are not a skill assessment, but they are the shape a pass-scale assessment would
have to beat, and NOAA publishes none for these passes.

## 2. What reading the field costs

The published files do not offer a surface-only product for this water. On 2026-12-10 the AWS
archive `noaa-nos-ofs-pds` held, for this day, `fields.*.nc` at **210,525,170 bytes** per hour and
`regulargrid.*.nc` at **1,682,855,367 bytes** per hour, with no `2ds` file at all. A 24-hour race
window is therefore about 5 GB of 3-D field, or 40 GB on the regular grid: more than the plan, the
chart and the app together, and far more than a plan may spend.

An OPeNDAP subset removes the download but not the read. From the CO-OPS THREDDS service (the last
31 days; NCEI holds the older archive), timed on this machine:

| Read | Bytes | Time |
| --- | --- | --- |
| The mesh's element centres, `latc` and `lonc`, once | 9.28 MB | 18–33 s |
| One hour's surface `u` and `v` over the whole mesh | 10.62 MB | 16–30 s |
| The same hour over a 0.14° × 0.10° box, if the box could be cut | not offered | — |

`geogrid()`, the server-side box selection, returned an empty result for this mesh, so the surface
layer comes whole or not at all. At one hour a request, a 24-hour window is 24 such reads.

## 3. What an interpolation costs the solver

The router evaluates its field once per candidate, up to `DEFAULT_MAX_EVALUATIONS` (3,000,000) of
them, inside a 30 s budget for a 20 NM leg. Interpolating the mesh at each call, inverse distance
from the three nearest of the 4,822 elements in the Deception Pass box, measured **1.81 ms per
point**: 500 points in 903 ms. Three million evaluations would take **5,419 s**, which is 180 times
the budget.

Pre-sampling once per hour removes that: 4,822 elements onto the router's own 0.1 NM cells gave
3,618 cells in **6.0 ms**, and a lookup in that grid is a dictionary read. So a gridded current is
affordable to the solver — after something has already turned the mesh into a grid.

## What this means for the next step

- **No routing change now.** The station blend (SCRUM-958) is what the router samples, and it is
  the more honest answer at a pass: it is the pass's own published prediction.
- **The mesh is a second opinion, not a correction.** Its error at Deception Pass was larger than
  the current at the turn of the tide, so a plan that routes on it would move the boat for the
  model's error rather than the water's.
- **If the call reopens, the shape is fixed:** pre-sample one hour's surface onto the 0.1 NM cells
  the router already uses, cache the grid beside the run, and label it `sscofs`, `forecast` and its
  resolution. The read is 10.6 MB an hour, so it must be a background job, never a plan request.

## What would reopen it

- NOAA publishing a skill assessment of SSCOFS at this scale for these passes, or a `2ds` surface
  product for the Salish Sea, which would cut one hour's read by an order of magnitude.
- A comparison over a season rather than two hours, at the three passes a course actually uses,
  scoring the model against the stations and against a measured boat's speed.
- A route that needs current finer than a station, where the crew accepts the model's error
  because no station covers the water at all.

## How this was checked, and what was not

Read on 2026-12-10, live: the `sscofs` prefixes of `noaa-nos-ofs-pds` for 2026-11-07 and
2026-12-09 (file names and sizes), the CO-OPS and NCEI THREDDS catalogs, one run's `latc`/`lonc`
and its surface `u`/`v` at forecast hours 6 and 12, and the `currents_predictions` rows of
`PUG1701` and `PUG1721` for the same hours.

**Not measured, and left as follow-ups rather than asserted:** one run, two hours and two passes;
no comparison at depth (the surface layer was read, as a keel boat's water is the surface); no
multi-day or multi-run spread; no check of the model's own forcing change since NAM was retired on
2026-11-03; and no measurement of a cold THREDDS cache, which at 10 MB a read is the number that
would decide whether a cache is worth building.
