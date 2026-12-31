# Wind, current and tide from free sources

The printable plan used to admit that the conditions were typed by hand, with no timestamp and no
source. This page records where the real numbers now come from, what each source actually is, and
what the planner refuses to say. It is the deliverable of the research spike
[SCRUM-614](https://nehes.atlassian.net/browse/SCRUM-614) and the contract behind
[SCRUM-603](https://nehes.atlassian.net/browse/SCRUM-603), extended by
[SCRUM-637](https://nehes.atlassian.net/browse/SCRUM-637) when the plan began sampling the series
leg by leg.

Every fact below was checked on **2026-12-05**, then re-checked against the providers on
**2026-12-07** (SCRUM-688) — including the question the earlier version got wrong: HRRR was not the
model NOAA retired at the end of November 2026. What that pass asked and what came back is at the
end of this page. The data itself is not redistributed in the repository beyond the reference
weekend recorded in `fixtures/weather/`, which is what the offline tests replay.

## The sources, side by side

| Source | Variable | Area and resolution | Archive depth | Cadence | Licence | Access | Verdict |
| --- | --- | --- | --- | --- | --- | --- | --- |
| NOAA HRRR, 3 km, via Open-Meteo `ncep_hrrr_conus` | Wind at 10 m | CONUS, 3 km | Open-Meteo's historical forecast from 2018-01-01 (2017-12-31 is all-null); HRRR itself runs from 2014-09-30 | New run hourly, 18 h; 48 h at 00/06/12/18Z | Public domain (NOAA) served by Open-Meteo under CC BY 4.0 | Free, no key; 10 000 calls/day, 600/min | **First choice** for wind — the only free model that sees a pass, and still operational after the model change of 2026-11-03, which retired the NAM, not HRRR |
| NOAA GFS, 0.11°, via Open-Meteo `ncep_gfs_seamless` | Wind at 10 m | Global, 13 km | Open-Meteo's historical forecast from 2018-01-01, verified through 2021 | Four runs a day, 16-day horizon | Public domain, CC BY 4.0 through Open-Meteo | Same as above | **Fallback** for wind. Not the retirement path: HRRR's own retirement is tied to RRFSv2, so the successor to compare against is RRFS, not GFS |
| NOAA RRFS, 3 km, via Open-Meteo `ncep_rrfs_conus` | Wind at 10 m | North America, 3 km | Open-Meteo's historical forecast from the model's start (a 2026-11-07 day answers) | Hourly; 84 h on the 00/06/12/18Z runs, 18 h otherwise | Public domain (NOAA) served by Open-Meteo under CC BY 4.0 | Same as above | **Available, not wired**: NOAA made RRFSv1 operational on 2026-11-03 (SCN 26-48) and it answers here, but the planner still asks HRRR then GFS (SCRUM-718 corrected the comment that said otherwise) |
| NOAA CO-OPS harmonic currents (`currents_predictions`, `bin=`) | Current speed and direction | Twenty stations from Possession Sound and Admiralty Inlet to Point Roberts: the eight San Juan stations (PUG1701, PUG1721, PUG1742, PUG1703, PUG1743, PUG1717, PUG1718, PUG1724) and twelve added for Round Whidbey and BYC (PUG1605, PUG1607, PUG1610, PUG1612, PUG1625, PUG1626, PUG1627, PUG1707, PUG1708, PUG1710, PUG1726, PUG1741) | Harmonic predictions, not an archive: any date the constants cover | Hourly (`interval=60`) | Public domain (US Government) | Free, no key | **Used** — the only free current in this water; every mark of the three Round Whidbey and 11 BYC courses is within 20 nm (SCRUM-1369) |
| NOAA CO-OPS tide predictions, station 9449880 Friday Harbor | Water level above MLLW | One station, San Juan Island | Harmonic predictions | Hourly (`interval=60`) | Public domain | Free, no key | **Used**, with a 25 nm warning |
| NOAA GFS Wave, 0.25°, via Open-Meteo `ncep_gfswave025` | Significant wave height and period | Global, ~25 km | Same as GFS | Hourly, 16 days | Public domain, CC BY 4.0 through Open-Meteo | Same as above | **Shown only** — the cell that covers the San Juans is land |
| ERA5, 0.25°, via Open-Meteo | Wind at 10 m | Global, 0.25° | **2016-01-01** to about five days ago through this endpoint (the last day with values on 2026-12-07 was 2026-12-01); 1940 is ERA5's own first day, not what Open-Meteo serves | Hourly | Copernicus licence, CC BY 4.0 through Open-Meteo | Same as above | **Not wired**: too coarse for a pass, and its five-day lag is not useful for a race week |
| Open-Meteo Marine (MeteoFrance MFWAM) | Waves | Global, 0.25° | Forecast | Hourly | CC BY 4.0 | Same as above | Rejected for the same resolution reason as GFS Wave |

The honest summary: **no free source resolves the water inside the San Juans.** The wind models are
2–4 grid cells across the whole archipelago; the current is not modelled at all, which is why it
comes from harmonic station constants; and the wave grid answers 0.0 m over land. Every number the
planner shows therefore carries its resolution, and the plan says which model produced it.

## What the API does with them

`GET /v1/conditions?latitude=&longitude=&start=&end=&mode=` returns one body with four series and a
list of `warnings`:

- **wind** — HRRR if it answers, GFS otherwise, and the switch is a warning, not a silent fallback.
  Hourly, in knots, with the direction the wind blows *from*.
- **current** — the CO-OPS stations within 20 nm of the point, nearest two, blended as vectors and
  read at the depth bin nearest the boat's draft. `Velocity_Major` is signed: positive along the
  flood direction, negative along the ebb, so set and drift come out as a real vector rather than a
  speed with a guessed direction. A plan blends the stations near **each mark** rather than at its
  first one (SCRUM-958), so Wasp Passage and Deception Pass are sampled from their own stations.
  When no station is within 20 nm of the course, no station reaches a point, or no station answers
  for the window, the plan runs with zero drift (current = 0 on every leg) and carries a warning
  (SCRUM-1368): "Water current data is not available for this area. No water current station is
  within 20 nm of this course. The plan uses wind and wave data only and assumes zero drift."
  Outside the recorded depth boxes the same warning adds "Water depth data is not available for
  this area, so shallow water is not warned." Wind still blocks a plan; tide and waves warn only.
  Plan Setup asks `POST /v1/water-coverage` on the **Plan the route** press, before any plan
  request (SCRUM-1373): when no station reaches every mark, the modal shows the same words in
  future tense ("The plan will use wind and wave data only.") and sends no plan request; inside a
  depth box the depth sentence is left off.
- **tide** — Friday Harbor above MLLW, in metres, with a warning beyond 25 nm.

**A routed plan reads the wind at several points** (SCRUM-1082). A plan that fetches its own
conditions reads the wind at five places a leg — its start mark, 3 NM ahead, 3 NM at 30° either side
and 6 NM dead ahead — one wind request each, with no current, tide or wave fetch behind them, so a
one-leg course spends four extra calls and a six-leg course twenty-four. They are ordinary cache
entries, held for the same 30 minutes as any other point, and a probe the source cannot answer is
counted in the field's sentence rather than refusing the plan.
- **waves** — the model's own answer, with a warning when the series is an all-zero land cell.

**The current is the station's, not a model's** (SCRUM-959). NOAA's SSCOFS covers this water at
100–500 m and four runs a day, and was measured against these stations on 2026-12-10: at Deception
Pass it read 0.72 kn where the station predicted 1.94 kn, one hour of its surface layer costs
10.6 MB to read, and interpolating the mesh per candidate is 1.8 ms against a 30 s solve. It stays
a second opinion rather than the router's field; the numbers are in
[the spike note](../notes/spike-sscofs-current.md).

Each series carries `source`, `mode`, `detail`, `resolution_km` and `retrieved_at`; the API computes
`age_hours` when the response is built. The modes are deliberately narrow:

| Mode | Means |
| --- | --- |
| `forecast` | A model run for a future hour. |
| `archived` | A model's forecast for a past hour, read back from its archive. It is a reconstruction, not an observation. |
| `prediction` | A harmonic prediction computed from published constants — currents and tides. |

There is no `measured` mode, because none of these sources measures anything. A station observation
feed would be a different kind of data and would need its own label.

## The crew's choice of model (SCRUM-842)

The planner asks HRRR and then GFS unless somebody says otherwise, and `GET /v1/forecast-models` is
what a crew chooses from. Each entry carries the numbers a choice turns on: `area` and
`resolution_km` say what it covers, `update_hours` how old its newest run can be, and
`forecast_horizon_hours` with `archive_starts_on` how far forward and back it answers. The list is the
planner's own two models — the same tuple the automatic chain walks — not everything Open-Meteo
serves, because a model the planner cannot plan with is not a choice.

`GET /v1/conditions?…&model=ncep_gfs_seamless` asks that model **alone**. There is no fallback:
answering with a forecast nobody picked would move the plan's numbers without saying so, so a model
that cannot answer is refused in its own name
(`NOAA GFS (0.11°) via Open-Meteo was chosen and cannot serve this plan: …`). The same holds for a
window it does not reach: HRRR forecasts 48 h ahead, so a longer forecast window is refused as
HRRR's limit rather than quietly served by GFS. An id the planner does not ask is refused with the
ids it knows.

The choice is recorded, not re-derived. The wind provenance's `detail` says the crew chose the model,
the plan's `conditions_source` block (the served plan and the saved-plan inputs) carries the id,
and a saved plan and a routed run freeze that block in their inputs. Because the provenance line is also the plan's note, the choice reads the
same in the plan JSON's warnings, the GPX track description and the printed sheet. With no `model`
the block is exactly what it was before this ticket, so a plan made on the automatic chain is not
relabelled.

The recording holds the same hours for HRRR and GFS over the reference weekend — the two payloads
agree hour for hour — so the offline tests prove the path (which model answered, what its provenance
says, what a refusal names) rather than a difference in the numbers. Where the models disagree, the
numbers move with the choice, which is the point of making it.

## The weather grid (SCRUM-1488)

`GET /v1/weather-grid` answers the Map screen with wind, current and waves over one chart box at
one whole hour. It follows the shape the SCRUM-1188 and SCRUM-1189 spikes set:

- **Query:** `west`, `south`, `east`, `north` (a chart box), `hour` (a whole hour with a timezone),
  `model` (a wind model id from `/v1/forecast-models`; left out, HRRR then GFS with a fallback
  warning), `mode` (`auto`, `forecast`, `archived`) and `box` (`chart` as given, or `course` for the
  course box widened by the 2 nm margin). The window rules are the conditions route's own.
- **Wind:** 80 px spacing on the 1440 × 820 chart, capped at 20 points per axis. **Waves:** the
  coarser 160 px spacing, because the wave field's cell is 13.5 nm. **Current:** on the wind lattice,
  blended from every CO-OPS station within 20 nm of the grid box, up to eight, and costing no
  Open-Meteo calls.
- **Lattice:** points sit on a lattice anchored at 0 and lie inside the box, row-major (north to
  south by row, west to east by column). A pan at the same zoom asks the same coordinates again, so
  the 30-minute payload cache answers the shared strip without a new call.
- **Upstream:** one multi-coordinate request per chunk of at most 150 locations, one at a time.
  Open-Meteo charges one weighted call per location, so the `/health` quota counter
  (`upstream_spend_today`) counts the number of points the grid carried; a second call inside 30
  minutes costs nothing. A chunk the upstream refuses is halved until its covered points are found
  or the split budget is spent (depth 4).
- **Cache:** the existing `weather_payload_cache` table, one row per lattice point, model and UTC
  day, kinds `wind-grid` and `wave-grid`, 30-minute TTL. A point with no reading is not cached.
- **Missing data:** a model that cannot answer the hour, or a point with no reading, stays empty in
  the layer (`null` values, `provenance: null` when no point answered) and is named in `warnings`.
  A zero is never stood in for missing weather, and the current layer still answers when wind or
  waves do not.
- **Offline:** a recording holds one place, so a grid over it would repeat that place in every
  cell. The offline source refuses both batch layers and the warnings say so; the current layer
  still blends from the recorded stations.

Tests: `apps/api/tests/test_weather_grid.py` covers the lattice and course margin, the route shape,
fallback and refusal of a model, a point with no reading, chunking, the cache hit, the quota count,
the 503 for a spent quota, and the offline refusal.

## The window rules

- One request covers **at most 7 days**.
- The archive starts at **2018-01-01** for the models the planner asks: Open-Meteo accepts dates
  from 2016-01-01, and HRRR and GFS carry no values before 2018-01-01 (2017-12-31 is all-null for
  both). `app/weather.py` refuses at the same 2018-01-01, so a window before it is refused by name
  rather than sent to a provider that would answer with an empty series (SCRUM-718).
- The forecast horizon is **16 days** (GFS's); a window past it is refused, never approximated. On
  2026-12-07 the endpoint accepted an end date of 2026-12-22 and refused 2026-12-23, which is the
  same 16 days counted from the request day; HRRR itself stops at 18 h (48 h on its main runs), so
  a long window is served by the model that answers it.
- A window entirely in the past is `archived`; entirely in the future is `forecast`; a window that
  **straddles now** is answered in two halves, the archive up to the moment and the forecast after
  it, joined hour by hour, with a warning naming the hour the series changes (SCRUM-924). A plan
  starts now, so refusing it refused the window a fresh page always asks for. **Get wind and
  current** also asks from the next whole hour when the plan's start would straddle now, and the
  provenance line says the window moved (SCRUM-858). The plan itself keeps the time the crew typed.

## Waves: displayed, never planned with

Asked for the reference weekend at 48.53, −122.95, the 0.25° GFS Wave model answers **0.0 m at
every hour**. That is not a flat sea: the grid cell covers land inside the islands, so the model has
no sea point to report. The API keeps the hours and attaches the land-cell warning to the response
(SCRUM-696); the frontend groups it with the wave table rather than presenting the zeros as a
forecast flat sea. The verdict is policy, not a parser branch: the shared parser returns the series,
and `wave_series_warning` decides what an all-zero series means, so a genuinely calm cell and a land
cell stay distinguishable. The recorded response is kept in
`fixtures/weather/readings/2026-11-07-san-juan/waves-gfswave.json` so the policy stays tested.

## How the plan uses them

The run page shows all four series, but the plan walks only two. The server fetches wind and current as `conditions_series`, and the evaluator reads them at the
boat's own place and time as it walks each leg (SCRUM-1103, SCRUM-1495). A request that posts
`conditions`, `conditions_source` or `conditions_series` is refused with a 422. It advances in steps; at each step it asks which model cell holds the
boat and which two hours hold that moment, and the series interpolates between them — speed
linearly, direction the short way round the compass, so 350° and 10° read as 0°. A leg longer than
two model hours therefore reads a different wind at each end, and carries both: `tws_knots` and
`wind_from_deg` at its start, `end_tws_knots` and `end_wind_from_deg` at its arrival. Past the last
fetched hour nothing is stood in as a zero, because a zero reads as calm: the leg warns that the
forecast is short and the last hour is held instead.

Space is an assumption worth naming. The series a plan walks is one point's series, so the nearest
cell is the one it was fetched at and the plan does not read a neighbour cell mid-leg. The routed plan
is the one that reads several places (SCRUM-1082). Each leg's sampled wind direction, current set and
drift travel back in the plan JSON and print beside the leg on screen and on the sheet, so the numbers
that moved that leg are visible rather than only the start reading.

The plan names the model and its **data date**, the model's own run or data time rather than the
moment the plan asked for it (SCRUM-1106). Open-Meteo does not publish a run time through this
interface, so today the data date is absent and the plan and its print say the model gives no data
date; when a source does publish one, it travels with the plan and prints beside the source, the
mode and the resolution.

The tide is shown at Friday Harbor above MLLW, and the waves as the model's own field — with the
reference-only warning, or the warning that says the cell is land. Neither is a plan input: a tide
height is not steering, and a 0.25° wave cell is not a sea state inside the islands.

## The glyphs on the chart (SCRUM-697)

**Weather glyphs**, a toggle on the chart and off by default, draws the plan's own sampled readings
over the course: a wind barb at the start of each leg, feathered from that leg's `tws_knots` and
turned to its `wind_from_deg`, and a current chevron turned to `current_set_deg` and coloured by
`current_drift_knots`. The glyphs read the leg values the plan JSON already carries, so the toggle
fetches nothing and cannot disagree with the schedule. A routed plan's extra tacks are placed by
the distance before each leg, not by the mark count.

The legend names knots and the source the plan was made from, and its ranges are the shared tier
tables themselves: the wind colour stops and `legendTicks`, and `CURRENT_TIERS` with
`tierRangeLabel`, vendored byte-identical from wind-map at `chart-render-v0.1.0` into
`apps/web/src/vendor/chart-render/` and pinned per file in `tools.lock`. The placements, feather
counts and SVG are pure functions under test; the markers themselves are a MapLibre layer that jsdom
cannot instantiate, so the drawn chart is a browser check.

## Sail changes on the chart (SCRUM-840)

The chart draws one chip where the plan changes sail, at the point the schedule puts the change and
with the minute it happens, measured from the plan's start. **Sail changes** is a tick box beside
**Weather glyphs**, on by default and offered only while the plan names a change, so a crowded chart
can be cleared and an empty course carries no control. The chip is the print's chip (SCRUM-830): the
same white box, dark edge and `▾` prefix with the sail's own name, at a size a screen can read; the
sheet's copy is smaller because paper is. `sailMarkers.ts` holds the words and the element, and the
print keeps its own smaller class, so the two cannot disagree about the sail's name or the prefix.

The chips come from `sailChanges(readings)` for a change at a mark, and from `planSailChanges` for the
plan's own list: a leg can now change sail after it starts (SCRUM-1104), because the wind is read at
every step and the crossover table is asked again there. A mid-leg change is carried as
`sail_changes` on its leg — the sail, the miles along the leg, the seconds after its start and the
point on the chord — and both the chart and the print read that one list, so a change drawn on the
screen is a change on the sheet. Its chip and its printed row name the leg's mark and the miles past
it, because a change inside a leg has no waypoint of its own. The markers are a MapLibre layer that jsdom cannot
instantiate: the words and the element are under test, and the drawn chart is a browser check.

## Offline: the recording

`CONDITIONS_RECORDINGS` points at `fixtures/weather`. The recording answers only the windows it
covers — the reference weekend of 7–8 November 2026 at 48.53, −122.95 — and a request for anything
else is refused with the window it does cover named. This is what the tests and the Docker stack
use: the same parser reads the recorded payload and the live one, so a change that breaks the
fixture breaks the live path too.

The weather grid is refused offline for the same reason (SCRUM-1488): a recording holds one place,
so the grid route names that in its warnings and leaves wind and waves empty.

`docker compose` runs the whole stack offline, so it mounts the same directory into the API and
sets `CONDITIONS_RECORDINGS` to it. With the variable unset — a host run, or a deployment — the API
talks to Open-Meteo and CO-OPS directly.

**The development stack plans with live weather** (SCRUM-932, SCRUM-974). `./dev up` leaves
`CONDITIONS_RECORDINGS` unset, so the API asks Open-Meteo for the day the crew is planning; that run
needs the network. `./dev up --recorded` points the overlay at the committed weekend instead, which
stops on 8 November 2026: a plan whose start is later is then refused, and rightly, because no data
covers that hour. A test round that must be reproducible, and the tests themselves, use the
recording; the production shape in `compose.yaml` keeps it for the same reason.

## What the shared package owns (SCRUM-693)

`apps/api` pins `weather-core` to
`weather_core @ git+https://github.com/amesclar/wind-map@weather-core-v0.2.1#subdirectory=packages/weather-core`;
`uv.lock` records the commit the tag pointed at when the lock was written
(`4cee051…`, also in `[tool.uv.sources]`), so `uv sync --frozen` and the image build fetch exactly
that tree. The package and the planner divide the work like this:

- **The package owns** the HTTP client and its retry policy (`Retry-After`, connection-level
  retries, the per-attempt budget), Open-Meteo's quota and coverage errors, the cache protocol and
  the schema-parameterised SQLite cache, the vector maths that turns a current's set and drift into
  components and back, the wave-series parser and its land-cell policy, the CO-OPS
  `currents_predictions` reader with its signed flood/ebb axis (SCRUM-693, from the tag SCRUM-716
  cut), and the tide series and datum it is read against (`MLLW_DATUM`, with no conversion). The planner runs each call on its own
  loop and closes the client afterwards, because a sync route can arrive on any worker thread.
- **The planner still decides** which sources and models to ask (HRRR, GFS, the recorded CO-OPS current stations, Friday Harbor, GFS Wave), the window rules below, the provenance a series carries, the
  cache keys and their 30-minute lifetime, the spend counter and how `/health` reports it, and the
  503 a spent quota produces. It adapts the package's samples to its own response models and
  attaches the land-cell warning to `warnings`.

The payload cache is a table in `weather_cache.db`, beside `app.db` on the same volume unless
`CONDITIONS_CACHE_PATH` names another file; an in-memory database has no file to put beside it, so
the cache is off there. Its key is the source's own question — kind, model or station, the
**unrounded** latitude and longitude, the two dates and the mode — so a route node a metre away is
a separate question and a second identical plan inside the lifetime costs no upstream call. The
same file holds `weather_usage`, one row per reply with the cost Open-Meteo reported; `/health`
returns its UTC-day total as `upstream_spend_today` (CO-OPS reports no cost, so it adds zero).

**What is not shared yet:** the CO-OPS **tide** payload reader and the Open-Meteo wind parser still
live in `app/weather.py`. The current parser is no longer one of them: the package owns the
`currents_predictions` walk, its refusals and the signed `Velocity_Major` reading (SCRUM-716's tag),
and the planner keeps only an adapter that maps the package's samples to its own and turns the
package's `ValueError` into a `ConditionsError`. Which stations exist and where, their published
depth bins, the 20 nm radius, the two-station cap, the bin each draft reads and the blend by place
all stay here, because they are planner policy rather than provider protocol. The station table is
recorded data — `app/data/currents/stations.json`, read from the CO-OPS metadata API on
2026-12-10 and extended on 2026-12-28 — so an offline stack and a test blend the same stations. The tide reader has no shared home because the package owns the tide *series*,
window, datum and extremes (SCRUM-696), not the datagetter response.

## The model change of 2026-11-03, and what it did not change (SCRUM-688)

On 2026-11-03 12 UTC the National Weather Service discontinued the **NAM**, NAM Nest, HiresW
(outside Guam), HREF and SREF under Service Change Notice 26-47, and brought up **RRFSv1** and REFS
the same day under SCN 26-48. **HRRR was not in that wave.** Its retirement is tied to the later,
MPAS-based RRFSv2; NOAA's own documentation for the GFS/RRFS API says HRRR "will be discontinued in
the future with the release of RRFSv2". Open-Meteo already serves the successor as
`ncep_rrfs_conus`, and it answered at the reference point on 2026-12-07.

So the planner keeps the chain it has — HRRR first, GFS second — and the earlier version of this
page was wrong to say HRRR ends at the end of November 2026. The stale sentence in
`app/weather.py`, and the archive guard that named 1940, were
[SCRUM-718](https://nehes.atlassian.net/browse/SCRUM-718); no code changed in the re-check itself.

### What was re-checked on 2026-12-07

Every row was asked at 48.53, −122.95 with the request shape the planner itself uses: Open-Meteo's
forecast and marine APIs, the historical-forecast API, and the CO-OPS datagetter with each
station's published bin.

| Check | Result |
| --- | --- |
| `ncep_hrrr_conus` forecast | 200; 19 usable hours (the 18 h horizon ends mid-day); the planner served it as the first choice with **no fallback warning** |
| `ncep_gfs_seamless` forecast | 200 |
| `ncep_rrfs_conus` forecast, and a 2026-11-07 archive day | 200 with real values in both |
| Historical forecast, HRRR and GFS | real values from 2018-01-01; 2017-12-31 all-null for both; GFS still has values at 2019-01-01, 2020-01-01 and 2021-01-01, so the old "2021-03-23 onward" was wrong |
| Historical forecast, ERA5 | real values from 2016-01-01; 2015-12-31 is a 400 naming that range; 2026-12-01 was the last day with values, so the ~5-day lag holds |
| Forecast horizon | the endpoint accepted an end date of 2026-12-22 and refused 2026-12-23 |
| `ncep_gfswave025` marine | 200; 0 m at every hour over the San Juans — the land cell this page describes, not calm water |
| CO-OPS currents, all eight stations and their published bins | 200 with `current_predictions.cp` for each: PUG1701 (33), PUG1721 (17), PUG1742 (21), PUG1703 (17), PUG1743 (22), PUG1717 (35), PUG1718 (36), PUG1724 (31). A bin the service does not publish is refused with the list it does |
| CO-OPS tide, station 9449880, MLLW | 200 with hourly predictions |
| The planner's own path end to end | one forecast day at the reference point returned all four series: HRRR wind, a two-station blended current, Friday Harbor tide, GFS Wave with the land-cell warning |

On 2026-12-28 the twelve stations added for SCRUM-1369 were checked the same way: for each station the CO-OPS metadata API gave its name and position, and each of the three published bins answered the datagetter with `current_predictions.cp`. Bins the service does not publish are still refused with the list it does.

Not re-checked, and stated as unverified rather than implied: the licence texts and the 10 000/day,
600/min access figures come from the providers' pages and were not re-read line by line this pass,
and the RRFSv2 date is NOAA's plan, not a schedule this page can promise.
