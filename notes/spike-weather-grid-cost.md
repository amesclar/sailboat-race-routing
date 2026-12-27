# Spike: weather grid cost, quota and caching — SCRUM-1189

**Answer, first:** Open-Meteo's free tier charges **one weighted call per location**, not one per
HTTP request. A request with 10 coordinates costs 10.0 calls, 200 coordinates costs 200.0, and 400
costs 400.0 — the same for HRRR or GFS, 1 or 4 variables, 1 day or 16 days, forecast or marine. So
batching many coordinates into one request saves time (one call of 10 points took 0.29 s against
3.39 s for ten single-point calls, including the probe's 0.1 s pause between them) and costs no
quota. The grid therefore costs the same whether it is fetched in one request or many; what keeps
it inside the free allowance is **how many points the grid has and how long the cache keeps them**.

Recommended shape: use case 1 draws a grid at **80 px spacing, capped at 20 per axis** (180 points
on a 1440 × 820 chart, 400 at worst) = **180 weighted calls for a fresh view**; use case 2 draws
a map grid over the course box plus **a margin of one grid cell** (owner decision, 2026-12-16) at
**2 NM spacing** (13 × 9 = 117 points on a 20 × 12 NM box) = **117 weighted calls per plan**. The
current layer costs **no Open-Meteo calls** (it is blended from the CO-OPS stations in the
planner). Cache each lattice point-hour for 30 minutes as the planner already does, key the cache
on a lattice anchored at 0 so a pan fetches only the strip it revealed, and fetch a grid only when
the view or the course box settles, not while it moves.

Measured on 2026-12-17 04:35–04:36 UTC (2026-12-16 20:35–20:36 PST) with
`python3 notes/probe-weather-grid-cost.py`; the full probe output is below. No product code
changed.

## 1. What was measured, and how

- **The probe** is `notes/probe-weather-grid-cost.py`, Python 3 standard library only
  (`urllib`, `json`, `math`). `--no-network` prints only the grid geometry; the default run also
  makes live Open-Meteo requests (about 460 weighted calls); `--large` sends one 400-location
  request alone (up to 550 calls), because 600 calls a minute is the cap.
- **The live checks** asked `api.open-meteo.com/v1/forecast` and
  `marine-api.open-meteo.com/v1/marine` at points around the reference place (48.53, −122.95).
  They read `X-RateLimit-Cost`, `X-RateLimit-Limit`, `X-RateLimit-Remaining` and
  `X-RateLimit-Window` from each reply.
- **The vendor page** `https://open-meteo.com/en/pricing` was read on 2026-12-16: the free tier is
  600 calls/minute, 5,000/hour, 10,000/day and 300,000/month, for non-commercial use; the API docs
  (`https://open-meteo.com/en/docs`) say several coordinates can be comma-separated in `latitude`
  and `longitude` and that the reply becomes a list.
- **What wind-map already does** was read from the public repository `amesclar/wind-map`, branch
  `develop` (pushed 2026-12-13): `backend/app/limits.py`, `config.py`,
  `routers/grid.py`, `services/grid_weather_service.py`, `grid_weather_cache.py`, `grid_box.py`,
  `marine_grid.py`, `services/open_meteo_usage.py`, and `frontend/src/hooks/useWindGrid.ts`,
  `useCurrentGrid.ts`, `useWaveGrid.ts`.
- **What the planner has today** was read in `apps/api/app/weather_cache.py`,
  `weather_usage.py`, `weather_sources.py`, `weather_service.py`, `weather_records.py`,
  `conditions_api.py`, `main.py` (`/health`) and `data/currents/stations.json`; and the shared
  package under `apps/api/.venv/.../weather_core` (`cache/`, `policy/`, `providers/open_meteo.py`).

The probes themselves spent about 860 weighted calls (about 460 for the default run and 400 for
the single 400-location request), under 9% of the day's 10,000. No probe received a 429.

## 2. How Open-Meteo charges for a grid

`X-RateLimit-Cost` from the live replies:

| Check | Locations | Requests | Cost | Bytes | Seconds | URL chars |
| --- | --- | --- | --- | --- | --- | --- |
| HRRR, 2 days, 4 variables, 1 location | 1 | 1 | 1.0 | 2,141 | 0.29 | 217 |
| HRRR, 2 days, 4 variables, 2 locations | 2 | 1 | 2.0 | 4,317 | 0.29 | 235 |
| HRRR, 1 day, 4 variables, 2 locations | 2 | 1 | 2.0 | 2,563 | 0.22 | 235 |
| GFS, 1 day, 1 variable, 2 locations | 2 | 1 | 2.0 | 1,681 | 0.21 | 188 |
| GFS, 16 days, 2 variables, 1 location | 1 | 1 | 1.0 | 10,661 | 0.21 | 190 |
| GFS, 16 days, 2 variables, 10 locations | 10 | 1 | 10.0 | 106,865 | 0.43 | 352 |
| Marine waves, 1 day, 3 variables, 1 location | 1 | 1 | 1.0 | 1,069 | 0.96 | 178 |
| Marine waves, 1 day, 3 variables, 2 locations | 2 | 1 | 2.0 | 2,158 | 0.90 | 196 |

The cost is exactly the number of locations. It did not change with the model, the number of
variables (1–4), the forecast length (1, 2 or 16 days), `current` against `hourly`, or the
forecast against the marine endpoint. The pricing page warns that more than 10 variables or more
than 2 weeks per location is weighted as several calls; none of those shapes was needed here, so
no extra weight was seen.

**Consequence:** one call with many coordinates is about **8 times faster** than one call per
point and costs the **same**. Ten locations in one call took 0.29 s; ten calls of one location
took 3.39 s (including 0.1 s of sleep between them, so about 2.4 s of network). Both cost 10.0.

The limits in the responses: `x-ratelimit-limit: 600.0`, `x-ratelimit-window: 60`. The vendor
page adds 5,000/hour, 10,000/day and 300,000/month. The planner's own spend counter records this
same header per reply (`weather_usage.py`: `COST_HEADER = "x-ratelimit-cost"`), sums it per UTC
day in `weather_cache.db`, and `/health` reports it as `upstream_spend_today`
(`main.py`). A grid request is therefore visible there as the number of points it carries.

## 3. Use case 1 — the grid over the visible map

### Points against spacing and zoom

The chart window is taken as 1440 × 820 px (the window less the top bar and footer), with the
cap of 20 per axis that wind-map uses (`MAX_GRID_DIM = 20`: 20 × 20 = 400 points, which leaves
room under 600 a minute for a pan).

| Spacing px | Cols × rows (cap 20) | Points | Weighted calls (wind) |
| --- | --- | --- | --- |
| 160 (coarse preview) | 9 × 5 | 45 | 45 |
| 120 (slow link, wind-map's `SLOW_BARB_SPACING_PX`) | 12 × 7 | 84 | 84 |
| **80 (recommended)** | 18 × 10 | **180** | **180** |
| 60 | 20 × 14 | 280 | 280 |
| 40 | 20 × 20 | 400 | 400 |

Point count depends on the window size and the pixel spacing, not on the zoom. Zoom changes what a
cell covers on the water:

| Zoom | Visible lon × lat (NM) | Grid spacing at 80 px, lon × lat (NM) | Points |
| --- | --- | --- | --- |
| 10 | 78.6 × 44.7 | 4.62 × 4.97 | 180 |
| 11 | 39.3 × 22.4 | 2.31 × 2.49 | 180 |
| 12 | 19.6 × 11.2 | 1.16 × 1.24 | 180 |

The model cells for comparison: HRRR 3 km = 1.62 NM, GFS 13 km = 7.0 NM, waves 25 km = 13.5 NM.
At zoom 10 an 80 px grid is still coarser than HRRR's cell; at zoom 12 it is finer than HRRR, so
the extra points repeat one cell's value. **Spacing should be the larger of the pixel spacing
and the model cell on screen**: never ask for more points than the model can distinguish.
For the same reason the waves layer (25 km ≈ 13.5 NM) can use a 160 px grid — 45 points instead
of 180 — without losing any detail.

### Window length

The window length does not change the number of points or calls: one request per location-chunk
returns the whole requested period for those locations. It changes the payload, and it changes
the cost only if the window is split across several HTTP requests:

| Shape | Bytes per location | Extrapolated for 180 points |
| --- | --- | --- |
| HRRR, 2 days (48 h), 4 variables | ~2,174 | ~391 KB (0.39 MB) |
| HRRR or GFS, 1 day, 4 variables | ~1,281 | ~231 KB |
| GFS, 16 days, 2 variables | ~10,687 | ~1.9 MB |

So a 48 h HRRR view is about 0.39 MB; a 16-day GFS view is about 1.9 MB for 2 variables (4
variables at 16 days were not measured). The grid should ask for **only the days the shown window
needs** (`start_date`/`end_date`) rather than `forecast_days=16`. It must not split a long window
into several requests for the same points, because each request is charged per location again:
GFS 16 days in one request cost 10.0 for 10 locations, so one request covers the whole horizon.
The planner's existing conditions rule of **7 days per request** is its own policy; a grid request
can use Open-Meteo's 16-day horizon in one request, or the window should clamp to 7 days in the
first version (a decision for SCRUM-1187's window rule).

### Pan and zoom sharing

With the grid lattice anchored at 0 (wind-map's `grid_box._lattice`), a pan reveals a strip of new
lattice points and the rest of the view is already cached:

| Pan reveals | New points (80 px grid, 18 × 10) |
| --- | --- |
| 10% of the width | 20 |
| 25% of the width | 50 |
| 50% of the width | 90 |
| a whole new view | 180 |

A zoom usually changes the number of columns and rows over the same water; overlapping lattice
points are still shared where the coordinates repeat, and the rest are fetched once.

### Request shape for use case 1

- One multi-coordinate request per **chunk of at most 150 locations**, the value wind-map settled
  on after Open-Meteo answered `414 Request-URI Too Large` to a URL holding hundreds of
  coordinates (`GRID_REQUEST_MAX_POINTS = 150`, about 3.3 KB per request with 6-decimal
  coordinates). In today's probe a single request with **400 locations at 4 decimals** (URL of
  7,399 characters) answered **HTTP 200** with 400 items in 0.65 s. That is one sample, and the
  smaller chunk is already proven, so 150 per request stays the safe rule: a 180-point view is
  two requests (150 + 30) and a 117-point plan grid is one.
- Requests run **one at a time**: wind-map's comment records that the free tier allows one
  concurrent request per IP.
- A point outside a regional model's domain fails the whole batch with a coverage 400
  (`weather_core.providers.open_meteo.COVERAGE_REASON`, "no data is available for this
  location"). `weather_core` already identifies that reply (`is_coverage_rejection`) and wind-map
  splits the chunk in half to find the covered points, capped at 24 split requests. The planner's
  grid endpoint should do the same and leave uncovered points null rather than inventing values.

## 4. Use case 2 — the grid over the course box

The owner decided on 2026-12-16 that the margin is **at least one grid cell** beyond the course
box. With a 20 × 12 NM course box (a plausible San Juans leg) and one grid cell of margin on
every side:

| Spacing NM | Margin NM | Cols × rows | Points | Weighted calls (wind) |
| --- | --- | --- | --- | --- |
| 1 | 1 | 23 × 15 | 345 | 345 |
| **2 (recommended)** | 2 | **13 × 9** | **117** | **117** |
| 3 | 3 | 9 × 7 | 63 | 63 |

The older margin ideas, shown at 2 NM spacing only for comparison (no longer proposed):

| Margin NM | Meaning | Cols × rows | Points |
| --- | --- | --- | --- |
| 0 | no margin | 11 × 7 | 77 |
| 2 | 2 NM (same as one cell here) | 13 × 9 | 117 |
| 3 | about 30 min at 6 kn | 14 × 10 | 140 |
| 4 | about 40 min at 6 kn | 15 × 11 | 165 |
| 5 | about 45 min at 6–7 kn | 16 × 12 | 192 |

The 2 NM spacing is about 3.7 km, close to HRRR's 3 km cell, so each point shows a distinct cell.
The grid has 117 points against 2–7 course legs — more than enough to answer "is the weather
better over there". At 2 NM spacing the 20 × 12 NM box with its 2 NM margin is 0.60° lon ×
0.27° lat around 48.53, −122.95.

One response carries the whole hourly series for the window, so **all plan hours cost the same as
one hour**. At 117 points and HRRR, a 1-day request is about 150 KB and a 2-day request about
254 KB; waves at 117 points for one day are about 127 KB. Since the 25 km wave cell is 13.5 NM,
the wave grid in plan mode can be coarser (3 NM over the box plus its cell: 9 × 7 = 63 points,
about 68 KB, 63 calls) with no visible loss.

### Cost of an edit

| Edit | New weighted calls (wind) |
| --- | --- |
| Move one waypoint 2 NM; the box grows with it (2 NM spacing) | 9 (one new column of 9) |
| Move one waypoint 2 NM (1 NM spacing) | 30 |
| Change the plan start hour inside the same UTC day | 0 (the cached series holds every hour of the day) |
| Change the model | 117 (a new cache key) |
| New course box that shares no points | 117 |

Editing is cheap when the grid is cached per lattice point and the page waits for the box to
settle: drag a waypoint, then fetch only the missing points when the box stops moving or Replan
is pressed. Drawing every intermediate box during a drag would spend calls for boxes the crew
never finishes.

### Current and tide in the grid

- **Current** comes from the CO-OPS harmonic stations, not from Open-Meteo: the planner's table
  has 8 San Juan stations, and `ConditionsService.place_current` selects the `MAX_STATIONS = 2`
  stations nearest the points passed and blends them at the point asked. A grid needs every
  station within the 20 NM radius of the **whole grid box** (at most 8), fetched once per station
  per window and blended per grid cell API-side. CO-OPS answers carry no cost header, so they add
  **0** to `upstream_spend_today`; each station reply is cached 30 minutes like today. That grid
  blend is a policy change for the build ticket (the two-station cap is for a point or a course's
  marks, not for a box). **Cost: no Open-Meteo calls.**
- **Tide** is one CO-OPS station (Friday Harbor, with the 25 NM warning), one call, cost 0.
- **Waves** are a separate marine request, charged the same one call per location; with overlays
  one at a time only the visible layer is fetched, so a view never pays for wind and waves
  together.

## 5. Cache rule

What the planner has today (`apps/api/app/weather_cache.py`):

- One SQLite table `weather_payload_cache` in `weather_cache.db`, primary key `(kind, detail,
  latitude, longitude, start, end, mode)`, **TTL 1800 s (30 minutes)** via `TableSpec`, with the
  package's `SqlitePayloadCache`.
- The key uses the **unrounded** latitude and longitude, because the planner samples route nodes
  and station positions a metre apart. That is right for a point and wrong for a grid: a grid
  must sit on a fixed lattice so a pan or a second plan asks the same coordinates again.

What wind-map does for its grids (`grid_weather_cache.py`, `grid_weather_service.py`,
`frontend/src/hooks/useWindGrid.ts`):

- Rows are keyed per **rounded lattice point, model and hour** (`COORD_CACHE_PRECISION = 2`), the
  lattice is anchored at 0 so overlapping views share coordinates, and one response for an hour
  stores **every hour of that UTC day** (SCRUM-166), so moving the time cursor inside the day
  costs no call.
- TTL is 30 minutes (`CACHE_TTL_SECONDS = 1800`); an explicit refresh re-fetches only rows older
  than the model's newest run (`refresh_clock`).
- The browser fetches a coarse 160 px preview after 350 ms of gesture and a fine 80 px grid after
  a 300 ms settle debounce (`PREVIEW_DELAY_MS = 350`, `SETTLE_DEBOUNCE_MS = 300`), repeats a
  failed settle once after 1.5 s, and clears the layer on a second failure rather than leaving
  old barbs up.

Recommendation for the planner:

1. **Lattice:** generate grid points by columns and rows over the bbox on a lattice anchored at 0
   (same maths as wind-map's `grid_box.grid_points`), round to 6 decimals, and cache each point
   per UTC day. Reusing the existing `weather_payload_cache` with `kind = "wind-grid"` (or
   `"wave-grid"`), `detail = model`, `latitude/longitude = lattice point`, `start = end = UTC day`
   needs no schema change and keeps the 30-minute TTL. `"current-grid"` can be held beside it the
   same way or derived from the station payloads already cached.
2. **Lifetime:** keep **30 minutes**. A model run cannot change more often than hourly (HRRR) or
   6-hourly (GFS), so 30 minutes is never more than one run stale and usually pays at most one
   extra fetch per run. A longer, run-aligned lifetime only helps if the model's run clock is
   known (SCRUM-1187 / SCRUM-1174); it can come later. The user-initiated "update to current
   predictions" action on a saved plan should bypass the cache (a forced refresh for the grid's
   points) rather than wait out the TTL.
3. **Pan/zoom threshold:** fetch only when the visible box holds lattice points that are not
   cached, after the map settles: **300 ms debounce** on a gesture, optional coarse **160 px**
   grid after **350 ms** (45 points) if the screens want something during a long pan. During a
   pinch or drag with no reveal of new points at the current lattice, fetch nothing. A zoom that
   refines the grid fetches only the points the finer lattice adds.
4. **Plan box threshold:** fetch when the course box or the model changes, on release or on
   Replan, debounced about 400 ms; fetch only the missing lattice points. Cache keeps the
   previous box's points for 30 minutes, so moving a waypoint back costs nothing.
5. **Chunking and order:** send at most 150 locations per upstream request, sequentially; merge
   cached and fetched points back into row-major lattice order; store the whole returned UTC day
   per point; a no-data point is not cached as a value (wind-map's SCRUM-225 rule).
6. **Recordings:** `RecordedSource.wind` matches any point within 0.5° of the single recorded
   place (48.53, −122.95) on 7–8 Nov 2026. The whole 20 × 12 NM + 2 NM box lies within 0.5° of
   that place, so a grid over the recording would return the same single-point payload for every
   cell — a flat field that is not a grid. The offline path needs a recorded multi-location
   payload in `fixtures/weather/`, or it should refuse a grid and say the recording holds one
   place. This is a deliverable for the grid build ticket, not a detail to hide.

## 6. Quota

Free tier: **10,000 weighted calls/day**, **5,000/hour**, **600/minute** (vendor pricing page and
the `X-RateLimit-*` headers). The planner's `/health` reports today's total as
`upstream_spend_today`; today a conditions request costs 2 Open-Meteo calls (one wind, one waves)
plus CO-OPS calls that add 0, and a plan that fetches its own conditions adds 4 wind probes per
leg (SCRUM-1082), so a one-leg plan is 6 weighted calls and a six-leg plan is 26. A grid plan
spends more at once but once.

Costed per action:

| Action | Open-Meteo weighted calls | Share of the day | Share of the minute |
| --- | --- | --- | --- |
| UC1 fresh view, wind, 80 px, 180 points, 2 chunks (150 + 30) | 180 | 1.8% | 30% |
| UC1 fresh view, waves at 160 px, 45 points | 45 | 0.45% | 7.5% |
| UC1 pan revealing 25% of the width | 50 | 0.5% | 8.3% |
| UC1 pan revealing 10% | 20 | 0.2% | 3.3% |
| UC2 new plan, wind, 2 NM spacing, 117 points, 1 request | 117 | 1.2% | 19.5% |
| UC2 new plan, waves at 3 NM, 63 points | 63 | 0.6% | 10.5% |
| UC2 new plan, current (≤8 CO-OPS stations) and tide (1) | 0 | 0 | 0 |
| UC2 edit, waypoint moves 2 NM | 9 | 0.09% | 1.5% |
| UC2 change model, same box | 117 | 1.2% | 19.5% |

Worst cases:

- **One minute:** three fresh 180-point views are 540 calls (90% of 600); a fourth in the same
  minute is refused by Open-Meteo. wind-map caps the browser's requests at 120/minute with a
  burst of 40 on its own side and caps the grid at 400 points. The planner's grid route should
  have its own per-address limit (for example 60 requests/minute, beside the existing chart-tile
  and planning limits) so a single tab cannot spend the minute's quota for every crew.
- **One crew day (8 hours):** assume one fresh view an hour plus ten pan-strips an hour of 25%,
  all shared through the 30-minute cache: 8 × 180 + 80 × 50 = **5,440 wind calls (54% of a day)**.
  Add waves at 160 px (8 × 45 + 80 × 13 ≈ 1,400) → about **6,840 calls (68% of a day)**. A fresh
  view every 5 minutes with no overlap for 8 hours would be 96 × 180 = 17,280 calls and exhaust
  the day; panning shares lattice points and the cache keeps repeat views free, but that ceiling
  is what `/health` must show.
- **One plan and its edits:** 117 wind + 63 waves = **180 calls** for a new plan; ten new plans a
  day = 1,800 calls (18% of a day); 2 NM waypoint edits at 9 calls each are negligible; five
  completely new 117-point boxes inside one minute are 585 calls, at the minute's edge, so the
  box fetch waits for the drag to end and has a per-address limit.
- **A combined crew day:** 20 fresh views (3,600) + 40 pans of 25% (2,000) + 10 new plans with
  waves (1,800) + edits (300) ≈ **7,700 calls (77% of the 10,000)**. That fits, with
  `upstream_spend_today` as the gauge; two clients on the free tier (this planner and wind-map)
  run two separate budgets as `docs/weather-core.md` already says.

For comparison, fetching a 180-point view point by point would make 180 HTTP requests and cost
the same 180 calls: nothing is saved, and the request wall-time rises from about 0.5–1 s to tens
of seconds (measured: 0.29 s for one 10-point call against 3.39 s for ten 1-point calls).

## 7. What goes in the planner's API

Today the planner has `GET /v1/conditions` (one point, one time window, wind chosen from
`WIND_MODELS`) and `GET /v1/forecast-models`; there is no grid route. wind-map's grid route is
`GET /api/weather/grid` with `min_lat, max_lat, min_lon, max_lon, cols, rows, model, time,
refresh`, returning points row-major with speed, gust, direction and temperature; its marine
grids are in `marine_grid.py`.

Recommended grid route for the planner:

- **`GET /v1/weather-grid`** with `min_lat, max_lat, min_lon, max_lon, cols, rows` (or a spacing
  in NM), `model`, `layer=wind|waves|current`, `start`, `end`, `mode`, and an optional `refresh`.
  Validate the box, the grid size (cap 20 per axis, at most 400 points), the model's horizon and
  the 16-day limit exactly as `ConditionsService._window` does today; a refusal names the rule
  (SCRUM-1187's window rule). Return one provenance block (model, mode, retrieved_at, age) and
  row-major points with their hourly values, null where the model has no data.
- **Upstream calls:** read cache first for the lattice points; fetch only misses in chunks of at
  most 150 locations, one request at a time, one request per UTC day (or per requested window)
  with `start_date`/`end_date` and the chosen model's `forecast_params(model)`; store the whole
  returned day per point; split a coverage 400 in half (cap 24) and keep covered points.
- **Layers:** wind and waves use Open-Meteo; current is blended from the CO-OPS stations within
  20 NM of the grid box (up to 8, cached 30 minutes) and costs no Open-Meteo calls; tide is
  unchanged.
- **Spend and limits:** the existing `PackageTransport` already records every Open-Meteo reply's
  `X-RateLimit-Cost` into `weather_usage`, so `/health`'s `upstream_spend_today` will include the
  grid without new accounting; add a grid-specific per-address rate limit and cap the grid size
  as above.
- **What `weather_core` already provides:** the cache protocol (`ForecastCache`, `CachedForecast`)
  and the schema-parameterised `SqlitePayloadCache`/`TableSpec` with TTL; `is_stale`;
  `forecast_params(model)`; the coverage-error identification and `QuotaExceededError` with
  `quota_reset_at`; the `ModelCatalogue`/`ModelMetadata` type and horizon helpers; and the pooled
  transport and retry. It does **not** contain a grid builder, batch fetch, lattice or grid
  cache: wind-map's versions live in its backend and frontend, not in the shared package, so the
  planner implements its own copy of the rules (not an import).

## 8. What stays unknown or unmeasured

- **The 414 threshold** was not reproduced: 400 locations at 4 decimals (7,399-character URL)
  returned HTTP 200 here, while wind-map records 414 for URLs holding hundreds of coordinates at
  its own precision (SCRUM-192). Chunks of 150 stay the safe published value (~3.3 KB at 6
  decimals); a build ticket can test a longer URL only if it needs to.
- **Timing** is one machine on one day: 0.21–0.65 s for forecast requests of 1–400 points and
  0.90–1.07 s for marine requests; a cold server or a busy minute will be slower. No 429 was hit,
  and the probes spent about 860 calls of the 10,000.
- **The 16-day GFS grid payload** was measured for 2 variables (~10.7 KB per point); 4 variables
  at 16 days was not measured. A single day's request is the recommended shape.
- **The wind-map live service quota** was not read; only its code was read (as pushed
  2026-12-13). Its grid cache key rounds coordinates to 2 decimals (~1.1 km); the planner's
  lattice may round to 6 decimals on the lattice instead — the cache key must be the same
  coordinates the grid generator produces.
- **The current grid** needs the two-station cap widened for a box (all stations within 20 NM of
  the box, up to 8). The probe counts that as zero Open-Meteo calls, but the CO-OPS call count
  and its cache share for a whole box were not measured live.
- **Offline recordings** hold one place (48.53, −122.95) for 7–8 Nov 2026; a grid over the
  recording would repeat that one payload for every cell unless a multi-location fixture is
  recorded or the grid is refused offline.
- **Saved-plan weather snapshots** (storing the grid readings a plan used) are a design for the
  saved-plan build ticket, not costed here.

## 9. Recommendation, in one list

- **Use case 1:** grid spacing **80 px**, capped at **20 × 20** (180 points at 1440 × 820;
  45-point coarse preview at 160 px, only on a long gesture); waves at **160 px** because its
  cell is 13.5 NM; spacing never finer than the model cell on screen. **180 weighted calls** per
  fresh wind view, **50** for a 25% pan strip, **0** for a repeat view inside 30 minutes.
- **Use case 2:** course box plus **one grid cell** margin (owner decision) at **2 NM spacing**:
  **117 points, 117 weighted calls** for wind, one request; waves at 3 NM: **63 calls**; current
  and tide **0** Open-Meteo calls; cache the lattice so a waypoint move costs about **9** calls
  and a start-hour change inside the day costs **0**.
- **Request shape:** one multi-coordinate request per **150 locations**, sequentially; one
  request carries the whole window (16 days measured at 1 call per location), so ask only for the
  days shown; never split the same points across requests for quota reasons — it multiplies the
  cost.
- **Cache:** lattice points anchored at 0, cached per point per UTC day in the existing
  `weather_payload_cache` table, **30-minute TTL**; fetch only missing points after a **300 ms**
  settle; a user-requested "update to current predictions" bypasses the TTL; a coverage 400
  splits the chunk and leaves the uncovered cells null.
- **Budget:** keep the grid under 4% of the 10,000-call day per fresh view, watch
  `upstream_spend_today` in `/health`, and give the grid route its own per-address rate limit
  (for example 60 requests/minute) so one browser cannot spend the 600-call minute.
