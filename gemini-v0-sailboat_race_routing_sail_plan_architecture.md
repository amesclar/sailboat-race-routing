# Sailboat Race Routing & Sail Plan Application — Requirements & Architectural Design

## 1. Project Overview

An application built for a small racing crew (1–3 members) active in the days leading up to and immediately following a coastal or offshore point-to-point sailboat race. Using boat specifications, race documentation, and marine environmental models (historical or forecast), the system auto-computes an optimal route and optional sail plan, allows crew members to interactively create, move, or delete waypoints, visualizes transitions on an interactive chart, and exports sat-nav-compatible GPX routes alongside a tabular sail plan.

## 2. Discovery Q&A Summary

1. **Course & Routing Scope**
   * **Question:** What types of courses are targeted (buoy vs. coastal/offshore point-to-point), and should the app auto-compute the route and sail plan or rely on manual plotting?
   * **Answer:** Coastal/offshore point-to-point courses. Ideally, the app should auto-compute the optimal route (required) and sail plan (optional).
2. **Waypoints & Race Link Parsing**
   * **Question:** How should start, intermediate waypoints/gates, and finish coordinates enter the app?
   * **Answer:** Ideally, the application finds and reads through the Sailing Instructions (SI) and Notice of Race (NOR) from the race URL. If required, the user can provide direct URLs for the SI and NOR, with direct document upload/input as a fallback. Additionally, users need the ability to **create, move, and delete waypoints** interactively.
3. **Environmental Data & Historical vs. Forecast Modes**
   * **Question:** How should wind, current, and wave data be sourced across past, present, and future dates?
   * **Answer:** Historical wind, current, and wave data for past races; prediction models within their forecast windows for future races.
4. **Routing Constraints, Polar Model & Sail Plan Details**
   * **Question:** What hazards/constraints apply, how should missing polar tables be handled, and how detailed should the sail plan be?
   * **Answer:** Constraints and hazards come from the SI/NOR (e.g., *"leave mark X to starboard"*) and available maps, with explicit user acceptance that some maps carry *"not for navigational purposes"* disclaimers. Missing polar tables fall back to available boat specs/estimates. The sail plan recommends sails (`#1`, `#2`, `#3`, `#4`, or spinnaker/reaching sails) based on True Wind Angle (TWA) and True Wind Speed (TWS).
5. **Deployment, Collaboration & Exports**
   * **Question:** How will the app be hosted and shared among the 1–3 crew, and what details are needed in the map view and exports?
   * **Answer:** Lightweight self-hosted/local Docker setup for development iteration, plus simple shared access via a Google Cloud Platform (GCP) hosted app. GPX export must contain a route suitable for loading into external sat-nav programs. The map should highlight sail changes with detail pop-ups, open a modal window with the sail plan on click, and support exporting a tabular sail plan containing time, waypoint number (map reference), and recommended sail.

## 3. System Architecture (Open-Source & Free-Tier Stack)

### High-Level Architecture Diagram

```text
+-----------------------------------------------------------------------+
|                        Client Web UI (React)                          |
|  - Race/Boat/Date Form + SI/NOR URL or File Upload + Risk Acknowledgment |
|  - Interactive Map (Leaflet + Seamarks)                               |
|    ├── Create / Drag-Move / Delete Waypoints (syncs w/ Route Solver)  |
|    └── Sail-Change Markers & Detail Pop-Ups                           |
|  - Sail Plan Modal                                                    |
|    ├── Interactive Table (Time, WP #, Map Ref, TWA/TWS, Sail)         |
|    └── Export Triggers: [ Download GPX ] [ Download CSV ] [ Print PDF ]|
+-----------------------------------+-----------------------------------+
                                    | REST / JSON + GPX / CSV / PDF
                                    v
+-----------------------------------------------------------------------+
|                     Backend API Service (FastAPI)                     |
|  +---------------------------+  +-----------------------------------+  |
|  | Race & Doc Parser         |  | Marine & Polar Engine             |  |
|  | - Race URL fetcher        |  | - Forecast & historical wind/     |  |
|  | - PDF/HTML/text extractor |  |   current/wave providers          |  |
|  | - Waypoint & rounding-    |  | - Polar lookup + parametric VPP   |  |
|  |   rule parser             |  |   fallback                        |  |
|  +---------------------------+  +-----------------------------------+  |
|  +---------------------------+  +-----------------------------------+  |
|  | Isochrone / Route Solver  |  | GPX & Sail Plan Generator         |  |
|  | - Land/hazard avoidance   |  | - Sail transitions by TWA/TWS     |  |
|  | - SI rounding constraints |  | - Standard GPX <rte>/<rtept>      |  |
|  | - User waypoint overrides |  | - CSV & PDF tabular sail plan     |  |
|  | - Unified WP re-indexing  |  |                                   |  |
|  +---------------------------+  +-----------------------------------+  |
+-------------------+-----------------------------------+---------------+
                    |                                   |
        +-----------v-----------+           +-----------v-----------+
        | SQLite + SpatiaLite   |           | External Free/OSS APIs|
        | (or Postgres/PostGIS) |           | - Open-Meteo Marine/  |
        | - Cached runs, polars,|           |   Weather, NOAA/NWS   |
        |   waypoints, & marine |           | - OpenStreetMap /     |
        |   grids               |           |   OpenSeaMap tiles    |
        +-----------------------+           +-----------------------+
```

