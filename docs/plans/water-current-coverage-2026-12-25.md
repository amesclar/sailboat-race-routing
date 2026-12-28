# Water current coverage, test data and missing-data messages — agreement of 2026-12-25

This page records the owner's agreement with the agent (Freebuff) on 2026-12-25 and 2026-12-26,
during the 0.2.6 round (SCRUM-1247). The tracker stays the plan of record; this page records what
was decided, the facts behind it, and what rides which ticket.

## What happens today (facts)

- Only water current blocks a plan. `apps/api/app/weather_service.py` `place_current` raises an
  error on three paths: no station within 20 nm of any mark (`no current-prediction station within
  20 nm of …`), no station at one point, and no station answered for the window.
- Wind blocks a plan (the router needs it). Tide and waves warn only. Waves are reference only.
- The station table `apps/api/app/data/currents/stations.json` holds 8 harmonic stations in Puget
  Sound and the San Juan Islands.
- Worst mark distance to the nearest station: `small-clean-course` 7.3 nm, `small-land-crossing-course`
  16.5 nm, `small-rounding-course` 634.7 nm (San Francisco Bay, 37.82–37.84, −122.45 to −122.41),
  Round the County courses 8.4–12.0 nm, Round Whidbey courses 28.2–32.6 nm, `san-juan-offshore`
  4.3 nm, `san-juan-6-marks` 8.4 nm. The BYC courses (Bellingham Bay to Point Roberts, 48.58–48.95,
  −122.99 to −122.52; branch `feature/SCRUM-1359-byc-courses`, commit `d5cc2ec`, 11 GPX files) lie
  outside the San Juan Islands and Admiralty Inlet/Puget Sound depth boxes.
- Depth boxes on develop: San Francisco Bay, San Juan Islands, Admiralty Inlet and Puget Sound
  (47.85–48.45). Outside a box there is no depth data and depth is not checked. Inside a box depth
  data exists and is checked, so `small-rounding-course` has its depth checked while Round Whidbey
  and BYC courses do not.
- The 0.2.6 freeze exception SCRUM-1284 lets a plan go on after a blocking route check. Before it,
  the blocking check stopped the plan on `small-rounding-course` and the conditions were never read.

## Answers to the two questions

1. **Before or after the plan is computed?** After the **Plan the route** press. Today the request
   is refused and the message shows in place of a plan. After SCRUM-1368 the plan runs with zero
   drift and the message is a warning on the plan results. The Plan Setup notice (SCRUM-1373) shows
   the same message on the press, before the request: that is the planning message, in future tense.
2. **Is depth data not available?** Outside the three depth boxes, yes: there is no depth data.
   Inside a box, depth data exists and the depth check runs. That is why the depth sentence is left
   off inside a box.

## Decisions

### 1. Stations and depth boxes for Round Whidbey and BYC — SCRUM-1369 (5 points, Data MVP, MVP, fix version TBD)

- Add NOAA CO-OPS harmonic current stations so every mark of the three Round Whidbey courses and the
  11 BYC courses is within 20 nm of a station.
- Add NOAA ENC depth boxes for Round Whidbey (Admiralty Inlet and north Puget Sound) and BYC
  (Bellingham Bay to Point Roberts), built as ADR 0004 sets out.
- Retest of SCRUM-1079 step 6 rides this ticket.

### 2. Test data — three tickets (Data MVP, MVP)

- **SCRUM-1370 (1 point, fix 0.2.6):** check the data sets for the 0.2.6 keys left (SCRUM-1105,
  1106, 1107, 1076, 1078, 1079, 1111); the sets exist, so it is a check and small manifest edits.
- **SCRUM-1371 (3 points, fix 0.2.7):** at the cut, review the 0.2.7 and later manual cases and add
  their data, including one recorded set whose course has no water current station within 20 nm and
  lies outside the depth boxes.
- **SCRUM-1372 (3 points, Tooling MVP, fix 0.2.7):** rule that each manual step names its data, or
  the dev ticket that writes the step adds the set in the same change; a docs test checks the set
  ids against `fixtures/data/manifest.json`.

### 3. Plan Setup notice — SCRUM-1373 (3 points, UX MVP, MVP, fix 0.2.7)

- The check runs on the **Plan the route** press, in Plan Setup, before the plan request.
- It names water current, says the plan will use wind and wave data only, and adds the depth
  sentence when the course is outside the depth boxes.
- No duplicate with the SCRUM-1368 plan results warning.
- Built: `POST /v1/water-coverage` answers current coverage and depth-box coverage; Plan Setup
  shows the notice in its pinned bar and sends no validation or plan request when no station
  reaches the course.

