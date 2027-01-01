# The data model and the screens

What the API stores, and which screen reads or changes it. The diagrams are a map for screen
reviews and design notes, not a second schema: `apps/api/app/models.py` is the source. Checked
2026-12-28 against `develop` at `6293441`.

## Screens and the data they use

An arrow means the screen shows or changes that data. The data boxes are aggregates, not tables:
the table view is the second diagram below.

```mermaid
graph LR
    subgraph Screens
        S1["Plan Setup"]
        S2["Plan Results<br/>schedule, exports, saved plans"]
        S3["Map"]
        S4["Route check"]
        S5["Print"]
        S6["Feedback"]
        S7["Settings"]
    end

    subgraph Data
        RA["Race<br/>event and its legs"]
        CO["Course<br/>ordered marks"]
        BO["Boat<br/>hull, polar table, sails"]
        CN["Conditions<br/>wind, current, waves, tide, model"]
        CH["Chart data<br/>land mask, depth, chart files"]
        PL["Place library<br/>no screen reads or writes it today"]
        SP["Saved plan<br/>schedule, track, inputs"]
    end

    subgraph Outside["Outside the database"]
        FR["Feedback report"]
        LS["Local settings<br/>units, bearings, picks, dismissals"]
        CT["Chart tile services<br/>NOAA WMS, CHS tiles, Seamap,<br/>Esri and Google satellite,<br/>CHS NONNA depth, OpenSeaMap<br/>not stored"]
        GE["Place lookup<br/>OpenStreetMap Nominatim<br/>not stored"]
    end

    S1 --> RA
    S1 --> CO
    S1 --> BO
    S1 --> CN
    S1 --> CH
    S2 --> SP
    S2 --> BO
    S2 --> CO
    S2 --> CN
    S3 --> CO
    S3 --> CN
    S3 --> SP
    S3 -.->|browser only| LS
    S3 -.->|tiles| CT
    S3 -.->|search| GE
    S4 --> CO
    S4 --> CH
    S5 --> SP
    S6 -.->|report only| FR
    S7 -.->|browser only| LS
```

What each aggregate holds:

- **Race** — the event (name, date, time zone) and its legs; the leg holds the start date and
  time.
- **Course** — the leg's course and its ordered marks, with role (`round`, `start`, `finish`,
  `log`), rounding and provenance (SCRUM-1420). Only a `round` mark carries a rounding side.
- **Boat** — the boat profile (name, version, boat-type link, four tuning values), the linked
  boat type (name and dimensions), the type's one polar table, and the boat's sail inventory
  (SCRUM-1206). Dimensions live on the boat type only; a boat links to it by `boat_type_id`. The
  four tuning values are `adjustment_factor` (polar speed multiplier, default 1.00),
  `change_margin` (default 0.02), `sail_change_penalty_seconds` (default 90) and
  `tack_gybe_penalty_seconds` (default 15). A plan or route request may override any of them; the
  saved plan pins the effective values and its `planning_model_version` in `inputs`, and an older
  plan reads as version 1 with adjustment 1.00 and penalties 0/0 and is never rewritten. Version 3
  (SCRUM-1420) adds mark roles, the waypoints and the baseline and alternate depth plans.
- **Conditions** — the forecast model and the wind, current, wave and tide readings. Wind,
  current and waves come from the forecast models at the start and along the route; tide is the
  water height at a named NOAA CO-OPS station and its datum. They are fetched per request through
  `GET /api/v1/conditions` and not stored as tables. The Map reads wind, current, waves and tide
  live for the place on screen and the hour shown, as the nearest sample with no interpolation,
  and keeps none of it. A saved plan keeps the vectors it used. Tide and waves are shown only and
  never used to plan.
- **Chart data** — the files under `apps/api/app/data`: `land_mask_1km.bin.z` (the GLOBE land
  mask), `depth_1km.bin.z` (the depth grid with its three recorded boxes) and the recordings under
  `depth/` (NOAA ENC `DEPARE` depth areas), `chart/` (recorded OpenStreetMap shoreline and NOAA ENC
  chart polygons), and `currents/stations.json` (the CO-OPS current-prediction stations). The
  router, the route check and Plan Setup's depth notice read them. A box recorded from the page
  goes to `DEPTH_OVERLAY_DIR` and is merged on read. The Map draws live tile services instead; its
  Depth overlay is CHS NONNA, not the recorded depth grid the draft check uses.
- **Place library** — places a mark can be captured from, with the crew's own positions, stored
  through `GET/POST /api/v1/places`. No screen reads or writes it today: the SI/NOR intake panel was
  removed by SCRUM-1344, and the Map's mark modal has no capture control. Its tables stay in the
  model, with no screen arrow.