## 4. Core Subsystems

### 4.1 Race, NOR & SI Ingestion Pipeline

* **Inputs:** Boat model and specifications (LOA, beam, draft, optional polar table), race URL (e.g., Regatta Network), optional direct NOR/SI URLs, or uploaded documents (PDF/HTML/text), plus target race date/time window.
* **Document Discovery & Extraction:** Crawls event pages for linked NOR/SI files and extracts text using open-source parsers (`pdfplumber`/`pypdf` for PDFs, `BeautifulSoup` for HTML).
* **Structured Course & Constraint Extraction:** Identifies start, finish, intermediate waypoints/gates, and rounding/passing directives (e.g., *"leave Lighted Buoy X to starboard"*). Displays extracted marks and constraints for crew verification prior to route computation, alongside a required acknowledgment banner for non-navigational chart overlays.

### 4.2 Interactive Waypoint Management (Create, Move, Delete)

* **Create Waypoints:** Crew members can click directly on the map (or insert a row in the waypoint list) to add mandatory marks, tactical turning points, or intermediate gates, optionally assigning a passing side (`Port` / `Starboard` / `Pass Through`).
* **Move Waypoints:** Dragging any waypoint marker on the Leaflet map (or editing its lat/lon coordinates in the sidebar) updates the waypoint position in real time.
* **Delete Waypoints:** Selecting a waypoint and choosing delete removes it from the active course sequence (while preserving the original parsed SI/NOR baseline so the crew can reset if desired).
* **Automatic Recalculation & Re-Indexing:** Any create, move, or delete action triggers a route re-solve between affected legs, recalculates estimated arrival times and TWA/TWS sail recommendations, and deterministically re-indexes `WP01`..`WPn` across the map, GPX export, and tabular sail plan.

### 4.3 Environmental Data Layer (Forecast & Historical)

* **Future Races (within forecast horizon):** Fetches gridded wind, wave, and ocean current forecasts from free/open endpoints such as **Open-Meteo** (Marine & Weather APIs) and **NOAA/NWS** marine/current models.
* **Past Races (historical / post-race review):** Queries historical/reanalysis marine and weather endpoints (e.g., Open-Meteo Historical Weather/Marine archives and NOAA historical buoy/current records).
* **Local Caching:** Stores retrieved marine grids and computed race scenarios in SQLite/SpatiaLite so all 1–3 crew members share fast responses without redundant API calls.

### 4.4 Polar Resolution & Sail Plan Engine

* **Polar Fallback:** Uses uploaded boat polar tables (CSV/JSON) when provided; falls back to a parametric Velocity Prediction Program (VPP) estimate derived from hull dimensions (LOA, beam, draft) and class profiles (e.g., J/120).
* **Sail Selection Logic:** Evaluates True Wind Angle (TWA) and True Wind Speed (TWS) along each routed segment to recommend the optimal sail inventory:
  * **Upwind / Close-Reaching:** Headsails `#1` (light/medium), `#2`, `#3` (heavy), or `#4` (storm/heavy air).
  * **Reaching / Downwind:** Reaching sails / Code Zero or Spinnaker based on TWA/TWS envelopes and VMG.
* **Transition Detection:** Marks exact coordinates and timestamps where sail changes occur.

### 4.5 Route Optimizer & Interactive Map UI

