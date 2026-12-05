# Sailboat Race Planner: Requirements and Architecture

Dec 4, 2026 · @Fred

A containerized web app on free tiers that takes a boat model, a race URL and a date, then returns a time-based sail plan and a tide-aware route exportable as GPX for the Pacific Northwest.

## Requirements summary

The app serves 1 to 3 crew in the days before and after a race. Inputs are a boat model (J/120), a race URL and a date; outputs are a sail plan and a GPX-exportable route.

<!-- 
note for future;
+ need option to save iteration for later comparison; eg between wind/water models
+ how to support moving waypoints
-->

<!-- 
row 1 - 
authentication will not be required, future feature may allow name or user field to be entered to associate saved iterations

row 3 -
1. provide way to preview waypoints and track based on si/nor interpretation
-->

| # | Topic | Decision |
| --- | --- | --- |
| 1 | Platform | Hosted web app. Sign-in with the crew's existing Google accounts. Local containerized environment for development iteration. |
| 2 | Boat data | ORC/ORR certificate polars for the J/120 as the default, with a manual override for measured polars as a later option. |
| 3 | Course data | Ideal: find the Sailing Instructions (SI) and Notice of Race (NOR) from the race URL. Next best: user pastes document URLs. Worst case: user uploads the documents. The extracted course is then compared against map references. |
| 4 | Met-ocean | Pacific Northwest (Puget Sound, Salish Sea, Strait of Juan de Fuca). Open-source and free-tier sources only. Past dates use measured data. Future dates stay inside the forecast model window. |
| 5 | Objective | Fastest elapsed time using polars, wind and current, with a time-based sail plan (for example J1, then J2, then spinnaker) and crossover wind speeds. |

Out of scope for the first version: paid or restricted APIs (PredictWind, Windy), multi-route alternatives, and post-race comparison against an uploaded track.

<!-- 
1. user should be able to save routes under user specified name and move waypoints
2. future support for importing gpx files for planned vs actual comparison including measured wind/water values
-->

## Architecture at a glance

&#91;embedded content: architecture · 3 engines, 1 API, 1 data layer\]

The browser talks only to the API. The API runs three engines as background jobs: course ingestion and met-ocean data feed the router, which writes the sail plan and route to the stores.

## Components and free-tier hosting

Every component is open source or has a free tier that fits 1 to 3 users. One Python container does the server work, which keeps the system small and cheap to run.

<!-- 
1. in order to support dependency pining and environment isolation, please provide pro's/con's for containerization (eg docker) 
2. please provide pro/con of using Firebase or Cloudfare or xyz vs Google Cloud (existing account is available)
3. does Firebase or Cloudfare support unauthenticated web apps
4. if Firebase or Cloudfare is used for hosting, will Google accounts be required
5. user authentication will not be required for initial iteration
6. PostgreSQL seems heavy weight - what are the pro/con vs something like SQLite
-->

| Component | Choice | Free-tier option |
| --- | --- | --- |
| Web app | React and TypeScript PWA, MapLibre GL JS for the map, GPX download in the browser | Firebase Hosting or Cloudflare Pages |
| Sign-in | Google Identity Services (OAuth) with an allow-list of the crew's email addresses | Free |
| API and jobs | Python FastAPI in one container. Course, weather and routing runs execute as background jobs with progress shown in the UI | Google Cloud Run monthly free allowance, scales to zero |
| Database | PostgreSQL with PostGIS for races, courses, marks, weather cache and plans | Neon or Supabase free tier |
| File storage | S3-compatible bucket for SI and NOR documents, weather files and GPX output | Google Cloud Storage free allotment or Supabase Storage |
| Map tiles | OpenStreetMap vector tiles in a Protomaps PMTiles file served from the bucket, with NOAA nautical chart overlays | Free, avoids the public OSM tile server limits |
| Document parsing | PyMuPDF or pdfplumber for text. Rule-based extraction first, then an optional LLM step. The crew always confirms the result on the map | Open-source parsers. A local open model (Ollama) keeps the LLM step free |
| Routing and polars | NumPy-based isochrone router and polar interpolation written for this app | Open source, no hosting beyond the API container |

Free-tier limits change, so confirm each one before committing. The app is built so the database and bucket can move between providers without code changes.

## Data sources

All sources below are free and public. Past dates use measured or reanalysis data, and future dates are limited to what each forecast model publishes. The source names come from general knowledge and need a check of current endpoints and terms before build.