- **Saved plan** — the results (the schedule: per-leg wind, current, boat and ground speed, sail,
  times, warnings, sail changes, routed track points, gaps and totals; the planner's waypoints; and
  the baseline and alternate depth plans) plus the frozen inputs (boat, hull, draft, class table,
  sails on board, crew times, polar table, course, start, conditions, source, margin, step and hard
  waypoints; the boat performance values and crew times were added by SCRUM-1484). A saved plan
  made before SCRUM-1465 may keep a stored route flag; the request ignores it. Tacks and gybes are not stored
  as events: the plan works at leg level.

The screens:

- **Plan Setup** shows and changes the race and its leg, the course, the boat and the conditions
  it plans with. It creates the race, sets the leg's start, selects or imports a course, and does
  not save a plan: the plan it asks for is shown in Plan Results, and saved there. It reads the
  recorded chart data for the depth notice under the readiness bar.
- **Plan Results** shows the plan and the inputs it was made with (boat and hull, the hull's draft
  and class table, the sails on board, polar table with confidence and source, course with kind,
  version and mark count, start date and time with the time zone, weather model, sail-change
  margin, crew sail-change time, tack/gybe time and conditions source; SCRUM-1262, SCRUM-1484; the
  route flag is removed by SCRUM-1465),
  saves it as a saved plan, lists, opens, renames and deletes the leg's saved plans, and starts
  the exports and the print. A fresh plan reads the request it posted and the picks that made it;
  an opened saved plan reads its frozen inputs only. The opened Show inputs block has a Copy plan
  inputs button at its bottom that copies the heading and rows as plain text (SCRUM-1516).
- **Map** draws the chart base from the tile services (NOAA WMS, CHS tiles through the API proxy,
  Open Waters Seamap style, Esri and Google satellite; Google through the session route), with the
  Seamarks and Depth (CHS NONNA) overlays. It draws the live chart conditions readout and the
  weather overlay pick; the pick is kept in the browser and does not change the chart yet (SCRUM-1269).
  It draws the course and its marks as page state, which become a stored course when Check or
  Plan stores them; the plan on screen (a fresh or an opened saved plan: marks from
  `saved.inputs`, routed track, leg-state lines, weather glyphs, sail-change chips, boat cursor and
  timeline); the route-check findings and markers; and the searched place pill, which a clear
  control removes. A searched place comes from place lookup and is not stored.
- **Route check** lists its findings from the course and the chart data. **Check** stores the drawn
  marks as a course through `POST /api/v1/legs/{id}/courses` when no stored course is chosen, then
  posts `POST /api/v1/legs/{id}/validation`. Chart edits are page state until Check
  or Plan stores them.
- **Print** reads a saved plan and captures the live chart canvas into the printed picture. It
  writes nothing.
- **Feedback** sends a report (text, screenshot, build and window lines) to the feedback tool. It
  reads no race or boat data. When a plan is on screen, its version copy block and the report
  carry the full plan inputs text from the Show inputs block, silently with the comment
  (SCRUM-1516).
- **Settings** keeps the crew's display preferences (units, bearings) in the browser, not in the
  database. The bearings choice changes how a direction reads on the chart readout and in the
  schedule, on screen and on paper; it changes no stored or computed value (SCRUM-1272).
- **Local settings** holds what the browser keeps beside those: on the Map, the weather overlay, the Depth and Seamark layer choices (both on by default) and the Weather glyphs tick (SCRUM-1457),
  pick (Wind, Current or Waves; it does not change the chart yet) and the crew-location banner
  dismissal; in Settings, units and bearings.

The routing API also stores a Run, a routed plan pinned to one leg. No screen lists runs today.

## The data model

