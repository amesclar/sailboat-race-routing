# Sailboat Race Planner: Requirements and Architecture

Dec 4, 2026 · @Fred

A containerized web app on free tiers that takes a boat model, a race URL and a date, then returns a time-based sail plan and a tide-aware route exportable as GPX for the Pacific Northwest.

## Recommendations and next steps

Build version 1 as one container on a free Google Compute Engine VM, with SQLite, no sign-in and an LLM-assisted import of the SI and NOR, then prove it on one past race.

1. **Provision hosting.** Create a Google Cloud project with a budget alert, then an e2-micro VM in us-west1 (Oregon) running Docker Compose.
2. **Define the boat profile.** One record holds model, dimensions, polar table, crossover table and optional sail inventory. Load the J/120 ORC polar as the first profile, and make the model a parameter everywhere.
3. **Collect test races.** Download the SI and NOR for 2 or 3 past Pacific Northwest races and write down the expected course for each. These are the ground truth for extraction.
4. **Build the first vertical slice.** Manual course entry, waypoint dragging, evaluation of the track as drawn, GPX export and named saved runs, with one wind source and CO-OPS currents.
5. **Add extraction.** Run the question list in the SI/NOR section against the test races, and tune until the JSON imports cleanly and the map preview matches the expected course.
6. **Validate on a real race.** Compare the plan with the elapsed times and conditions from a past race before the crew relies on it.

The reasoning for each choice is in the sections below.

## Requirements summary

The app serves 1 to 3 crew in the days before and after a race. Inputs are a boat model (J/120), a race URL and a date; outputs are a sail plan and a GPX-exportable route.

| # | Topic | Decision |
| --- | --- | --- |
| 1 | Platform | Hosted web app with no sign-in in version 1, protected by an unlisted URL and rate limits. Local containerized environment for development iteration. |
| 2 | Boat data | ORC/ORR certificate polars for the J/120 as the default, with a manual override for measured polars as a later option. |
| 3 | Course data | Ideal: find the Sailing Instructions (SI) and Notice of Race (NOR) from the race URL. Next best: user pastes document URLs. Worst case: user uploads the documents. The extracted course is compared against map references, and the crew previews the extracted waypoints and track on the map before any routing runs. |
| 4 | Met-ocean | Pacific Northwest (Puget Sound, Salish Sea, Strait of Juan de Fuca). Open-source and free-tier sources only. Past dates use measured data. Future dates stay inside the forecast model window. |
| 5 | Objective | Fastest elapsed time using polars, wind and current, with a time-based sail plan (for example J1, then J2, then spinnaker) and crossover wind speeds. |
| 6 | Display units | The masthead's settings gear opens a dialog whose first setting reads the boat's hull lengths in feet or metres, remembered in the browser; a boat typed in feet is posted to the API in metres, and course and schedule distances stay in nautical miles (SCRUM-670). |
| 7 | Boat selection | The run page lists the saved boats with the class J/120 first and selects it; **Add boat** opens the form beside the list, and choosing another boat starts a fresh polar and plan (SCRUM-671). |

In scope for the first version: saving runs under a name, comparing saved runs, and moving waypoints. Out of scope: paid or restricted weather APIs (PredictWind, Windy), automatic multi-route alternatives, user accounts, and import of a sailed GPX track to compare planned against actual with measured wind and water values (a planned later feature).

## Clarifications

Five follow-up questions were answered after the first review. The first-round answers are in the requirements table above.

| # | Question | Answer | Effect on the design |
| --- | --- | --- | --- |
| 1 | How is access limited without sign-in? | Unlisted URL with rate limits | The API enforces runs per hour, a daily cap and a maximum job size. No accounts or login code |
| 2 | Where do saved runs live? | On the server, shared by the crew, plus JSON export and import | A small database with a free-text run name. Export and import double as backup |
| 3 | Is a Google Cloud billing account acceptable? | Yes, with budget alerts | Opens the free Compute Engine VM and Cloud Run. A budget alert and the job caps limit risk |
| 4 | What happens when a waypoint is dragged? | The edited track is re-evaluated as drawn | Version 1 needs an evaluator for a fixed track, which is simpler than the optimizing router. Re-optimizing between pinned points is a later option |
| 5 | Is a paid LLM API acceptable for SI and NOR extraction? | Yes, a few cents per race, plus a question list for use in any AI chat | A per-run cost cap, and a defined JSON import format so extraction works through the API or by pasting from a chat |

## Architecture at a glance

&#91;embedded content: architecture · 3 engines, 1 API, 1 data layer\]

