# Wind, current and tide from free sources

The printable plan used to admit that the conditions were typed by hand, with no timestamp and no
source. This page records where the real numbers now come from, what each source actually is, and
what the planner refuses to say. It is the deliverable of the research spike
[SCRUM-614](https://nehes.atlassian.net/browse/SCRUM-614) and the contract behind
[SCRUM-603](https://nehes.atlassian.net/browse/SCRUM-603), extended by
[SCRUM-637](https://nehes.atlassian.net/browse/SCRUM-637) when the plan began sampling the series
leg by leg.

Every fact below was checked on **2026-12-05**. The data itself is not redistributed in the
repository beyond the reference weekend recorded in `fixtures/weather/`, which is what the offline
tests replay.

## The sources, side by side

| Source | Variable | Area and resolution | Archive depth | Cadence | Licence | Access | Verdict |
| --- | --- | --- | --- | --- | --- | --- | --- |
| NOAA HRRR, 3 km, via Open-Meteo `ncep_hrrr_conus` | Wind at 10 m | CONUS, 3 km | Open-Meteo's historical forecast from 2018-01-01; HRRR itself runs from 2014-09-30 | New run hourly, 18 h; 48 h at 00/06/12/18Z | Public domain (NOAA) served by Open-Meteo under CC BY 4.0 | Free, no key; 10 000 calls/day, 600/min | **First choice** for wind — the only free model that sees a pass |
| NOAA GFS, 0.11°, via Open-Meteo `ncep_gfs_seamless` | Wind at 10 m | Global, 13 km | 2021-03-23 onward | Four runs a day, 16-day horizon | Public domain, CC BY 4.0 through Open-Meteo | Same as above | **Fallback**, and the path once HRRR retires (NOAA ends HRRR at the end of November 2026) |
| NOAA CO-OPS harmonic currents (`currents_predictions`, `bin=`) | Current speed and direction | Five San Juan stations: PUG1703, PUG1718, PUG1717, PUG1721, PUG1724 | Harmonic predictions, not an archive: any date the constants cover | Hourly (`interval=60`) | Public domain (US Government) | Free, no key | **Used** — the only free current inside the islands |
| NOAA CO-OPS tide predictions, station 9449880 Friday Harbor | Water level above MLLW | One station, San Juan Island | Harmonic predictions | Hourly (`interval=60`) | Public domain | Free, no key | **Used**, with a 25 nm warning |
| NOAA GFS Wave, 0.25°, via Open-Meteo `ncep_gfswave025` | Significant wave height and period | Global, ~25 km | Same as GFS | Hourly, 16 days | Public domain, CC BY 4.0 through Open-Meteo | Same as above | **Shown only** — the cell that covers the San Juans is land |
| ERA5, 0.25°, via Open-Meteo | Wind at 10 m | Global, 0.25° | 1940 to about five days ago | Hourly | Copernicus licence, CC BY 4.0 through Open-Meteo | Same as above | **Not wired**: too coarse for a pass, and its five-day lag is not useful for a race week |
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
- **current** — the two nearest CO-OPS stations within 20 nm, blended as vectors. `Velocity_Major`
  is signed: positive along the flood direction, negative along the ebb, so set and drift come out
  as a real vector rather than a speed with a guessed direction.
- **tide** — Friday Harbor above MLLW, in metres, with a warning beyond 25 nm.
- **waves** — the model's own answer, with a warning when the series is an all-zero land cell.

Each series carries `source`, `mode`, `detail`, `resolution_km` and `retrieved_at`; the API computes
`age_hours` when the response is built. The modes are deliberately narrow:

| Mode | Means |
| --- | --- |
| `forecast` | A model run for a future hour. |
| `archived` | A model's forecast for a past hour, read back from its archive. It is a reconstruction, not an observation. |
| `prediction` | A harmonic prediction computed from published constants — currents and tides. |

There is no `measured` mode, because none of these sources measures anything. A station observation
feed would be a different kind of data and would need its own label.

## The window rules

- One request covers **at most 7 days**.
- The archive starts at **1940-01-01** (ERA5's first day); requests before it are refused.
- The forecast horizon is **16 days** (GFS's); a window past it is refused, never approximated.
- A window entirely in the past is `archived`; entirely in the future is `forecast`; a window that
  **straddles now is refused** rather than split, because one response cannot honestly carry two
  modes.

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

The run page shows all four series, but the plan walks only two. Wind and current travel with the
plan body as `conditions_series`, and the evaluator samples both at each leg's start time, so a
forecast that builds between marks changes the schedule at that leg instead of being averaged into
one reading at the gun. A leg that starts outside the posted hours carries a warning saying the
nearest hour is held rather than extrapolated. Each leg's sampled wind direction, current set and
drift travel back in the plan JSON and print beside the leg on screen and on the sheet, so the
numbers that moved that leg are visible rather than only the start reading.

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

## Offline: the recording

`CONDITIONS_RECORDINGS` points at `fixtures/weather`. The recording answers only the windows it
covers — the reference weekend of 7–8 November 2026 at 48.53, −122.95 — and a request for anything
else is refused with the window it does cover named. This is what the tests and the Docker stack
use: the same parser reads the recorded payload and the live one, so a change that breaks the
fixture breaks the live path too.

`docker compose` runs the whole stack offline, so it mounts the same directory into the API and
sets `CONDITIONS_RECORDINGS` to it. With the variable unset — a host run, or a deployment — the API
talks to Open-Meteo and CO-OPS directly.

## What the shared package owns (SCRUM-693)

`apps/api` pins `weather-core` to
`weather_core @ git+https://github.com/amesclar/wind-map@weather-core-v0.2.0#subdirectory=packages/weather-core`;
`uv.lock` records the commit the tag pointed at when the lock was written
(`1ff9261…`, also in `[tool.uv.sources]`), so `uv sync --frozen` and the image build fetch exactly
that tree. The package and the planner divide the work like this:

- **The package owns** the HTTP client and its retry policy (`Retry-After`, connection-level
  retries, the per-attempt budget), Open-Meteo's quota and coverage errors, the cache protocol and
  the schema-parameterised SQLite cache, the vector maths that turns a current's set and drift into
  components and back, the wave-series parser and its land-cell policy, and the tide series and
  datum it is read against (`MLLW_DATUM`, with no conversion). The planner runs each call on its own
  loop and closes the client afterwards, because a sync route can arrive on any worker thread.
- **The planner still decides** which sources and models to ask (HRRR, GFS, the five CO-OPS current
  stations, Friday Harbor, GFS Wave), the window rules below, the provenance a series carries, the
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

**What is not shared yet:** the CO-OPS current parser and the CO-OPS tide payload reader still live
in `app/weather.py`, because the package has no CO-OPS transport of its own and the planner's
`currents_predictions` blend is provider-specific. [SCRUM-696](https://nehes.atlassian.net/browse/SCRUM-696)
has landed the parts that are general — the wave parser and land-cell policy, and the tide series,
window and datum — and left the provider-specific reading where it belongs.
