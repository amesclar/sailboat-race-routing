# Spike: the model short list, horizons and forecast-window data — SCRUM-1187

**Answer, first:** the active model selector should offer three models, one at a time:
**HRRR** (default, 3 km), **RRFS** (3 km, the long CONUS run) and **GFS** (0.11°, 16 days). All
three answer for the San Juans at 48.53, -122.95 and all three have an archive for the reference
weekend. RRFS is one new `Model` entry in the planner and no change to `weather-core`. The other
Open-Meteo models stay out of the first list: UKMO has a share-alike licence and a 7-day horizon,
and ICON and AIFS add nothing that HRRR, RRFS and GFS do not already cover. ECMWF IFS 9 km is the
next candidate if the crew wants a second long-range view. The selector's metadata comes from the
existing `GET /v1/forecast-models` once each model reports its own horizon, and the forecast window
clamps to the chosen model's horizon. This page records what was checked on **2026-12-17 at
04:32 UTC** (2026-12-16 20:32 PST) and what the build tickets need.

This is a measurement and a recommendation, not a build. No product code changed.

## 1. What was probed, and when

Every probe asked Open-Meteo at the reference point (48.53, -122.95) for hourly
`wind_speed_10m,wind_direction_10m` in UTC. The forecast probes used
`https://api.open-meteo.com/v1/forecast`; the archive probes used
`https://historical-forecast-api.open-meteo.com/v1/forecast`.

| Check | Request | Result |
| --- | --- | --- |
| Three models at once, 2 days | `models=ncep_hrrr_conus,ncep_rrfs_conus,ncep_gfs_seamless&forecast_days=2` | 200, 0.35 s, 2,895 bytes; 48 of 48 non-null hours for each model, 2026-12-17 00:00 to 2026-12-18 23:00 UTC |
| HRRR, 16 days | `models=ncep_hrrr_conus&forecast_days=16` | 200, 0.22 s, 11,396 bytes; **49** non-null hours, last 2026-12-19 00:00 UTC |
| RRFS, 16 days | `models=ncep_rrfs_conus&forecast_days=16` | 200, 0.18 s, 11,358 bytes; **79** non-null hours, last 2026-12-20 06:00 UTC |
| GFS, 16 days | `models=ncep_gfs_seamless&forecast_days=16` | 200, 0.12 s, 10,790 bytes; **379** non-null hours, last 2027-01-01 18:00 UTC |
| ECMWF IFS, 16 days | `models=ecmwf_ifs&forecast_days=16` | 200, 0.25 s, 11,010 bytes; 349 non-null hours, last 2026-12-31 12:00 UTC |
| AIFS Single, 16 days | `models=ecmwf_aifs025_single&forecast_days=16` | 200, 0.14 s, 10,986 bytes; 360 non-null hours, last 2026-12-31 23:00 UTC |
| UKMO Global, 16 days | `models=ukmo_global_deterministic_10km&forecast_days=16` | 200, 0.20 s, 11,232 bytes; 157 non-null hours, last 2026-12-23 12:00 UTC |
| ICON Global, 16 days | `models=icon_global&forecast_days=16` | 200, 0.15 s, 11,153 bytes; 169 non-null hours, last 2026-12-24 00:00 UTC |
| Archive, 7–8 Nov 2026 | `start_date=2026-11-07&end_date=2026-11-08`, one model per request | HRRR, RRFS and GFS: 200, 48 of 48 non-null hours each, 2026-11-07 00:00 to 2026-11-08 23:00 UTC |
| Four days, one model each | `forecast_days=4` | HRRR 49, RRFS 79, GFS 96 non-null hours |

At this hour HRRR and GFS returned the same numbers hour for hour and RRFS differed (for example
34.2 km/h from 155° against 21.9 km/h from 141° at the first hour), which shows the RRFS path
answers with its own field rather than a copy. It is one hour at one point, not an accuracy
comparison.

SCRUM-1174 (evaluated 2026-12-16) probed the same models over the same weekend and a 16-day
request; its counts differ slightly from today's because the window starts at today's 00:00 and
the model runs move. Both passes agree on the reach and on the refusals.