```mermaid
erDiagram
    EVENT {
        string name
        date starts_on
        string time_zone
    }
    LEG {
        int number
        string name
        datetime starts_at
    }
    COURSE {
        string kind
        int version
        datetime updated_at
    }
    MARK {
        string name
        float latitude
        float longitude
        string rounding
        string role
        int position
    }
    MARK_SOURCE {
        string quote
    }
    PLACE {
        string venue
        string name
        string code
        string kind
        float latitude
        float longitude
    }
    MARK_PLACE {
        bool override
    }
    COURSE_UNPLACEABLE {
        string name
        string reason
    }
    COURSE_INTAKE {
        string course_ref
        json document
    }
    BOAT_TYPE {
        string name
        float loa_m
        float beam_m
        float draft_m
        string source
    }
    POLAR_SET {
        string name
        string source
        string confidence
        int version
    }
    POLAR_POINT {
        float twa_deg
        float tws_knots
        float speed_knots
    }
    BOAT_PROFILE {
        string name
        string type
        float loa_m
        float beam_m
        float draft_m
        int version
    }
    SAIL {
        string name
        int position
    }
    RUN {
        string name
        json pins
    }
    SAVED_PLAN {
        string name
        json plan
        json inputs
    }

    EVENT ||--|{ LEG : "has"
    LEG ||--|{ COURSE : "has"
    COURSE ||--|{ MARK : "orders"
    MARK ||--o| MARK_SOURCE : "read from"
    MARK ||--o| MARK_PLACE : "placed from"
    PLACE ||--o{ MARK_PLACE : "reused as"
    COURSE ||--o{ COURSE_UNPLACEABLE : "declares"
    COURSE ||--o{ COURSE_INTAKE : "imported as"
    BOAT_TYPE ||--|| POLAR_SET : "holds one table"
    POLAR_SET ||--|{ POLAR_POINT : "cells"
    BOAT_TYPE ||..o{ BOAT_PROFILE : "named by type"
    BOAT_PROFILE ||--|{ SAIL : "lists"
    LEG ||--o{ RUN : "has"
    LEG ||--o{ SAVED_PLAN : "has"
```

- **The spine is Event → Leg → Course → Mark.** A leg has courses (every stored course is a
  user course; there is no official/verified kind), runs and saved plans. A saved plan or a run freezes the inputs it was computed
  from, so a later edit to a boat, a polar table or a course never rewrites it.
- **One polar table per hull.** A hull (`BoatType`) holds the table, and every boat of that hull
  reads it. A table uploaded from a boat that differs from its hull's makes the boat its own hull,
  named `<Type> (boat name)` (SCRUM-973). A second upload on the same hull replaces the table and
  raises its `version`. The database and the API still carry the relationship as a list, left
  from the earlier multi-table design (SCRUM-674); the write path keeps one. A hull can also take
  an existing polar table by id when it is created or edited, moving the table from its old hull,
  and a table's speeds can be replaced by id (SCRUM-1363).
- **A boat names its hull by `type`**, a string matched to `BoatType.name`; it is not a foreign
  key. The sails are each boat's own.
- **A Mark keeps its provenance.** `MarkSource` holds quoted mark text, `MarkNote` the
  crew's own words about the mark (SCRUM-758: a GPX comment, "leave to port", "tide rips here";
  trimmed, 480 characters at most, and part of `MarkIn`/`MarkOut`), `MarkPlace` the
  library place it was captured from and whether this race overrides it, `CourseUnplaceable` a
  named mark that could not be placed, and `CourseIntake` the imported document. `MarkNote` and
  `MarkSource` are separate one-to-one tables beside `marks`, because a shipped table is never
  altered. A note steers nothing by itself: the rounding side a note names is the mark's own
  `rounding` field. The note travels with a stored course (`toMarks`), comes back when the course
  is chosen from the list, is replaced when a GPX file is imported over the chart, and is frozen in
  a saved plan's `inputs.marks`. It shows in the **Available courses** row and in the printed plan's
  marks table.
- **A SavedPlan holds JSON, not columns.** `plan` is the schedule the plan screen shows: per
  leg the bearing, distance, wind at departure and arrival, current, boat and ground speed, sail
  and any sail change (place and time after the start), start and arrival times, warnings, state,
  the routed track points; the plan's totals, warnings and gaps; the planner's waypoints (with
  kinds and the user-moved flag); and the baseline and alternate depth plans. `inputs` is the
  boat, polar set and course snapshot, the start, the conditions vectors and their source, the
  margin, the step, whether the leg was routed, and the request that produced it (hard waypoints
  included). A Run holds `pins` in the same way, and a route run's `pins.route` carries the same
  waypoints and depth plans. No tack or gybe events are stored: a leg that needs a tack is only a
  warning.
- **Weather is not stored as a table.** Wind, current, wave and tide readings are fetched per
  request; only a saved plan's `inputs` keeps the vectors it used. Land, depth and chart data are
  files under `apps/api/app/data`.

## Keeping this page current

- Change the page in the same pull request that changes `models.py` or what a screen reads or
  writes, and move the checked date and commit.
- Use it at the "before code" checkpoint for a screen change, beside the layout record in
  [route-planner-layout.md](route-planner-layout.md).
- The diagram shows what exists today. Data a screen needs that the model does not hold yet is a
  finding of the screen review: it goes into the change ticket, and the model, this page and the
  diagram change in the same pull request.
- The diagrams are Mermaid text; there is no picture to retake.
