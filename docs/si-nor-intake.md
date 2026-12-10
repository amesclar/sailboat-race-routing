# SI and NOR intake: the questions to ask and the file to expect

A crew member should be able to hand a Notice of Race and a set of Sailing Instructions to any AI
chat, paste one prompt, and get back a JSON file the planner imports without hand editing. This page
is that contract: the prompt, the ten questions behind it, the object to expect, and the rules the
planner applies before it will route from one.

The import contract is implemented by `apps/api/app/intake.py` and the two courses routes in
`apps/api/app/api.py`.

It is the operator-facing companion to the "SI and NOR extraction: questions and import format"
section of the Claude v0 architecture document, which is attached to epic
[SCRUM-695](https://nehes.atlassian.net/browse/SCRUM-695) with the other architecture documents.
The schema is the same one; this page adds what the earlier section assumed — what each answer has
to look like to be usable, and what to ask the chat when it is not.

Tracked by SCRUM-610; the import and confirmation gate are SCRUM-640, the verification workspace
is SCRUM-641 (split from SCRUM-604).

## Why the questions exist

Race documents are prose written for people, and the parts that matter to a router are scattered
through them: a mark is named in the course description, its position is in a coordinate table three
pages later, and the side to leave it on is in a sentence that starts "All marks shall be left…".
Asking a fixed list of questions gives three things a free-form summary does not:

1. **A fixed shape.** Every race produces the same object, so the importer, the validation and the
   fixtures are written once.
2. **A place for "the documents do not say".** Silence is recorded as `null` plus a question number
   under `unanswered`, never filled in with a plausible guess.
3. **A source quote per field.** Every extracted value names the document and section it came from,
   so the crew can check the reading against the page rather than trusting the model.

## Two paths, one contract

| Path | Who reads the documents | When it is used |
| --- | --- | --- |
| Chat paste-in | The crew's own AI chat, by hand | Always available. The first path to exist, the fallback for a scan, and the fallback when the API cap is reached |
| App API call | The planner, one call per race | Shipped with SCRUM-611: the PDFs go to `/api/v1/documents/extract` when the server has a key, against the monthly token cap |

Both must emit the same object. Nothing downstream knows which path produced it.

## The prompt

Paste this unchanged, with the NOR and SI attached. Do not add local instructions to it: a prompt
that varies between crews produces objects that fail in different ways.

```text
You are extracting race course data from a Notice of Race (NOR) and Sailing Instructions (SI) for a
sailboat race, for a route planner that cannot read prose.

Rules for your answer:
- Use only the attached documents. Do not use general knowledge of the venue or the race.
- Answer all ten questions. If a document does not say, use null and add that question number to
  "unanswered". Never guess a coordinate, a rounding side or a time.
- For every answer, name the document and the section it came from in "source".
- Copy coordinates exactly as printed into "coordinate_as_written", and also give decimal degrees in
  WGS84. If the printed value is degrees and decimal minutes, convert it and keep the original
  string. Latitude is negative south of the equator, longitude negative west of Greenwich.
- Give times as 24-hour local time with the event's time zone named separately.
- If the documents describe more than one course, return every course and say which divisions sail
  which one. Do not merge them.
- Return one JSON object only. No prose before or after it, no Markdown code fence, no comments.

The ten questions:
1. Event: name, organizing club, venue, race date or dates, and time zone.
2. Divisions: which classes, rating systems (ORC, PHRF, one design) or fleets race, and the warning
   or start time of each.
3. Starting line: location, the marks or boats at each end, and the start procedure.
4. Course: the ordered list of marks for each course, with each mark's name, position and rounding
   side (leave to port or starboard). Say whether the course is fixed or chosen by signal on the
   day, and which divisions sail which course.
5. Finish line: location and the marks or boats at each end.
6. Changes: shortened-course rules, alternate courses and how a change is signalled.
7. Restricted areas: prohibited zones, traffic separation schemes, shoals, obstructions and any area
   the fleet must avoid, with a boundary where one is given.
8. Time limits: finish deadline, mark-rounding time limits and the scoring method.
9. Rules that affect routing: engine use, tide or current gates, mandatory waypoints and anything
   that limits where boats may sail.
10. Conflicts: amendments, addenda, and any place where the NOR and SI disagree, with which takes
    precedence.

Return exactly this object, with every key present:

{
  "schema_version": "1.0",
  "event": { "name": "", "organizer": "", "venue": "", "dates": ["YYYY-MM-DD"], "time_zone": "" },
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

## The ten questions

| # | Question | A usable answer looks like | If the documents are silent |
| --- | --- | --- | --- |
| 1 | Event | A name, a club, a venue by name, ISO dates, an IANA time zone (`America/Los_Angeles`) | Never silent; if the date is genuinely absent, the crew supplies it before a run |
| 2 | Divisions | One entry per start, each with its rating system and its warning time | `[]` plus question 2 under `unanswered` — the crew then enters one start by hand |
| 3 | Starting line | Both ends, by name, with a position for each | An empty `ends` list is a valid answer; the crew places the line on the map |
| 4 | Course | Ordered legs, each with a mark name, a position and `port`, `starboard` or `none` | `selected_by: "signal"` and an empty `legs` list — the course is a race-day decision, not a planning input |
| 5 | Finish line | Both ends, by name, with a position for each | Any two identifiable features: a buoy, a breakwater, a committee boat name |
| 6 | Changes | The rule as quoted, with the section it came from | `[]`; the plan is built on the published course |
| 7 | Restricted areas | A named area with a type, and a polygon only when the document gives a boundary | A `caution` entry with a description and no polygon is a better answer than an invented ring |
| 8 | Time limits | The finish deadline as local time, plus any mark deadlines in `other` | `null`; the run still plans, the deadline is simply not checked |
| 9 | Routing rules | One sentence per rule, quoted | `[]` |
| 10 | Conflicts | The topic, both readings, and which document wins | `[]`; a conflict the extractor did not find is not the same as no conflict |

The order is deliberate: 1–5 are what the map needs, 6–10 are what the crew argues about. A reply
that answers 1–5 and honestly returns `[]` and `null` for the rest is more useful than a confident
reply that fills all ten.

## Field rules

| Field | Type | Rule |
| --- | --- | --- |
| `schema_version` | string | `"1.0"`. The importer refuses an unknown version rather than guessing |
| `event` | object | `name` and `organizer` as printed; `venue` as a place name, never as coordinates; `dates` and `time_zone` follow the two rows below |
| `event.dates` | array of `YYYY-MM-DD` | A two-day race has two entries, in order. A multi-day series is out of scope for v1 |
| `event.time_zone` | IANA name | Never an offset. An offset cannot follow a daylight-saving change, and a race weekend can straddle one |
| `divisions[].rating_system` | enum | `ORC`, `PHRF`, `OneDesign`, `Other`. The value is recorded; v1 routes one start |
| `divisions[].start_time_local` | `HH:MM` | Warning or start time, whichever the document gives, said plainly in `course_id`'s division note if the two differ |
| `lat`, `lon` | number or null | Decimal degrees, WGS84, at least five decimals. `lat` is −90..90, `lon` is −180..180. A swapped pair is the most common extraction error and the first check catches it |
| `coordinate_as_written` | string | The document's own text, unchanged, including `°` and `′`. It is the evidence for the number beside it |
| `courses[].selected_by` | enum | `fixed` when the SI names the course, `signal` when it is displayed on the day, `other` with an explanation |
| `legs[].order` | integer | Contiguous from 1, per course. The planner renumbers on import if it is not |
| `legs[].rounding` | enum or null | `port` or `starboard` for a mark, `none` for a gate passed through, `null` when the document does not say. `null` is displayed as unconfirmed and must be resolved before routing |
| `restricted_areas` | array | Each entry carries a `type` from the enum; `polygon` may be empty when the document describes an area but draws no boundary |
| `restricted_areas[].polygon` | array of `[lon, lat]` | Longitude first, at least three vertices, closed implicitly. Only when the document draws a boundary |
| `start_line` | object | `description`, both `ends` in the same shape as a mark position but with no rounding, and one `source`. An empty `ends` list is a valid answer and means the crew places the line on the map |
| `finish_line` | object | Same shape as `start_line`; rounding never applies to a finish mark |
| `time_limits` | object | `finish_deadline_local` as `HH:MM` or null; anything that does not fit goes in `other`, quoted rather than paraphrased |
| `routing_rules` | array | One rule per entry, quoted from the document, because a paraphrase loses the exception |
| `conflicts` | array | `topic`, a `detail` naming both readings, and a `source` naming both documents |
| `unanswered` | array of integers | The question numbers that produced a `null` or an `[]`. An empty array is a claim that the documents answer everything, so it is worth checking |

Only one division's start is routed in v1. The object keeps every division so the model does not
have to change when a second start matters, but the crew confirms exactly one, and the run records
which one.

## A worked example

Illustrative only: the shape of a two-day island race, with approximate positions for the map and
made-up rounding sides. It is not the official course of any race and must not be used as a fixture.

```json
{
  "schema_version": "1.0",
  "event": {
    "name": "Example Island Race",
    "organizer": "Example Yacht Club",
    "venue": "San Juan Islands, Washington",
    "dates": ["2026-11-07", "2026-11-08"],
    "time_zone": "America/Los_Angeles"
  },
  "divisions": [
    { "name": "Division 1", "rating_system": "PHRF", "start_time_local": "09:07", "course_id": "sat-north" },
    { "name": "ORC A", "rating_system": "ORC", "start_time_local": "09:26", "course_id": "sat-north" }
  ],
  "start_line": {
    "description": "Between the race committee boat and a nearby buoy",
    "ends": [
      { "name": "Committee boat", "lat": 48.61000, "lon": -123.15000, "coordinate_as_written": "48 36.6 N 123 09.0 W" },
      { "name": "Start buoy", "lat": 48.60833, "lon": -123.14833, "coordinate_as_written": "48 36.5 N 123 08.9 W" }
    ],
    "source": "SI 7.1 Starting Line"
  },
  "courses": [
    {
      "id": "sat-north",
      "description": "North around the island group, then south to the overnight finish",
      "selected_by": "fixed",
      "legs": [
        { "order": 1, "mark": "Turn Point", "lat": 48.68833, "lon": -123.23667, "coordinate_as_written": "48 41.3 N 123 14.2 W", "rounding": "port", "source": "SI 8.2 Course, leg 1" },
        { "order": 2, "mark": "Boundary Pass mark", "lat": 48.70000, "lon": -123.05000, "coordinate_as_written": "48 42.0 N 123 03.0 W", "rounding": "starboard", "source": "SI 8.2 Course, leg 2" }
      ]
    }
  ],
  "finish_line": {
    "description": "Off the harbour entrance",
    "ends": [
      { "name": "Finish buoy", "lat": 48.61000, "lon": -123.10000, "coordinate_as_written": "48 36.6 N 123 06.0 W" }
    ],
    "source": "SI 9.1 Finish"
  },
  "restricted_areas": [
    {
      "name": "Traffic separation scheme",
      "type": "traffic_separation",
      "polygon": [],
      "description": "The northbound and southbound lanes are out of bounds to competing boats.",
      "source": "SI 12.3 Commercial Traffic"
    }
  ],
  "time_limits": {
    "finish_deadline_local": "18:00",
    "other": "No boat may start a new leg after 16:30.",
    "source": "SI 14 Time Limits"
  },
  "routing_rules": [
    { "rule": "Engine may be used only to clear a hazard, and the time must be declared.", "source": "SI 11.2" }
  ],
  "conflicts": [
    { "topic": "Rounding side of Turn Point", "detail": "NOR 6 says port; SI 8.2 says starboard. SI governs under SI 1.3.", "source": "NOR 6 vs SI 8.2" }
  ],
  "unanswered": []
}
```

## What the planner does with it

1. Validates the object against the schema and refuses anything malformed, naming the field that
   failed. An unknown key or `schema_version` is refused, not ignored, and a wrong type is not
   repaired by coercion: `"48.6"` where a number belongs is a refusal, not a `48.6`.
2. Checks every printed coordinate: its range, and its distance from the start line. A point more
   than 120 nm from the first printed point is refused by name, which catches a swapped latitude
   and longitude, a dropped minus sign and the wrong ocean. The window is relative to the start
   line, so no venue table is needed.
3. Keeps each mark's quoted SI/NOR text with the mark (`mark_sources`) and the whole document
   verbatim beside the course (`course_intakes`). A mark the documents do not position is reported
   as unplaced, never guessed; the committed Southern Sound SI prints no coordinates for any of
   its five points, so that is the normal case for this race, not an error.
4. Refuses a duplicate mark name and a `signal` course with no marks, and refuses a division that
   names a course the document does not describe.
5. Imports the chosen course as `official`. `POST /v1/courses/<id>/confirm` turns the crew's
   placed, named and rounded marks into a new `verified` version; a plan or export naming an
   `official` course is refused with 409, so an unconfirmed mark is never a routing input.

The importer is fail-closed: an object it cannot validate produces no course at all, rather than a
partial course the crew might mistake for a complete one.

**On screen.** The workspace is `IntakePanel`: the prompt and the returned JSON are pasted in,
every imported mark is listed beside the quote that named it with an editable name, latitude,
longitude and rounding side, and a mark without a position is labelled "not placed". **Confirm
course** posts the corrected list to `/v1/courses/<id>/confirm`, and a plan may name the course only
after that. The pane repeats the import's own `checks` rather than validating again — the rules
above are enforced by the server.

The pane left the planning modal in SCRUM-892 (the reviewer asked for it, because SI/NOR parsing is
deferred). Its module and tests stay as they were, so the ticket that returns the feature brings back
the render without a rewrite.

### Placing a mark the documents never locate

Most of these documents name a mark and never print a position, so the workspace is also where a
name becomes a coordinate. That is SCRUM-619.

- **The place library.** `POST /v1/places` saves one captured position: a name, a short ASCII code
  (at most eight characters, unique per venue, and the name a GPX waypoint will carry), latitude and
  longitude, the kind of thing it is, the method (`coordinate` or `click`), the zoom it was captured
  at, the precision that implies, who captured it and its aliases. `GET /v1/places` searches the
  library by venue, name, code or alias; `PATCH /v1/places/<id>` corrects one place for every race
  that uses it, and drops it back to `captured` because a correction is a new capture.
- **Two notations, one parser.** A position is typed the way the chart prints it — `47 24.0 N 122
  30.0 W`, with seconds allowed, or `47.4, -122.5` with a sign — and the server parses it
  (`app/coordinates.py`). A position with neither a hemisphere letter nor a sign is refused rather
  than assumed; so is a swapped pair, a minute or second of 60 or more, and a value outside its
  range. The stored place reads back in both notations, rendered from the one pair.
- **Every mark is placed or declared unplaceable.** The confirmation payload may also carry
  `unplaceable: [{name, reason}]`, and the server compares the two lists with the marks the stored
  document names. A documented mark that is in neither list is refused with 422 and named, so a
  mark cannot disappear between the import and the verified course. That is the gate, enforced
  server-side rather than only by a disabled button.
- **Correct the library, or override this race.** A mark records the place it came from
  (`mark_places`), with `override` set when this race moved it. Correcting the place changes the
  library; moving the mark changes only the course. The two stay distinguishable afterwards.
- **The library offers, it does not apply.** A name or alias a saved place already answers to is
  offered beside the row; the crew clicks **Use this place**. Two places at one venue cannot answer
  to the same name or alias (409), because a shared handle is how the wrong buoy gets placed.
- **Honesty.** A place saved here is `captured` and says so, with its precision in metres or
  "precision unknown"; a capture below zoom 12 is flagged for review. Nothing captured this way is
  ever presented as document-supplied, and the document itself is never rewritten.
- **On the map.** Selecting a mark's **Place on the map** arms the map: the next click fills that
  row instead of appending a waypoint. The click path is not covered by a test — jsdom has no
  WebGL, so the map is never instantiated there — and is checked by a person in a browser.

**Not implemented: seamark and chart matching.** There is no seamark or chart dataset in the
repository or its stack, and the map draws no base-map labels: its style is a single water
background with no tile or vector source, so there is nothing to search a mark's name against. The
name search is therefore against the place library this change adds, not against the chart. A real
seamark cross-check needs a chosen source first. The 2025 Round the County documents are also not
available (the ticket records that the site serves 2025 results but not the documents, and the 2026
SI/NOR are offline), so the committed fixture is the Southern Sound SI 7.1 Winter Vashon course:
names, order, roundings and quotes, with the positions the crew must place.

## When the reply is wrong

| Symptom | Likely cause | What to ask the chat next |
| --- | --- | --- |
| Coordinates land in the wrong hemisphere or ocean | Latitude and longitude swapped, or the sign dropped | "Question 4: re-read the coordinate table and return latitude and longitude separately, with the sign, for every mark." |
| Marks in the wrong order | Prose read as a list | "Question 4: quote the sentence that fixes the order of rounding, then renumber `legs` from it." |
| A mark with no position | Name only, position in a separate table or a chart | "Question 4: find this mark's position in the coordinate table or the attached chart extract. If it is not there, leave `lat` and `lon` null and add 4 to `unanswered`." |
| Rounding side guessed for every mark | A general "all marks to port" sentence applied without checking for exceptions | "Question 4: quote the general rounding rule, then list every exception to it." |
| Two courses merged into one | A fixed course and an alternate read as one | "Question 4: return one entry in `courses` per distinct course, and say in `divisions` which course each division sails." |
| A confident answer to every question | Model filled gaps with general knowledge | "Re-read the rules: no general knowledge of the venue. Set every unsupported answer to null and list the question numbers under `unanswered`." |
| Prose, a code fence, or an apology around the JSON | Format instruction lost as the thread grew | Start a new chat, paste the prompt and the documents once, and nothing else |

## Where this goes next

- **SCRUM-640** implemented the importer, the five checks and the confirmation gate; **SCRUM-641**
  added the verification workspace on the run page that this contract feeds.
- **SCRUM-619** added the place library, the two coordinate notations, the capture flow on the map
  and the server-side rule that every documented mark is placed or declared unplaceable.
- **SCRUM-611** added the capped API path, so a crew whose server holds a key reads the PDFs in the
  page and the paste-in stays the fallback — for a scan, and for the month the token cap is spent.
  [paid-extraction.md](paid-extraction.md) is the operator page for its settings, its caps and its
  refusals.
- **SCRUM-601** is unblocked by SCRUM-619: the router needs every mark placed, and a named-only
  document had no other way to get there.
- **SCRUM-607** uses the first imported race as a validation fixture, once its documents are in hand.