## 2. The short list

| Model | Open-Meteo id | Resolution and area | Update cadence | Horizon | Archive | San Juans | In the first list? |
| --- | --- | --- | --- | --- | --- | --- | --- |
| NOAA HRRR | `ncep_hrrr_conus` | 3 km, CONUS: the lower 48 states and the coastal waters around them | New run hourly; 18 h on off-cycle runs, 48 h on the 00/06/12/18Z runs | 48 h (planner's figure for planning) | Open-Meteo historical forecast from 2018-01-01 (SCRUM-688) | Yes | **Yes — default** |
| NOAA RRFS | `ncep_rrfs_conus` | 3 km, North America (CONUS 3 km; 13 km also offered) | Runs at 00/06/12/18Z; 84 h on those runs, 18 h on off-cycle runs | 84 h declared; at this check the latest 00Z run ended 2026-12-20 06:00 UTC, about 74 h ahead of the request | At least 2026-11-07/08 (checked today); earliest day unknown | Yes | **Yes** |
| NOAA GFS | `ncep_gfs_seamless` | 0.11° (~13 km), global | Every 6 h (00/06/12/18Z) | 16 days | Open-Meteo historical forecast from 2018-01-01 (SCRUM-688) | Yes | **Yes — long range** |
| ECMWF IFS | `ecmwf_ifs` | 9 km, global | Every 6 h | 15 days (349 of 384 hours today) | 2026-11-07/08 checked (SCRUM-1174); earliest day unknown | Yes | Next candidate |
| ECMWF AIFS Single | `ecmwf_aifs025_single` | 0.25° (~28 km), global | Every 6 h | 15 days (360 of 384 hours today) | 2026-11-07/08 checked (SCRUM-1174) | Yes | No |
| UKMO Global | `ukmo_global_deterministic_10km` | 10 km, global | Every 6 h, about 4 h open-data delay | 7 days (157 of 384 hours today) | 2026-11-07/08 checked (SCRUM-1174) | Yes | No |
| DWD ICON Global | `icon_global` | 13 km, global | Every 6 h | 7.5 days (169 of 384 hours today) | 2026-11-07/08 checked (SCRUM-1174) | Yes | No |
| PredictWind PWG, PWE, PWAi | none | Proprietary | — | — | — | — | No: no public API, no redistribution licence (SCRUM-1174) |

**Why these three.**

- **HRRR** is the finest model over the passes at 3 km and the planner's first choice today. It is
  the default the selector opens on, and the one a short race weekend is planned with.
- **RRFS** is NOAA's operational successor to the retired NAM and the model HRRR's own retirement
  is tied to (SCRUM-688). At 3 km it sees the same water as HRRR and reaches 84 h on the main runs
  instead of 48 h. One `Model` entry adds it; `weather-core` already sends `models=` through.
- **GFS** is the long-range choice at 16 days, the only model here that covers a race two weeks
  out, and the existing fallback in the automatic chain.

**Why not the others.**

- **ECMWF IFS** is a real candidate: 9 km, 15 days, answers here. It is not in the first list
  because it is coarser than HRRR and its 15-day role overlaps GFS, so it adds a third long-range
  choice before the crew has asked for one. It is one `Model` entry when they do.
- **AIFS Single** is 28 km, coarser than GFS, so it has no gain over the three above.
- **ICON** is the same 13 km class as GFS with a shorter horizon (7.5 days) and 3-hourly steps
  after 78 h.
- **UKMO** reaches only 7 days here, has a ~4 h delay, and its data are CC BY-SA 4.0 (share-alike).
  The licence needs a decision before the app displays or redistributes it, so it stays out.
- **PredictWind's own models** have no API and no licence to redistribute; they do not fit the
  stack (SCRUM-1174).

The observed last hours are shorter than the published horizons because the newest run was not
complete at the check time: HRRR returned 49 hours to 2026-12-19 00:00 UTC against a 48 h
planning horizon, and RRFS returned 79 hours to 2026-12-20 06:00 UTC against its 84 h main-run
horizon. The planner should keep the published horizon in the catalogue (`48 h`, `84 h`, `16 days`)
and clamp the window it offers to the last hour the model's reply actually carries, rather than
promise an hour that comes back null.

## 3. Where the selector's labels and availability come from

`GET /v1/forecast-models` already answers with one object per model in `WIND_MODELS`: `id`,
`label`, `resolution_km`, `area`, `update_hours`, `forecast_horizon_hours`, `archive_starts_on`.
That is what the selector needs, with two changes:

- `forecast_horizon_hours` is today `FORECAST_HORIZON_DAYS * 24` (384) for every model. It must
  become each model's own horizon: HRRR 48, RRFS 84, GFS 384. The same constant is used in the
  automatic chain's window rule (`_mode_for`) and in the package catalogue built in
  `weather_sources.py`; both must read the model's own horizon too.
- Add RRFS as one `Model` entry beside `HRRR` and `GFS` in `apps/api/app/weather_records.py`
  (`id="ncep_rrfs_conus"`, label, `resolution_km=3.0`, area, `update_hours=6`,
  `update_cycles_utc=(0, 6, 12, 18)`, `horizon_hours=84.0`).

`weather-core` does not change. `forecast_params(model)` already puts `models=<id>` on the request,
the transport, retry, quota and cache are the package's, and the model catalogue there is the
planner's own `ModelCatalogue` built from the planner's metadata. `app/weather_records.py` and
`app/weather_sources.py` are the only API edits, plus the recorded fixture below.

One API detail to settle in the build ticket: `WIND_MODELS` is both the pickable list and the
automatic fallback chain (HRRR then GFS). Adding RRFS to the pickable list should **not** silently
change the automatic fallback order the docs and tests record. Recommendation: keep one list of
models and a separate automatic chain `(HRRR, GFS)` chosen from it, so the selector offers HRRR,
RRFS and GFS while a request with no model still tries HRRR then GFS and says so. If the owner
prefers the automatic chain to become HRRR then RRFS then GFS, that is a one-line change and a
docs edit in the same ticket.

## 4. The clamp rule for the forecast window

For each model the forecast window is:

- **start:** the current hour, or the plan's start time, whichever the crew chose, never before
  the current hour for a forecast request;
- **end:** start plus the selected span, clamped to the last hour the model reaches:
  - HRRR: `min(now + 48 h, last non-null hour in the reply)`;
  - RRFS: `min(now + 84 h, last non-null hour in the reply)` — at 2026-12-17 04:32 UTC that was
    2026-12-20 06:00 UTC;
  - GFS: `min(now + 16 days, last non-null hour in the reply)`.

The page's **Forecast time** control spans that clamped window. **Now** jumps to the current hour
only when the window covers today; otherwise it clamps to the nearest hour in the window and the
button says **Latest** (SCRUM-1186).

When the crew changes the model, the window is clamped to the new model's reach and a short notice
says so, in the crew's zone. Proposed words, for the mockup review:

- Window shortened: **“HRRR reaches 48 hours ahead. Forecast time is now Sat 19 Dec 2026 04:00
  UTC, the last hour HRRR covers.”** (the hour in the crew's zone, with the zone named)
- Start outside a short model: **“HRRR does not reach 10 days ahead. Choose GFS (16 days), or move
  the forecast time inside 48 hours.”**
- A refusal from the API keeps its own words: “NOAA HRRR (3 km) via Open-Meteo forecasts 48 h
  ahead, and this window ends …; choose a model that reaches it or shorten the window”.

**A model that cannot serve the visible window** is shown **disabled in the selector with its
reason** — for example `HRRR — reaches 48 h; this window is 4 days ahead` — rather than hidden.
The crew can see the model exists and why it is unavailable, and the list does not move under the
pointer. The process for choosing one is the same: pick it and the window clamps.

**One more limit:** `GET /v1/conditions` refuses a window longer than 7 days
(`MAX_WINDOW_DAYS`). A 16-day GFS window is therefore two or three requests, not one. The build
ticket for the window must either split a long window into 7-day requests inside the API (one
grid call per 7-day chunk) or keep the selector's window at 7 days until it does. Recommendation:
the API splits internally, so the page and the mockups can offer the model's full horizon, and the
grid-cost spike (SCRUM-1189) counts the calls per chunk.

## 5. One model at a time

The selector chooses one model; there is no “automatic” entry in the redesigned picker. The
chosen model's name, grid resolution and forecast band (`HRRR · 3 km · 48 h`, `RRFS · 3 km · 84 h`,
`GFS · 13 km · 16 days`) sit beside the forecast time on the map and in Plan Setup, so the crew
always reads which predictions produced the numbers. A plan records the model id it was made
with, as the plan body already does (`conditions_source.model`), and a saved plan opens with its
own model, start time and weather (SCRUM-1190).

## 6. Offline recording

The committed recording (`fixtures/weather/index.json`) holds two wind payloads for one point
(48.53, -122.95, ±0.5°) and one weekend (2026-11-07 to 2026-11-08): `wind-hrrr.json`
(`ncep_hrrr_conus`) and `wind-gfs.json` (`ncep_gfs_seamless`).

- A recorded stack serves **HRRR and GFS** for that weekend and nothing else. Today's live probes
  confirm that a payload for the same request shape still exists in the archive for HRRR, RRFS and
  GFS on those days.
- **RRFS is not recorded.** Asking for it offline raises
  `the offline recording has no wind for ncep_rrfs_conus at 48.53, -122.95 over …; it covers
  2026-11-07–2026-11-08`. With RRFS added to the picker, the build ticket must add
  `wind-rrfs.json` for that weekend and an `index.json` row (one archived request, retrieved date,
  source string), or the offline round cannot test RRFS.
- A **recorded refresh** reads the archived hours in the recording (mode `archived`, provenance
  says it is a reconstruction, age from the `retrieved` time of 2026-12-05 21:16 UTC). It never
  fetches current predictions, so “Would you like weather updated to current predictions?” is
  served from the recording's hours or refused with the recording's window; it does not invent
  live data.

## 7. Recommendation and build effort

**Short list:** HRRR (default), RRFS, GFS. ECMWF IFS as the first optional fourth model later.
**Metadata:** existing `GET /v1/forecast-models` with each model's own horizon; no new endpoint
needed for the selector.
**Window:** clamp to the model's horizon and to the last hour the reply actually carries; long
windows split into ≤7-day requests.
**Unavailable model:** disabled in the selector with its reason; changing model clamps the window
with a notice.

Build work the spike implies (open as build tickets after the mockups and this note are accepted):

| Work | Where | Estimate |
| --- | --- | --- |
| RRFS `Model` entry, per-model horizon in `/v1/forecast-models`, automatic-chain window rule and package catalogue; recorded RRFS payload for 7–8 Nov 2026; tests | API (`weather_records.py`, `weather_parse.py`, `weather_sources.py`, `conditions_api.py`, `fixtures/weather`) | 3 points |
| Active model selector (short list, one model, disabled-with-reason state, name and band beside the clock), window clamp and notice, 7-day chunking, startup behaviour | Web (`TopBar.tsx`, time control, `ConditionsForm.tsx`, `useConditions.ts`) | 5 points |
| Docs: `docs/weather-sources.md` model table and window rules; requirements; manual checks | `docs/` | 1 point |

## What stays unknown

- No accuracy comparison of RRFS, GFS or ECMWF against HRRR or against sailed tracks over the San
  Juans was made. The list is chosen on resolution, horizon, cadence and licence, not on skill.
- The earliest archive day for RRFS (only 2026-11-07/08 was probed; HRRR and GFS are known to
  2018-01-01). RRFSv2 timing is NOAA's plan, not a date this note can promise.
- Whether Open-Meteo's 84 h RRFS horizon is consistently returned on the 00/06/12/18Z runs (today's
  00Z run ended at 78 h). The planner should clamp to the reply, not to the published figure.
- The quota cost of a grid built from these requests, and the cache keys and lifetimes for a
  model-attributed grid, are measured in SCRUM-1189, not here.