The browser talks only to the API. The API runs three engines as background jobs: course ingestion and met-ocean data feed the router, which writes the sail plan and route to the stores.

## Components and free-tier hosting

Every component is open source or has a free tier that fits 1 to 3 users. One Python container does the server work, which keeps the system small and cheap to run.

| Component | Choice | Free-tier option |
| --- | --- | --- |
| Web app | React and TypeScript, MapLibre GL JS for the map, GPX download in the browser. Built to static files and served by the API container | Included in the VM |
| Access control | None in version 1. Unlisted URL, per-address rate limits, daily run cap and maximum job size | Free |
| API and jobs | Python FastAPI in one container. Course, weather and routing runs execute as background jobs with progress shown in the UI | Compute Engine e2-micro VM, always-free allowance |
| Reverse proxy | Caddy with automatic HTTPS certificates | Free, needs a domain name or a free dynamic DNS subdomain |
| Database | SQLite file for races, courses, marks, saved runs and plan metadata. Weather subsets and polars are kept as files | Free, on the VM disk |
| File storage | VM disk for SI and NOR documents, weather subsets and GPX output, with a nightly copy to a cloud bucket for backup | Google Cloud Storage free allotment |
| Map tiles | OpenStreetMap vector tiles in a Protomaps PMTiles file, with NOAA nautical chart overlays | Free, avoids the public OSM tile server limits |
| Document parsing | PyMuPDF or pdfplumber for text, then an LLM API call that answers the extraction questions. Marks and rules are always confirmed on the map | Parsers are free. The LLM call is the one paid item, with a per-run cost cap |
| Routing and polars | NumPy-based evaluator for a fixed track and isochrone router, with polar interpolation written for this app | Open source, runs in the API container |

Free-tier limits change, so confirm each one before committing. The data layer uses SQLAlchemy and a file-storage interface, so it can move to PostgreSQL or a cloud bucket later without changing the rest of the code.

## Platform decisions

Run everything on one free VM with Docker Compose and SQLite. Firebase Hosting and Cloudflare Pages add little here, because the app needs a Python backend either way.

### Containerization

Use Docker, with a Python lockfile (uv or pip-tools) inside the image.

- **Pro:** pins the operating system, Python version and native libraries, such as GRIB readers and geospatial packages, that are hard to install reliably with pip alone.
- **Pro:** the same images run in local development and on the VM, so environment differences disappear.
- **Pro:** moving to another host means copying a compose file and a data folder.
- **Con:** one more tool to learn, and image builds add minutes to each change.
- **Con:** file watching and disk speed are slower on macOS and Windows development machines.
- **Con:** logs and debugging are one step removed, through the container.

### Hosting options

