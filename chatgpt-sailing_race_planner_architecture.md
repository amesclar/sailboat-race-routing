That changes an important architectural assumption. The application is a **pre-race planning and preparation tool**, not an onboard navigation application.

I'll treat this as the answer to Question 5.

Question 5 captured

**Operational model: Pre-race planning, offline deliverables.**

The primary workflow will be:

1. Enter boat model and sail inventory. 
2. Enter the Regatta Network event URL and race date.
3. Discover and process the NOR and SI.
4. Retrieve historical, current or forecast wind, current and wave conditions appropriate to the race date.
5. Calculate the recommended sail plan and optimized route.
6. Display the route on an interactive map with GPS waypoints.
7. Export a GPX file for loading into the boat's GPS navigation system.
8. Generate a printable PDF sail plan, with sail recommendations aligned to route waypoints.

<!-- sail inventory should default to genoa 1,2,3,4 and spinnaker light,medium,heavy-->

The PDF should ideally include:

- Race and boat information.
- Weather and ocean-condition summary.
- Waypoint number, coordinates and rounding instructions.
- Recommended sail for each route segment.
- Expected wind speed and direction. 
- Estimated boat speed and passage time.
- Assumptions, data sources and forecast timestamp.

**Connectivity implication:** The application does not need onboard offline functionality. It does need reliable export of self-contained GPX and PDF deliverables. This simplifies the initial architecture considerably.

# **Sailing Race Planner — Proposed Application Architecture**

Architecture and product requirements · Version 1.0 · December 4, 2026

## **1. Executive summary**

I recommend building this as a lightweight, modular web application using Python, PostgreSQL/PostGIS, MapLibre and open-source sailing/weather-routing algorithms.

The application should be designed around one central concept:

**Convert race instructions, boat performance characteristics and marine weather forecasts into an optimized sailing plan that can be loaded into the boat's navigation system and printed for the crew.**

The initial target is 1–3 crew members, with a single race-planning workspace and relatively low computing requirements.

**Primary deliverables**

**Interactive race map**

Race course, optimized route, GPS waypoints and weather overlays.

**GPX export**

Waypoints and ordered route for transfer to the boat's GPS.

**Printable PDF sailing plan**

Sail recommendations, weather conditions, waypoint sequence and estimated passage times.

## **2. Proposed user workflow**

1. **Create race project**

   Enter:
   - Regatta Network event URL.
   - Race date.
   - Boat model (e.g. J/120).
   - Sail inventory.
2. **Discover race documentation**

   Automatically locate and retrieve:
   - Notice of Race.
   - Sailing Instructions.
   - Applicable amendments.
   - Course diagrams and mark information.

   Extract race-specific details and ask the user to verify them.
3. **Discover boat characteristics**

   Research manufacturer specifications, class information and available sailing polars.

   User confirms boat configuration and sail inventory, and supplies missing performance data where necessary.
4. **Retrieve environmental conditions**

   Retrieve wind, current, wave and tidal information for the race location and date.

   Select historical observations/reanalysis, current conditions or forecasts as appropriate.
5. **Calculate sailing strategy**

   Calculate predicted boat speed, evaluate alternative routes, determine sail selection and estimate race completion time.
6. **Review proposed sailing plan**

   Display the course and optimized route on an interactive map.

   Allow manual corrections to course marks, waypoints and sailing assumptions.
7. **Generate deliverables**

   Export GPX and generate the printable PDF sailing plan.

## **3. Recommended technology stack**

The following is my recommended combination. All primary software components are open source.

| Application component  | Recommended technology            | Purpose                                   |
| ---------------------- | --------------------------------- | ----------------------------------------- |
| Web frontend           | React + TypeScript                | User interface                            |
| Mapping                | MapLibre GL JS                    | Interactive maps                          |
| Backend                | Python + FastAPI                  | Application API                           |
| Database               | PostgreSQL + PostGIS              | Race, boat and geographic data            |
| Document processing    | PyMuPDF + Tesseract               | NOR/SI extraction and OCR                 |
| Web document discovery | Python + BeautifulSoup/Playwright | Regatta Network and boat research         |
| Weather processing     | Python + xarray                   | Environmental data processing             |
| Routing engine         | Python                            | Polar calculations and route optimization |
| GPX generation         | gpxpy or GDAL                     | GPS route export                          |
| PDF generation         | ReportLab                         | Printable sailing plans                   |
| Deployment             | Docker Compose                    | Application deployment                    |

