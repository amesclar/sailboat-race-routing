# The data model and the screens

What the API stores, and which screen reads or changes it. The diagrams are a map for screen
reviews and design notes, not a second schema: `apps/api/app/models.py` is the source. Checked
2026-12-20 against `develop` at `c0f6cdd`.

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
        CN["Conditions<br/>wind, current, waves, model"]
        CH["Chart data<br/>land and depth"]
        PL["Place library"]
        SP["Saved plan<br/>schedule, track, inputs"]
    end

    subgraph Outside["Outside the database"]
        FR["Feedback report"]
        LS["Local settings"]
    end

    S1 --> RA
    S1 --> CO
    S1 --> BO
    S1 --> CN
    S2 --> SP
    S2 --> BO
    S2 --> CO
    S2 --> CN
    S3 --> CO
    S3 --> CN
    S3 --> SP
    S3 --> PL
    S3 --> CH
    S4 --> CO
    S4 --> CH
    S5 --> SP
    S5 --> CH
    S6 -.->|report only| FR
    S7 -.->|browser only| LS
```

What each aggregate holds:

- **Race** — the event (name, date, time zone) and its legs; the leg holds the start date and
  time.
- **Course** — the leg's course and its ordered marks, with rounding and provenance.
- **Boat** — the boat profile (name, dimensions, version), the hull's one polar table, and the
  boat's sail inventory. Crew performance and polar adjustments are not stored today: the
  sail-change margin is a planning control, not boat data.
- **Conditions** — the forecast model and the wind, current and wave readings at the start and
  along the route. They are fetched per request and not stored as tables; a saved plan keeps the
  vectors it used.
- **Chart data** — the land and depth files under `apps/api/app/data`.
- **Place library** — places a mark can be captured from, with the crew's own positions.
- **Saved plan** — the results (the schedule: per-leg wind, current, boat and ground speed, sail,
  times, warnings, sail changes, routed track points, gaps and totals) plus the frozen inputs
  (boat, polar table, course, start, conditions, source, margin, step and route flag). Tacks and
  gybes are not stored: the plan works at leg level.

The screens:

- **Plan Setup** shows and changes the race and its leg, the course, the boat and the conditions
  it plans with. It creates the race, sets the leg's start, selects or imports a course, and does
  not save a plan: the plan it asks for is shown in Plan Results, and saved there.
- **Plan Results** shows the plan and the inputs frozen with it (boat, course, start date and
  time, weather model and conditions), saves it as a saved plan, lists, opens, renames and
  deletes the leg's saved plans, and starts the exports and the print.
- **Map** draws the chart (land and depth), the course and its marks, a saved plan's track, the
  conditions and the place library. Marks drawn or moved on the chart become a stored course
  through Plan Setup or the route check; a captured place is stored in the place library.
- **Route check** lists its findings from the course and the chart data. It writes no data.
- **Print** reads a saved plan and the chart. It writes nothing.
- **Feedback** sends a report (text, screenshot, build and window lines) to the feedback tool. It
  reads no race or boat data.
- **Settings** keeps the crew's display preferences (units, bearings) in the browser, not in the
  database. The bearings choice changes how a direction reads on the chart readout and in the
  schedule, on screen and on paper; it changes no stored or computed value (SCRUM-1272).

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

- **The spine is Event → Leg → Course → Mark.** A leg has courses (the published and the
  verified copy), runs and saved plans. A saved plan or a run freezes the inputs it was computed
  from, so a later edit to a boat, a polar table or a course never rewrites it.
- **One polar table per hull.** A hull (`BoatType`) holds the table, and every boat of that hull
  reads it. A table uploaded from a boat that differs from its hull's makes the boat its own hull,
  named `<Type> (boat name)` (SCRUM-973). A second upload on the same hull replaces the table and
  raises its `version`. The database and the API still carry the relationship as a list, left
  from the earlier multi-table design (SCRUM-674); the write path keeps one.
- **A boat names its hull by `type`**, a string matched to `BoatType.name`; it is not a foreign
  key. The sails are each boat's own.
- **A Mark keeps its provenance.** `MarkSource` holds the quoted SI or NOR text, `MarkPlace` the
  library place it was captured from and whether this race overrides it, `CourseUnplaceable` a
  named mark that could not be placed, and `CourseIntake` the imported document.
- **A SavedPlan holds JSON, not columns.** `plan` is the schedule the plan screen shows: per
  leg the bearing, distance, wind at departure and arrival, current, boat and ground speed, sail
  and any sail change (place and time after the start), start and arrival times, warnings, state,
  the routed track points; and the plan's totals, warnings and gaps. `inputs` is the boat, polar
  set and course snapshot, the start, the conditions vectors and their source, the margin, the
  step, whether the leg was routed, and the request that produced it. A Run holds `pins` in the
  same way. No tack or gybe events are stored: a leg that needs a tack is only a warning.
- **Weather is not stored as a table.** Wind, current and wave readings are fetched per request;
  only a saved plan's `inputs` keeps the vectors it used. Land, depth and chart data are files
  under `apps/api/app/data`.

## Keeping this page current

- Change the page in the same pull request that changes `models.py` or what a screen reads or
  writes, and move the checked date and commit.
- Use it at the "before code" checkpoint for a screen change, beside the layout record in
  [route-planner-layout.md](route-planner-layout.md).
- The diagram shows what exists today. Data a screen needs that the model does not hold yet is a
  finding of the screen review: it goes into the change ticket, and the model, this page and the
  diagram change in the same pull request.
- The diagrams are Mermaid text; there is no picture to retake.