| Option | Runs the Python backend | Visitor sign-in needed | Free allowance | Fit |
| --- | --- | --- | --- | --- |
| Compute Engine e2-micro VM | Yes, the full compose stack | No | One e2-micro in us-west1, us-central1 or us-east1, 30 GB standard disk, 1 GB North America egress a month ([source](https://cloud.google.com/free/docs/compute-getting-started)) | Best. A persistent disk suits SQLite, and Oregon is close to the race area |
| Cloud Run | Yes, as a container that scales to zero | No | 2 million requests, 180,000 vCPU-seconds and 360,000 GiB-seconds a month with request-based billing ([source](https://cloud.google.com/run/pricing)) | Workable. Its disk is temporary, so SQLite needs an external database. CPU is only allocated during requests, so background jobs need Cloud Run jobs or long requests |
| Firebase Hosting | Static files only | No | 10 GB storage, 10 GB a month transfer ([source](https://firebase.google.com/docs/hosting/usage-quotas-pricing)). The no-payment Spark plan excludes Cloud Run ([source](https://firebase.google.com/docs/projects/billing/firebase-pricing-plans)) | Poor alone. Pairing it with a Cloud Run API needs the paid Blaze plan |
| Cloudflare Pages | Static files, plus edge functions that are a poor fit for NumPy routing | No | Unlimited bandwidth, 500 builds a month ([source](https://pages.cloudflare.com/)) | Good static host, but the backend must live elsewhere |

Static hosting on Firebase or Cloudflare serves pages to anonymous visitors. Only the person deploying needs an account, a Google account for Firebase or a Cloudflare account for Pages, so the crew never needs Google accounts. The free e2-micro VM is small, so weather downloads are limited to subsets of the grid, and a swap file is added as a safeguard.

### Database: SQLite and PostgreSQL

| Factor | SQLite | PostgreSQL with PostGIS |
| --- | --- | --- |
| Operations | One file, no server to run | A server, or a managed free tier that may pause or limit use |
| Fit for 1 to 3 users | More than enough. One writer at a time is not a limit here | More than needed |
| Spatial work | Geometry is handled in Python with Shapely. SpatiaLite is available if needed | PostGIS is built in |
| Backup | Copy the file nightly to a bucket | Dumps or provider snapshots |
| Hosting fit | Needs a persistent local disk, so the VM, not Cloud Run | Works with Cloud Run through an external host |
| Growth | SQLAlchemy allows a later move to PostgreSQL | Already there |

SQLite is the recommendation. The spatial work in this app is routing, not database queries, so PostGIS adds little. Large weather grids stay as files outside the database.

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
3. **Route.** An isochrone router steps forward in time from the start. Boat speed for each heading comes from the selected boat model's polar at the true wind angle and speed. The boat's motion over ground adds the current vector at that place and time. Legs are constrained to pass each mark in order and to stay out of restricted areas and shoal water.
4. **Sail plan.** Along the chosen route, true wind speed and angle select the sail from the crossover table: J1, J2, J3, J4 or spinnaker. Consecutive legs with the same sail merge into a schedule with start time, change point and wind range. If the crew enters a sail inventory, only those sails are used and the planner falls back to the next best sail.

Outputs are a GeoJSON track for the map, a GPX file with a waypoint for each mark and each sail change, and a printable sail schedule. Crossover wind speeds start from published guidance for the selected boat model and can be edited by the crew. The J/120 is the first boat profile, not a fixed assumption.

### Saved runs, comparison and waypoint editing

A run holds the boat profile, course, date, data-source choices (wind model, current source, wave source), waypoints and results. The crew saves it under a name.

- **Comparison.** Select two or more saved runs to see elapsed time, sail schedule and tracks side by side. Because each run records its data sources, a difference can be traced to a change such as one wind model against another.
- **Waypoint editing.** The crew drags waypoints on the map. The evaluator recomputes boat speed, arrival times, current effect and the sail schedule along the edited track, and saves the result as a new run. Re-optimizing between pinned waypoints is a later option.
- **Backup and sharing.** Any run exports to a JSON file and imports back in.
- **Planned later feature.** Import a sailed GPX track, look up measured wind and current at each track time, and compare planned against actual.

## SI and NOR extraction: questions and import format

The app asks a fixed set of questions of the SI and NOR, and the answers come back as one JSON document that the app validates and previews. The same questions work through the LLM API or by hand in any AI chat.

1. **API path.** The app extracts text from the PDFs, sends it with the prompt below, validates the JSON and shows the preview.
2. **Chat path.** The crew attaches the SI and NOR to an AI chat, pastes the prompt, and pastes the JSON reply into the app's import box. This is also the fallback when a document is a scan or the API cap is reached.

### Prompt

```text
You are extracting race course data from a Notice of Race (NOR) and Sailing Instructions (SI) for a sailboat race.
Use only the attached documents. Answer every question. If the documents do not say, use null and list the question number under "unanswered".
For each answer give the document and section it came from in "source".
Copy coordinates exactly as written in "coordinate_as_written", and also give decimal degrees (WGS84) when the document allows.
Return only one JSON object that matches the schema.

1. Event: name, organizing club, venue, race date or dates, and time zone.
2. Divisions: which classes, rating systems (ORC, PHRF, one design) or fleets race, and the warning or start time of each.
3. Starting line: location, the marks or boats at each end, and the start procedure.
4. Course: the ordered list of marks for each course, with each mark's name, position and rounding side (leave to port or starboard). Say whether the course is fixed or chosen by signal on the day, and which divisions sail which course.
5. Finish line: location and the marks or boats at each end.
6. Changes: shortened-course rules, alternate courses and how a change is signaled.
7. Restricted areas: prohibited zones, traffic separation schemes, shoals, obstructions and any area the fleet must avoid, with a boundary where one is given.
8. Time limits: finish deadline, mark-rounding time limits and the scoring method.
9. Rules that affect routing: engine use, tide or current gates, mandatory waypoints and anything that limits where boats may sail.
10. Conflicts: amendments, addenda, and any place where the NOR and SI disagree, with which takes precedence.
```

### Import format

The schema below is the contract between the extraction step and the app. Fields the documents do not give stay null.

```json
{
  "schema_version": "1.0",
  "event": { "name": "", "organizer": "", "venue": "", "dates": ["YYYY-MM-DD"], "time_zone": "America/Los_Angeles" },
  "divisions": [ { "name": "", "rating_system": "ORC | PHRF | OneDesign | Other", "start_time_local": "HH:MM", "course_id": "" } ],
  "start_line": { "description": "", "ends": [ { "name": "", "lat": null, "lon": null, "coordinate_as_written": "" } ], "source": "" },
  "courses": [ {
    "id": "", "description": "", "selected_by": "fixed | signal | other",
    "legs": [ { "order": 1, "mark": "", "lat": null, "lon": null, "coordinate_as_written": "", "rounding": "port | starboard | none | null", "source": "" } ]
  } ],
  "finish_line": { "description": "", "ends": [ { "name": "", "lat": null, "lon": null, "coordinate_as_written": "" } ], "source": "" },
  "restricted_areas": [ { "name": "", "type": "prohibited | caution | traffic_separation | other", "polygon": [ [0.0, 0.0] ], "description": "", "source": "" } ],
  "time_limits": { "finish_deadline_local": "", "other": "", "source": "" },
  "routing_rules": [ { "rule": "", "source": "" } ],
  "conflicts": [ { "topic": "", "detail": "", "source": "" } ],
  "unanswered": [ 0 ]
}
```

### Checks after import

1. Validate the JSON against the schema and reject anything malformed with a message that names the field.
2. Check that every coordinate lies inside the venue's bounding box, which catches swapped latitude and longitude and missing minus signs.
3. Match each mark name against nearby seamarks and chart objects, and flag marks that are far from the match or have no position.
4. Show the start, marks, finish and restricted areas on the map with the quoted source beside each, so the crew can confirm or drag them.
5. Block routing until the crew confirms the course.

To control cost, the API path sends text only, caches results by document hash, and stops at a per-run token cap. Scanned documents go through OCR first, or the crew uses the chat path.

## Local containerized development

One `docker compose up` starts the whole app on a laptop, and the same images deploy to the hosted environment.

| Service | Image | Purpose |
| --- | --- | --- |
| web | Node, Vite dev server | Hot-reloading React app |
| api | Python, FastAPI with auto-reload | API and background jobs. The SQLite file and data folder sit on a mounted volume |
| fixtures | Saved SI, NOR and weather files | Runs the full pipeline offline for tests |

The hosted VM runs the same api image, with the built web files and Caddy added in front.

Settings come from environment variables, so switching between local and hosted means changing a file, not code.

## Delivery phases and risks

Build in four phases so the crew gets a usable plan early, starting with a manually entered course.

1. **Foundation.** Docker Compose environment, boat profile and race records, map with manual course entry, waypoint dragging, named saved runs, JSON export and import, GPX export, and rate limits.
2. **Conditions and polars.** NOAA wind, CO-OPS current and tide, buoy measurements, ORC polar import, a viewer for conditions along a track, and run comparison.
3. **Routing and sail plan.** Evaluator for a track as drawn, crossover table, optional sail inventory and sail schedule first. Then the isochrone router and checks against shoals and restricted areas.
4. **Document ingestion.** The JSON import and map preview first, used with the chat path. Then the API path, URL discovery of SI and NOR, and upload fallbacks.

| Risk | Effect | Mitigation |
| --- | --- | --- |
| SI and NOR are often scanned PDFs or hosted outside Regatta Network | Course extraction fails or is wrong | Three-level fallback, chat path, confirmation on the map, never route from unconfirmed marks |
| Public URL with no sign-in | Strangers or bots use up free-tier compute or LLM budget | Unlisted URL, rate limits, daily run cap, job size limit, budget alert |
| LLM misreads marks or rounding order | Wrong course shown as confident | Source quote beside each field, coordinate and seamark checks, crew confirmation |
| Free-tier limits or terms change | Hosting or data access breaks | Adapter layer, portable containers, nightly backup |
| Small free VM runs short of memory or CPU | Slow or failed weather processing | Download grid subsets only, add swap, limit one job at a time |
| Station-based current is coarse in narrow passes | Route timing errors near tidal narrows | Show confidence, add regional model output later |
| Polar or crossover data missing or out of date for a boat | Wrong boat speeds | Editable polar and crossover tables per boat profile |
| Forecast accuracy in inland waters | Plan differs from race-day conditions | Re-run plan on race morning, show forecast age |

Open items for the build: the exact J/120 certificate source, the list of Puget Sound current stations to use, a domain name for the VM, the monthly LLM cost cap, and which sailing instructions to use as the first test set.