### 4. Message and plan with no water current — SCRUM-1368 (raised from 3 to 5 points, Router MVP, MVP, fix 0.2.7)

- The three refusal paths in `place_current` become warnings, not errors.
- A plan with no water current in range runs with zero drift (current = 0 on every leg), and a
  plan warning says so.
- The warning names water current and water depth and says the plan uses wind and wave data only.
- Wind still blocks a plan. Tide and waves warn only.
- Docs and retest steps for SCRUM-1076 step 3 and SCRUM-1107. SCRUM-1079 retest rides SCRUM-1369.
- Not in scope: adding San Francisco Bay stations (the earlier option (c) from the CO-OPS study).

### 5. Agreed words (owner, 2026-12-25)

The depth sentence is a separate sentence so it can be left off inside a depth box.

Outside the depth boxes:

> **Water current data is not available for this area.** No water current station is within 20 nm of
> this course. The plan will use wind and wave data only. **Water depth data is not available for
> this area,** so shallow water is not warned.

Inside a depth box (depth sentence left off):

> **Water current data is not available for this area.** No water current station is within 20 nm of
> this course. The plan will use wind and wave data only.

Plan results warning after the plan runs with zero drift (present tense):

> **Water current data is not available for this area.** No water current station is within 20 nm of
> this course. The plan uses wind and wave data only and assumes zero drift. **Water depth data is
> not available for this area,** so shallow water is not warned.

Inside a depth box, the plan results warning ends at `assumes zero drift.`

The mock-up of the four states is in `docs/plan-results-mockup.html`, part 13.

### 6. Docs now on SCRUM-1247 (docs-only pull request during the freeze)

- **SCRUM-1107:** course changes from `small-rounding-course` to `small-land-crossing-course`
  (16.5 nm from a station, inside Admiralty Inlet/Puget Sound depth box). With **Route along the
  water** off it gives a shallow-water gap on leg 1 and a land gap on leg 2 (gap and estimated
  states); with it ticked the plan runs with no gap (planned state). The key lists all three.
- **SCRUM-1076 step 3:** the check still names the island and the shoal; pressing **Plan the route**
  stops with the water-current sentence today. The routed line round both moves to the SCRUM-1368
  retest.
- **SCRUM-1079 step 6:** the course row chords are checked; pressing **Plan the route** stops with
  the water-current sentence today. The line round Whidbey Island and the 1 km shore-cell check
  move to the SCRUM-1369 retest. Steps 1 to 5 still prove the key's goal.
- `docs/test-data.md` rows for `small-land-crossing-course` and `small-rounding-course` updated.

## Ticket map

| Item | Ticket | Epic | Delivery phase | Fix version | Points |
| --- | --- | --- | --- | --- | --- |
| 1. Stations and depth boxes for Round Whidbey and BYC | SCRUM-1369 | Data MVP | MVP | none (TBD) | 5 |
| 2a. Test data check for the 0.2.6 keys left | SCRUM-1370 | Data MVP | MVP | 0.2.6 | 1 |
| 2b. Test data for 0.2.7+ cases, with a recorded no-current set | SCRUM-1371 | Data MVP | MVP | 0.2.7 | 3 |
| 2c. Rule: each manual step names its data | SCRUM-1372 | Tooling MVP | MVP | 0.2.7 | 3 |
| 3. Plan Setup notice for no water current | SCRUM-1373 | UX MVP | MVP | 0.2.7 | 3 |
| 4 and 5. Plan with no water current, message, depth sentence, retests | SCRUM-1368 | Router MVP | MVP | 0.2.7 | 5 |

## The 0.2.6 round meanwhile

With the build at the time of the agreement (0.2.6, after PR #491):

- Can run now, all steps: SCRUM-1105 rerun (comment 12483), SCRUM-1106 (12495), SCRUM-1078 (12498),
  SCRUM-1111 (12500).
- Can run part: SCRUM-1076 steps 1, 2 and 4 (12497); SCRUM-1079 steps 1 to 5 (12499).
- SCRUM-1107 runs all steps after the docs pull request loads the new section (comment 12496
  refreshed).
- Fail as written until 0.2.7: SCRUM-1076 step 3 and SCRUM-1079 step 6 (expectation today is the
  water-current sentence, as rewritten).

## Held and out of scope

- Olympia to north Vancouver Island support stays held.
- The SF Bay station study (option (c): 57 CO-OPS harmonic stations, 0.6–1.2 nm from course points)
  is not in the agreed scope.
- No code change during the freeze; coding pull requests wait for the 2026-12-27 cut.