| Need | Future dates | Past dates | Notes |
| --- | --- | --- | --- |
| Wind | NOAA HRRR (3 km, short range) and GFS for longer range, from NOAA open data | HRRR and GFS archives on AWS open data, plus NDBC and NOAA CO-OPS station observations | HRRR resolves the Strait and Puget Sound better than GFS. Inland channels still need local station checks |
| Current and tide | NOAA CO-OPS current and tide predictions at Puget Sound and Salish Sea stations | Same predictions, as tidal current is predictable for any date | Station-based, so the router interpolates between stations. Regional model output is a later upgrade |
| Waves | NOAA WaveWatch III regional output | NDBC buoy measurements | Waves in inland waters are mostly fetch-limited and wind-driven, so a simple fetch estimate may be added |
| Polars | ORC certificate data for the J/120 | Same | Fallback is a hand-entered polar if the certificate is missing |
| Hazards and marks | OpenStreetMap seamarks and NOAA electronic navigational charts | Same | Used to cross-check SI marks and keep routes off shoals |

A small adapter layer wraps each source behind one interface that takes an area, a time range and a mode of forecast or measured. Results are cached in the database so repeat runs for the same race do not call the sources again.

## Core logic

A plan request runs four steps. Each step saves its result, so the crew can fix one step and rerun only what follows it.

1. **Course.** Fetch the race page, look for links to the SI and NOR, then fall back to a pasted document URL or an uploaded file. Extract start, marks, rounding order, finish, restricted areas and time limits. Show them on the map for the crew to confirm or drag into place. Each extracted mark is compared with chart and seamark positions, and mismatches are flagged.
2. **Conditions.** For the race date and area, load wind, current, tide and waves. Measured data is used for past dates and the forecast model for future dates. A date beyond the model window is refused with a clear message.
3. **Route.** An isochrone router steps forward in time from the start. Boat speed for each heading comes from the J/120 polar at the true wind angle and speed. The boat's motion over ground adds the current vector at that place and time. Legs are constrained to pass each mark in order and to stay out of restricted areas and shoal water.
<!-- route should specify boat model, J120 is just an example -->
4. **Sail plan.** Along the chosen route, true wind speed and angle select the sail from the crossover table: J1, J2, J3, J4 or spinnaker. Consecutive legs with the same sail merge into a schedule with start time, change point and wind range.
<!-- user can optionally provide sail inventory to affect sail plan -->

Outputs are a GeoJSON track for the map, a GPX file with a waypoint for each mark and each sail change, and a printable sail schedule. Crossover wind speeds start from published J/120 guidance and can be edited by the crew.

## Local containerized development

One `docker compose up` starts the whole app on a laptop, and the same images deploy to the hosted environment.

| Service | Image | Purpose |
| --- | --- | --- |
| web | Node, Vite dev server | Hot-reloading React app |
| api | Python, FastAPI with auto-reload | API and background jobs |
| db | PostGIS image | Local PostgreSQL with PostGIS |
| storage | MinIO | S3-compatible bucket that stands in for cloud storage |
| fixtures | Saved SI, NOR and weather files | Runs the full pipeline offline for tests |

Settings come from environment variables, so switching between local and hosted means changing a file, not code. Google sign-in uses a development OAuth client locally.
<!-- authentication will not be required for initial iteration -->

## Delivery phases and risks

Build in four phases so the crew gets a usable plan early, starting with a manually entered course.

1. **Foundation.** Docker Compose environment, Google sign-in, boat and race records, map with manual course entry and GPX export.
2. **Conditions and polars.** NOAA wind, CO-OPS current and tide, buoy measurements, ORC polar import, and a viewer for conditions along a track.
3. **Routing and sail plan.** Isochrone router, crossover table, sail schedule, and checks against shoals and restricted areas.
4. **Document ingestion.** Race URL discovery of SI and NOR, then URL and upload fallbacks, extraction, and map cross-checks.

| Risk | Effect | Mitigation |
| --- | --- | --- |
| SI and NOR are often scanned PDFs or hosted outside Regatta Network | Course extraction fails or is wrong | Three-level fallback, confirmation on the map, never route from unconfirmed marks |
| Free-tier limits or terms change | Hosting or data access breaks | Adapter layer and portable containers |
| Station-based current is coarse in narrow passes | Route timing errors near tidal narrows | Show confidence, add regional model output later |
| J/120 certificate data missing or out of date | Wrong boat speeds | Editable polar and crossover tables |
| Forecast accuracy in inland waters | Plan differs from race-day conditions | Re-run plan on race morning, show forecast age |

Open items for the build: the exact J/120 certificate source, which sailing clubs publish SI and NOR in machine-readable form, and the list of Puget Sound current stations to use.