**Why this combination?**

Python is particularly appropriate because the most computationally important elements—weather processing, numerical calculations, sailing polars, geospatial calculations and document extraction—have mature Python libraries.

MapLibre provides an open-source browser mapping engine without requiring a proprietary mapping SDK.&#x20;

[image](https://www.google.com/s2/favicons?domain=https://maplibre.org\&sz=32)

MapLibre GL JS+1



GDAL supports GPX waypoint, route and track creation, while ReportLab provides PDF generation.&#x20;

[image](https://www.google.com/s2/favicons?domain=https://gdal.org\&sz=32)

GPS Exchange Format — GDAL documentation+1



## **4. Proposed architecture**

I recommend a modular monolithic architecture initially, rather than microservices.

This means one deployable backend application with logically independent modules. It reduces operational complexity while allowing the routing engine, weather processing and document extraction to become independent services later if necessary.

## **Application architecture**

**USER INTERFACE**

React / TypeScript / MapLibre

Race setup · Boat setup · Map · Results · Downloads

**APPLICATION API**

Python / FastAPI

Authentication · Project management · Workflow orchestration

**Race document module**

URL discovery, NOR/SI downloads, PDF parsing, course extraction

**Boat research module**

Specifications, sail inventory, polar discovery and validation

**Weather module**

Wind, currents, waves, tides, forecasts and historical data

**Routing engine**

Polar calculations, sail selection, route optimization

**OUTPUT GENERATION**

Map data · GPX generator · PDF sailing plan

**PERSISTENCE**

PostgreSQL + PostGIS + document storage

Projects · Boat profiles · Race documents · Weather snapshots · Routes · Exports

External data providers connect to the appropriate backend modules. They should never be accessed directly from the browser.

## **5. External data sources**

This is probably the most important part of the application. The quality of the recommended route will depend heavily on the quality, resolution and availability of the underlying data.

I would avoid depending on a single weather provider.

### **5.1 Wind, current, waves and tides**

[NANOOS : News](https://images.openai.com/static-rsc-4/C6oLLfHSP5lSr5nMmSbWE2Gr2f0Hr1bC3SFrnSBu50o8zDoAWmnQJA5BXAQfL-gNP-KAFdqUFLo7DK3Q-mQxO7UXw2ypq9wJPZYZ2nO0d_P1Png4312UtoDvN29McvfFFnF5ImXJM2F-HvSD1pzqqJ7XTvlpnUAJNQKtK6oXwMU?purpose=inline)

**NOAA SSCOFS**

Primary regional current source

- Currents and water levels.
- Forecast guidance up to 72 hours.
- Four forecast cycles daily.
- Specific coverage of Puget Sound, San Juan Islands and Strait of Juan de Fuca.

Source: [NOAA SSCOFS](https://www.tidesandcurrents.noaa.gov/ofs/sscofs/sscofs.html?utm_source=chatgpt.com) and [NOAA data access](https://www.tidesandcurrents.noaa.gov/ofs/sscofs/sscofs_info.html?utm_source=chatgpt.com).

[Guide to passage planning: here’s how to plan a cruise efficiently and safely • Aqua Map](https://images.openai.com/static-rsc-4/mQhw0pYbPKob-6A9BRMDjhweTZt0zI3usPvvpXPy4kd2aHi46A0giUCljsgBNxDgicLyu-wEMHtJMu4wZJZdJ1yxuPTdQsmVvNhOVKAwWZrNzJMoLJpzYa_ggzZ9YHtwe8wfAZkPl3eafkoUEDpPESUZOGrJLf1KmhjSsd9uZt4?purpose=inline)

**Open-Meteo Marine API**

Primary marine weather source

- Wave height, direction and period.
- Wind-wave and swell information.
- Ocean current velocity and direction.
- Sea-level height.
- Forecast and historical data products.

Wave forecasts are approximately 5 km resolution; currents and tides approximately 8 km.

[Marine API documentation](https://open-meteo.com/en/docs/marine-weather-api?utm_source=chatgpt.com).

[NDBC 46041](https://images.openai.com/static-rsc-4/F1TaAbaLVeQtMIa9esmLPXbULQqO9nPLY1fffMPTp_txpX5yFaFjbxLdZC_EMyhKQsluLYMcXUKueJ2G4ayp2LlPvcHOWVyAVFXDTf5EIYojRr4aqRT2YSaln3g1ckk31o2mqCdYRZcwDna32i2tFE09c3FbhgiVKgj3scpaVno?purpose=inline)

**NOAA NDBC**

- Actual measured wind.
- Wave height and period.
- Observed marine conditions.
- Historical buoy data for post-race comparisons.

Useful for validating forecasts against observations.

**Important consideration:** Open-Meteo's regional resolution may be insufficient for some narrow passages and localized current effects. SSCOFS should therefore be the preferred regional current model where available.&#x20;

[image](https://www.google.com/s2/favicons?domain=https://open-meteo.com\&sz=32)

Open Meteo+2



### **5.2 Historical, current and future dates**

The application should have three distinct data acquisition modes.

| Race date | Data approach                                                         |
| --------- | --------------------------------------------------------------------- |
| Past      | Archived model data, historical observations and available reanalysis |
| Present   | Latest observations and model nowcasts                                |
| Future    | Weather forecasts and marine model predictions                        |

There is an important limitation: weather forecasts cannot reliably predict a race months in advance. For future races beyond the forecast horizon, the application should offer climatological conditions as a planning reference, not represent them as a forecast.

NOAA's archived hydrodynamic data provides historical model output, although the availability and delay vary by dataset.&#x20;

[image](https://www.google.com/s2/favicons?domain=https://www.ncei.noaa.gov\&sz=32)

NCEI+1



### **5.3 Regatta Network integration**

The initial integration should support:

`https://www.regattanetwork.com/event/{event_id}`

The document discovery module should:

1. Load the event page.
2. Locate the Current Race Documents section.
3. Identify NOR, SI and amendments.
4. Download the documents.
5. Identify document versions and posting dates.
6. Determine which documents apply to the selected race date.
7. Extract the course, marks, coordinates and rounding instructions.

This is a realistic integration target: Regatta Network event pages expose downloadable race documents and amendments.&#x20;

[image](https://www.google.com/s2/favicons?domain=https://www.regattanetwork.com\&sz=32)

Regatta Network+2



However, extracting a document is easier than interpreting its complete sailing instructions. The application must retain a review step for course geometry and race-specific restrictions.

### **5.4 Boat specification discovery**

I recommend a separate boat research module.

Suggested research hierarchy:

1. Manufacturer specifications.
2. Class association documentation.
3. ORC or other published rating/performance information.
4. Sailing forums and other secondary sources.
5. User-supplied specifications.

For sailing polars:

- Search for publicly available model-specific polars.
- Identify their source and measurement assumptions.
- Import CSV/Excel files.
- Provide a polar visualization for verification.
- Permit user corrections.

The application should never silently substitute generic polars for verified boat-specific performance data.

**A particularly important distinction:** The sail inventory must be represented separately from the boat's polar data. The user may have a particular No. 1, No. 2, No. 3, No. 4 and spinnaker, but the boat's generic polar may not identify the best sail for each condition.

The sail selection engine will therefore need sail-specific performance information or user-defined wind and angle operating ranges.

<!-- if needed the user can provide boat specific wind range/sail combinations -->

## **6. Core application modules — detailed design**

### **6.1 Race document processing**

This module is responsible for turning the race documents into structured, machine-readable course information.

I recommend a two-stage process.

**Stage A — Document extraction**

- Python Playwright or BeautifulSoup for web discovery.
- PyMuPDF for PDF text extraction.
- Tesseract OCR for scanned documents.
- Table and diagram extraction where necessary.
- Document hashing to identify changes and duplicates.

**Stage B — Structured interpretation**

Extract the following data:

| Data element    | Example                  |
| --------------- | ------------------------ |
| Race name       | Round the County         |
| Race date       | September 2027           |
| First warning   | 10:55                    |
| Start line      | GPS coordinates          |
| Mark 1          | Smith Island             |
| Mark 1 rounding | Leave to port            |
| Mark 2          | Hein Bank                |
| Mark 2 rounding | Leave to starboard       |
| Finish          | GPS coordinates          |
| Course sequence | Start → M1 → M2 → Finish |

I would use an AI-assisted extraction layer with structured JSON output, but not let an AI model independently determine coordinates or course geometry without validation.

For example, if the SI says "round the buoy located approximately 0.5 NM east of Smith Island," the application needs to identify the actual mark and its location, rather than blindly treating the island as the mark.

**Recommended implementation:** A human verification screen showing the extracted course on the map, with the original document and page reference available alongside it.

This is a critical quality-control step.

<!-- can we provide an easy way for the user to identify the si reference on a map; eg select/move a waypoint -->

### **6.2 Boat specification and polar processing**

The boat module should store three distinct categories of information.

**A. Boat characteristics**

- Manufacturer and model.
- Length overall.
- Waterline length.
- Beam.
- Draft.
- Displacement.
- Keel type and configuration.
- Rig dimensions.
- Other relevant performance characteristics.

**B. Sail inventory**

Example for a J/120:

| Sail ID | Sail type | Configuration            |
| ------- | --------- | ------------------------ |
| 1       | Headsail  | No. 1                    |
| 2       | Headsail  | No. 2                    |
| 3       | Headsail  | No. 3                    |
| 4       | Headsail  | No. 4                    |
| 5       | Spinnaker | Symmetrical/asymmetrical |
| 6       | Mainsail  | Main                     |

These are illustrative inventory labels, not assumed J/120 specifications.

Additional fields should allow the user to enter sail area, manufacturer, design, wind range and preferred sailing angles.

**C. Sailing polars**

The routing engine should consume a normalized polar dataset:

| True wind speed | TWA  | Boat speed |
| --------------- | ---- | ---------- |
| 8 knots         | 45°  | 5.8 knots  |
| 8 knots         | 60°  | 6.3 knots  |
| 8 knots         | 90°  | 6.7 knots  |
| 8 knots         | 120° | 6.5 knots  |
| 12 knots        | 45°  | 6.8 knots  |

These values are illustrative only.

The engine should interpolate between polar points rather than relying on exact matches.

It should also retain:

- Source of the polar.
- Date acquired.
- Whether it is measured or estimated.
- Associated sail configuration.
- Any performance adjustments.

### **6.3 Weather processing**

The weather module should produce a common internal data format regardless of the original provider.

For example:

```
{
  "timestamp": "2027-09-12T18:00:00Z",
  "latitude": 48.45,
  "longitude": -123.05,
  "wind_speed": 12.0,
  "wind_direction": 240,
  "current_speed": 1.2,
  "current_direction": 90,
  "wave_height": 0.5,
  "wave_period": 4.0
}
```

All values should have explicit units and documented direction conventions.

The application should interpolate conditions along each proposed route segment and over the expected race duration.

This is important because conditions in the Strait of Juan de Fuca can be materially different from those in Puget Sound.

### **6.4 Sailing route optimization**

This is the application's most technically interesting component.

I recommend separating the routing engine into three logical functions.

**Function 1 — Boat performance calculation**

Inputs:

- True wind speed.
- True wind angle.
- Boat polar.
- Sail inventory.
- Current.
- Wave conditions.

Outputs:

- Predicted boat speed through water.
- Predicted speed over ground.
- Best sail selection.
- Predicted course over ground.

**Function 2 — Route optimization**

Use an isochrone-based routing algorithm.

An isochrone algorithm evaluates possible boat positions over successive time intervals, using the boat's polar performance and environmental conditions to identify promising routes.

The basic process:

1. Start from the race starting position.
2. Generate possible sailing directions.
3. Calculate boat speed using the polar.
4. Adjust ground velocity for current.
5. Evaluate the resulting positions.
6. Repeat across successive time intervals.
7. Identify the fastest feasible route to the next mark.
8. Continue through the prescribed race course.

The engine must respect:

- Mark sequence.
- Required rounding direction.
- Start and finish boundaries.
- Navigational exclusion areas.
- Land and other known geographic obstacles.

The route optimizer should not simply choose the shortest distance between marks. It should seek the fastest feasible sailing route.

**Function 3 — Sail selection**

For each route segment, calculate the expected wind angle and speed and compare them with the available sail configurations.

Example:

| Route segment | Wind     | TWA  | Recommended sail |
| ------------- | -------- | ---- | ---------------- |
| Start → M1    | 8 knots  | 45°  | No. 1            |
| M1 → M2       | 12 knots | 95°  | No. 2            |
| M2 → M3       | 15 knots | 145° | Spinnaker        |

Again, these are illustrative.

The engine should calculate whether a sail change is worthwhile, rather than switching sails every time a small forecast variation occurs.

A configurable sail-change penalty or hysteresis threshold will help produce a practical crew plan.

**Existing open-source project worth investigating**

[GWeatherRouting: Open-source sailing routing and navigation — GWeatherRouting](https://images.openai.com/static-rsc-4/Xh2ERDJpCPEOphLv3l1SMmjr1DlPnfVN-YjZVz_13loHp9qlmmRxHwse4XVGUk_KfIhbhn9H1q6-2P0V1-pN-BPzcYXz5JvQb4irKx1JJNL0CDOF6Gi9XENQpwsdOAjkXJM430in-X0bcT6Dk7BQX3j3-MmXP-NTYTC7FiRuLEY?purpose=inline)

**GWeatherRouting**

[GitHub repository](https://github.com/dakk/gweatherrouting?utm_source=chatgpt.com)

Written in Python, it supports multi-point sailing weather routing, boat polars, GRIB weather data and GPX import/export.

I would evaluate its routing algorithms and data structures before writing a new routing engine. Its existing desktop application need not be adopted.

Its exact license and suitability for reuse should be checked before incorporating code into the application.

**Future architectural extension — Option 3**

The routing engine should have separate interfaces for future tactical features:

- Layline calculations.
- VMG optimization.
- Tacking and gybing decisions.
- Wind-shift analysis.
- More sophisticated wave-performance corrections.
- Alternative route comparisons.

This avoids having to rewrite the initial route optimizer.

## **7. Database design**

I recommend PostgreSQL with PostGIS for geographic data.

A proposed initial logical data model:

| Table               | Purpose                                |
| ------------------- | -------------------------------------- |
| Users               | Crew/user accounts                     |
| Projects            | Race-planning projects                 |
| Boats               | Boat identity and specifications       |
| SailInventory       | Sails associated with a boat           |
| BoatPolars          | Polar datasets                         |
| PolarPoints         | Wind speed, angle and boat speed       |
| Races               | Race date, event and start information |
| RaceDocuments       | NOR, SI and amendments                 |
| CourseMarks         | Coordinates and rounding instructions  |
| WeatherSnapshots    | Weather model and observation data     |
| WeatherGrid         | Spatial/time environmental conditions  |
| Routes              | Calculated alternative routes          |
| Waypoints           | GPS coordinates and sequence           |
| SailRecommendations | Sail recommendation by route segment   |
| Exports             | Generated GPX and PDF files            |

A useful design decision is to associate every generated route with the exact versions of the boat configuration, polar data, race documents and weather data used to calculate it.

This allows a user to reproduce a previous sailing plan and understand why a subsequent plan changed.

## **8. GPX and PDF output design**

### **8.1 GPX export**

The GPX file should contain:

- Race name.
- Waypoint identifiers.
- Latitude and longitude.
- Ordered route sequence.
- Waypoint descriptions.
- Start, finish and mark identification.

Example:

```
<rte>
  <name>J120 Race Plan</name>
  <rtept lat="48.4500" lon="-123.0500">
    <name>START</name>
  </rtept>
  <rtept lat="48.4700" lon="-123.0200">
    <name>MARK_01</name>
  </rtept>
  <rtept lat="48.4900" lon="-123.0100">
    <name>FINISH</name>
  </rtept>
</rte>
```

The actual output will use the GPX 1.1 schema.&#x20;

[image](https://www.google.com/s2/favicons?domain=https://gdal.org\&sz=32)

GPS Exchange Format — GDAL documentation+1



I would provide two export options:

1. **Race course GPX:** Official start, marks and finish.
2. **Optimized route GPX:** Calculated route with additional intermediate waypoints.

This distinction is important. The GPS device may need to navigate the official course marks rather than simply follow the optimizer's suggested track.

A future improvement would be to offer device-specific export profiles, since GPS equipment can differ in waypoint naming limits and route capacity.

### **8.2 Printable PDF sailing plan**

I recommend a 3–5 page PDF.

## **Proposed PDF layout**

**PAGE 1 — Race overview**

Cover

# **J/120 — Race Sailing Plan**

Race name · Date · Start time · Boat configuration

[Blake Island Race - Events - Bremerton Yacht Club](https://images.openai.com/static-rsc-4/H--Se9cozDUlaj61WNrUYRSSBKK_KMT9DqttQEm_oahdOC4h_2cdCRoTxI-UvsAvs_kJ8LDzv7tk1AYe9BCL-SsEzVN4QJwvfCjlG-ehHbaxmeWJqqstN8LepyrtkdzWeK1VUwpWN6CU-hf1-Q1tWGPTP7RL_7Izqfy0lmUfQM4?purpose=inline)

[bremertonyc.clubexpress.com](https://bremertonyc.clubexpress.com/content.aspx?club_id=725463\&item_id=2549919\&page_id=4091\&utm_source=chatgpt.com)

Predicted wind

**8–15 knots**

Estimated duration

**4h 20m**

**PAGE 2 — Weather conditions**

- Wind speed and direction by hour.
- Current direction and speed.
- Wave height and period.
- Weather model and forecast timestamps.
- Relevant changes during the race.

**PAGE 3 — Route and waypoints**

- Full-size race map.
- Official course marks.
- Optimized route.
- GPS waypoint coordinates.
- Rounding instructions.

**PAGE 4 — Sail plan**

- Segment-by-segment sail selection.
- Expected wind conditions.
- Expected boat speed.
- Estimated arrival time at each mark.
- Recommended sail changes.

**PAGE 5 — Reference and assumptions**

- Boat specifications and polar source.
- Weather data sources.
- Race document versions.
- Routing assumptions and limitations.

Illustrative document structure, not actual race data.

One particularly useful feature would be a compact, single-page cockpit reference sheet containing just the waypoint sequence and sail-change instructions.

## **9. Deployment and hosting**

For this size of application, I would avoid introducing unnecessary cloud infrastructure.

Three practical choices:

| Deployment              | Advantages                                     | Considerations                          |
| ----------------------- | ---------------------------------------------- | --------------------------------------- |
| Local Docker deployment | No recurring hosting fee; complete control     | Access and availability depend on host  |
| Free-tier cloud hosting | Easy access for crew                           | Quotas, storage and service limitations |
| Small VPS               | Predictable availability and simple deployment | Modest recurring cost                   |

**My recommendation:** Start with Docker Compose and a single small Linux VPS, or run locally during initial development.

Suggested containers:

- Frontend.
- FastAPI backend.
- PostgreSQL/PostGIS.
- Background worker for document and weather processing.
- Persistent document/export storage.

Redis can be added later if background workloads justify it.

For a small user base, there is no initial need for Kubernetes, distributed databases or microservice infrastructure.

### **Indicative software and infrastructure costs**

Planning estimates, not vendor quotations.

| Component            | Initial cost                           |
| -------------------- | -------------------------------------- |
| React / MapLibre     | Free                                   |
| Python / FastAPI     | Free                                   |
| PostgreSQL / PostGIS | Free                                   |
| PyMuPDF / Tesseract  | Free                                   |
| ReportLab            | Free                                   |
| GPX libraries        | Free                                   |
| NOAA public data     | Generally free                         |
| Open-Meteo           | Free for eligible non-commercial usage |
| Docker               | Free                                   |
| Hosting              | $0–$15/month target                    |
| Domain               | Optional                               |

Open-Meteo explicitly offers free API access for non-commercial use, with attribution requirements. Commercial usage requires an appropriate agreement.&#x20;

[image](https://www.google.com/s2/favicons?domain=https://github.com\&sz=32)

GitHub+1



The biggest potential cost risks are not the core software. They are:

- Weather data licensing if the application becomes commercial.
- Third-party search services for boat specification discovery.
- AI document extraction if using a paid model API.
- Hosting and storage if retaining large weather datasets.

For initial development, I would avoid paid APIs wherever a suitable public source exists.

## **10. Development roadmap**

I recommend developing this in six stages, delivering useful functionality at every stage rather than attempting to build the entire application at once.

1. **Stage 1 — Application foundation**

   First milestone
   - React frontend and FastAPI backend.
   - PostgreSQL/PostGIS database.
   - Docker deployment.
   - User accounts and race projects.
   - Boat model and sail inventory entry.

   Deliverable: Working application with saved boat and race projects.
2. **Stage 2 — Race document discovery**
   - Regatta Network URL processing.
   - Automatic NOR/SI discovery.
   - PDF downloading and extraction.
   - Amendment identification.
   - Course and mark extraction.
   - Interactive course verification.

   Deliverable: Race course displayed on a map.
3. **Stage 3 — Boat performance and weather**
   - Automatic boat specification research.
   - Polar discovery and CSV/Excel import.
   - Sail inventory management.
   - NOAA and Open-Meteo integration.
   - Historical, current and forecast data handling.

   Deliverable: Boat performance and environmental dataset for a race.
4. **Stage 4 — Sailing optimization**

   Core product milestone
   - Polar interpolation.
   - Predicted boat speed.
   - Current-adjusted ground speed.
   - Sail selection.
   - Isochrone-based route optimization.
   - Alternative route comparison.

   Deliverable: Optimized sailing plan.
5. **Stage 5 — Export and reporting**
   - Interactive route map.
   - GPX generation.
   - PDF sailing plan.
   - Weather and performance assumptions.
   - Printable cockpit reference sheet.

   Deliverable: Complete race preparation package.
6. **Stage 6 — Advanced optimization**
   - Laylines.
   - VMG optimization.
   - Tactical tacking and gybing.
   - Wind-shift analysis.
   - Historical performance calibration.
   - Improved wave-performance modelling.

   Deliverable: Advanced sailing strategy engine.

I would aim to complete the first usable end-to-end version through Stage 5 before investing in Stage 6.

## **11. Key risks and design considerations**

There are several areas I would explicitly address before implementation.

| Risk                                 | Proposed mitigation                                                         |
| ------------------------------------ | --------------------------------------------------------------------------- |
| NOR/SI documents are inconsistent    | Retain original documents and require course verification                   |
| Race marks lack coordinates          | Cross-reference official charts and mark databases; allow manual correction |
| Boat specifications cannot be found  | Show missing fields and request user input                                  |
| Sailing polars unavailable           | Allow polar import; clearly identify estimates                              |
| Forecasts are inaccurate             | Retain forecast timestamps and compare with historical observations         |
| Current data resolution insufficient | Prefer SSCOFS for regional routing                                          |
| GPS cannot accept generated route    | Provide GPX validation and device-specific export options                   |
| Incorrect sail recommendations       | Expose assumptions and permit manual adjustments                            |

**One particularly important safety consideration:** This is a race-planning application, not a certified navigation system. The GPX route must be checked against official nautical charts, navigational restrictions and the actual Sailing Instructions. The optimizer must never be presented as guaranteeing a safe passage.

## **12. Initial functional requirements**

I would use the following as the initial product requirements.

| ID   | Requirement                                | Priority |
| ---- | ------------------------------------------ | -------- |
| FR01 | Accept boat manufacturer/model             | Must     |
| FR02 | Automatically discover boat specifications | Must     |
| FR03 | Allow sail inventory configuration         | Must     |
| FR04 | Discover sailing polars                    | Should   |
| FR05 | Import sailing polars                      | Must     |
| FR06 | Accept Regatta Network event URL           | Must     |
| FR07 | Automatically discover NOR/SI              | Must     |
| FR08 | Extract race course and marks              | Must     |
| FR09 | Support document URL/upload fallback       | Must     |
| FR10 | Accept past, present and future race dates | Must     |
| FR11 | Retrieve wind/current/wave information     | Must     |
| FR12 | Calculate expected boat performance        | Must     |
| FR13 | Recommend sail selection                   | Must     |
| FR14 | Optimize route using boat polars           | Must     |
| FR15 | Display route and waypoints on map         | Must     |
| FR16 | Export GPX                                 | Must     |
| FR17 | Generate printable PDF sailing plan        | Must     |
| FR18 | Support multiple alternative routes        | Should   |
| FR19 | Provide advanced tactical routing          | Future   |
| FR20 | Compare actual and predicted performance   | Future   |

### **Two additional requirements I recommend**

**A. Race start time**

Although the user provides a race date, the routing engine needs the actual start time to retrieve the correct forecast conditions. This should be extracted from the SI or event schedule and confirmed by the user.

<!-- I agree that the system should extract start time from si/nor - note, the start time may also depend on boat model or rating -->

**B. Weather confidence**

Every route should include an indication of the underlying data quality, including forecast age, model resolution, source and uncertainty. A route calculated from a reliable short-term forecast should be distinguished from one calculated using long-range climatology.

## **13. Consolidated discovery questions and answers**

This captures the five discovery questions and the decisions reached during our discussion.

**Question 1 — Geographic coverage**

Answered

Pacific Northwest:

- Puget Sound
- Strait of Juan de Fuca
- San Juan Islands

**Question 2 — Routing sophistication**

Answered

Option 2 initially: performance optimization using sailing polars, wind, current and waves.

Architecture must support Option 3 later: tactical routing, laylines, VMG, tacking and wind shifts.

**Question 3 — Race information**

Answered

Automatic-first document discovery:

1. Discover NOR/SI through the event URL.
2. Accept direct document URLs as fallback.
3. Accept document uploads as the last resort.

Identify amendments and require verification of extracted course information.

**Question 4 — Boat information**

Revised

No pre-built boat database required.

User provides boat model and sail inventory. Application researches specifications and available sailing polars. User can correct specifications and import missing polar information.

**Question 5 — Application usage**

Answered

Pre-race planning only.

No onboard application usage planned. Primary outputs are GPX files for GPS navigation systems and printable PDF sailing plans aligned with waypoints.

Offline application functionality is not required.

## **14. My final architectural recommendation**

I would build this using:

# **Recommended technology choices**

Frontend

**React + TypeScript**

Maps

**MapLibre**

Backend

**Python + FastAPI**

Database

**PostgreSQL + PostGIS**

Race documents

**Playwright + PyMuPDF**

Marine weather

**NOAA + Open-Meteo**

Routing

**Python + polar/isochrone engine**

GPX

**gpxpy / GDAL**

PDF

**ReportLab**

Deployment

**Docker Compose**

**Architecture philosophy**

Start simple, keep the sailing performance engine independent, retain provenance for every important data input, and make all generated routes reproducible.

### **15. Suggested next step**

Before writing code, I recommend turning this architecture into a more detailed technical design package consisting of:

1. **System Requirements Specification (SRS)** — detailed functional and non-functional requirements.
2. **Database schema** — PostgreSQL/PostGIS tables, relationships and data types.
3. **API specification** — FastAPI endpoints and JSON request/response structures.
4. **Data source specification** — NOAA, Open-Meteo, Regatta Network and boat research integration details.
5. **Routing algorithm specification** — polar calculations, sail selection and isochrone optimization.
6. **UI wireframes** — race setup, boat setup, document verification, weather, route map and PDF/GPX export.
7. **Implementation backlog** — prioritized development tasks suitable for Cursor or Antigravity.

I would make the routing engine and the data acquisition layer the two most carefully specified components before beginning implementation. Those are the areas where architectural decisions will have the greatest impact on the quality of the final application.