* **Route Solver:** Time-stepped isochrone / graph router operating over coastal/offshore navigable cells, honoring user-edited waypoints, shoreline/depth clearance, map hazards, and SI rounding constraints while minimizing elapsed passage time.
* **Interactive Map (React + Leaflet):**
  * Renders over **OpenStreetMap** and **OpenSeaMap** seamark layers.
  * Supports interactive waypoint creation, drag-to-move editing, and deletion.
  * Plots numbered waypoints (`WP01`..`WPn`), route legs, and highlighted markers at every **sail change**.
  * Clicking a sail-change marker opens a **pop-up** displaying local TWA, TWS, current, wave state, and outgoing/incoming sails.
  * Clicking on the route or sail-plan action opens a **modal window** containing the full sail plan table and export buttons.

## 5. Exports & Waypoint Synchronization

Every route point, user-added waypoint, and sail-change point shares a unified **Waypoint Number (`WP01`, `WP02`, ...)** across the map UI, the GPX file, and the tabular sail plan so crew members can cross-reference chartplotter screens with cockpit printouts.

### 5.1 Sat-Nav GPX Export (`.gpx`)

* Standard **GPX 1.1 XML** containing `<rte>` and `<rtept>` elements with `<name>WP01</name>`, `<cmt>` annotations (recommended sail and target TWA/TWS), and timestamps for direct import into chartplotters and mobile navigation apps.

### 5.2 Tabular Sail Plan Export (`.csv` & `.pdf`)

* **Formats:**
  * **CSV (`.csv`):** Generated with Python's built-in `csv` module for spreadsheets and mobile devices.
  * **PDF (`.pdf`):** Rendered via **WeasyPrint** or **ReportLab** as a high-contrast cockpit reference sheet.
* **Columns:**

| Column | Example Value | Description |
| :--- | :--- | :--- |
| **Time** | `2026-05-16 14:30 PDT` | Estimated arrival or sail-transition time |
| **Waypoint #** | `WP04` | Map reference ID matching GPX `<rtept><name>` |
| **Map Reference** | `48°12.45'N, 123°04.12'W` (Mark Name) | Coordinates and nearby SI/chart feature |
| **Event** | `Sail Change` / `Mark Rounding` / `User WP` | Distinguishes course turns, user waypoints, and sail evolutions |
| **Recommended Sail** | `Spinnaker (A2)` *(from `#1 Genoa`)* | Active sail for the upcoming leg and outgoing sail |
| **Conditions** | `TWA 135° · TWS 14 kt · Curr +1.2 kt` | Forecast or historical wind/current context |

## 6. Deployment & Hosting Strategy

* **Local Development & Iteration:** Containerized with **Docker** (`docker compose`) running the FastAPI backend, React frontend bundle, and persistent SQLite/SpatiaLite storage on a local laptop or workstation.
* **GCP Crew Sharing:** Deploy the identical container image to **Google Cloud Run** (free-tier scale-to-zero) or a free-tier **e2-micro** Compute Engine instance backed by **Cloud Storage** for persisted race files, gated by lightweight crew authentication (e.g., Google Identity-Aware Proxy or a shared crew access token).

## 7. Suggested Next Steps

1. **Define Core Data Schemas & API Contract**
   * Finalize JSON schemas for `BoatProfile` (dimensions + optional polar table), `CourseWaypoint` (source: `si_parsed` | `user_added`, coordinates, rounding rule), `RouteRun`, and `SailPlanRow`.
   * Specify REST endpoints for race/document ingestion, waypoint CRUD (`POST/PATCH/DELETE /waypoints`), route calculation, and `.gpx` / `.csv` / `.pdf` exports.
2. **Scaffold the Local Docker Repository**
   * Set up a clean monorepo (`backend/` with FastAPI + Python geospatial libraries, `frontend/` with React + Vite + Leaflet, and `docker-compose.yml` with a persistent SQLite/SpatiaLite volume).
3. **Build & Validate the Marine Data + Polar/Sail-Selection Prototype**
   * Connect **Open-Meteo** (forecast & historical) and **NOAA** endpoints for a sample coastal race window, test the parametric J/120 polar fallback, and verify TWA/TWS sail transitions (`#1`–`#4` and Spinnaker).
4. **Implement the Interactive Map, Waypoint Editor & Route Solver**
   * Build the Leaflet map with OpenSeaMap overlays, drag/create/delete waypoint controls, sail-change pop-ups, and the Sail Plan modal connected to the route solver.
5. **Verify Exports & Deploy to GCP**
   * Validate generated `.gpx` files in a target sat-nav/chartplotter app, verify `.csv`/`.pdf` sail plan formatting, and deploy the container to **Google Cloud Run** for crew testing.