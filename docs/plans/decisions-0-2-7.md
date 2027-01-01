# 0.2.7 decision log

- **Recorded:** 2026-12-27, by the owner and the agent
  ([SCRUM-1345](https://nehes.atlassian.net/browse/SCRUM-1345),
  [SCRUM-1413](https://nehes.atlassian.net/browse/SCRUM-1413)).
- **Status:** running record. Decisions are added as the owner and the agent agree them. The dev
  chat summary in `docs/retro/YYYY-MM-DD-0.2.7-dev.md` and the retrospective carry this page
  forward at wrap-up, as [chat-wrapup.md](../chat-wrapup.md) says.
- **Source:** agreements in the `0.2.7-dev` chat on 2026-12-27 and 2026-12-28, and the earlier
  0.2.7 planning review in [iteration-0-2-7-2026-12-26.md](iteration-0-2-7-2026-12-26.md). The
  tracker stays the plan of record.

## Decisions

| # | Decision | Date | Where it lives |
| --- | --- | --- | --- |
| 1 | **Transition ticket shape.** One ticket now covers the 0.2.6 wrap-up and the 0.2.7 start (SCRUM-1413). At round close, when the master test ticket closes, another ticket opens for the end-of-iteration activity. From the next iteration on, there is one ticket per iteration, opened at round close. | 2026-12-27 | SCRUM-1413; [chat-wrapup.md](../chat-wrapup.md), [release rule](../rules/local-release.md) |
| 2 | **Packaging is owned by the dev chat.** Review the MVP and goals, review open tickets with the iteration's fix version or none (MVP first, `MVP +1` lower weight), count the test tickets and the key roll-up, propose a package that lets the dev, UX and manual-test chats run in parallel, discuss it, agree it, then execute. The package has one refactor per iteration and at most 20 manual keys. The owner supports parallel execution. | 2026-12-27 | SCRUM-1345; [iteration-0-2-7-2026-12-26.md](iteration-0-2-7-2026-12-26.md) |
| 3 | **Keys cover manual testing only.** A code change that needs no manual test does not get a test key or an entry on the master test ticket. The 0.2.6 post-cut merges are already named in the 0.2.6 release notes as not checked by hand; no test keys are added for them. | 2026-12-27 | This page; release notes |
| 4 | **Test pre-flight.** Before a round opens and before each key starts, an automated pre-flight checks test data readiness and step execution: where to find the data, whether each action is possible, Action and Expected, and duplicate validations across keys. For 0.2.7, SCRUM-1411 covers the data check and SCRUM-1414 covers the step execution check and overlap (which includes the data check). From 0.2.8 one ticket and one check cover both. | 2026-12-27 | SCRUM-1411, SCRUM-1414 |
| 5 | **Rules slimming.** A 0.2.7 ticket shortens the local rules within the 18,000 character budget and keeps every binding rule. It sits under Tooling MVP (SCRUM-1341). | 2026-12-27 | SCRUM-1416 |
| 6 | **Current greater than boat speed.** Add a 0.2.7 test case with data, a manifest entry and a step, under Data MVP (SCRUM-1338). A wrong plan result opens a fix ticket. | 2026-12-27 | SCRUM-1415 |
| 7 | **Missing data candidate and new priority.** SCRUM-1369 gets fix version 0.2.7 and is addressed first among the data work. The course marks and sailed waypoints design (SCRUM-1417) comes before it and is high priority. | 2026-12-27 | SCRUM-1369, SCRUM-1417 |
| 8 | **0.2.7 goals and vision.** The MVP, dev, UX, manual-test and other goals are recorded on SCRUM-1345, and they are discussed at the end-of-iteration ceremony beside the retrospective. | 2026-12-27 | SCRUM-1345; [iteration-0-2-7-2026-12-26.md](iteration-0-2-7-2026-12-26.md) |
| 9 | **0.2.7 package agreed.** Development groups A (Plan Setup, Plan Results, SCRUM-1369, 1368 and 1371), B (Map, Route check, conditions, feedback, print and messages, SCRUM-1207 and 758), C (SCRUM-1384, 1315 and one refactor slot), and D (non-coding work during the freeze: SCRUM-1372, 1388, 1411, 1414, 1416 and 1413). The manual package has 14 keys in 4 sitting groups: Marks (SCRUM-1420, SCRUM-1423), Waypoints and the track (SCRUM-1418, SCRUM-1422, SCRUM-1430), Depth plans (SCRUM-1419) and Route check, exports and print (SCRUM-1421, SCRUM-1424), plus the unchanged keys SCRUM-1103, SCRUM-1106, SCRUM-1111, SCRUM-1091, SCRUM-1270 and SCRUM-1363. The 13 changed old keys are folded into the 4 new groups. SCRUM-1429 is dropped from the manual keys: it is a server paging fix with no screen change and is covered by unit tests. The final key list and groups are in `docs/manual-rounds.json` (SCRUM-1348); the key list is reviewed again after the marks and waypoints design. | 2026-12-27 | SCRUM-1345; this page |
| 10 | **Course marks and sailed waypoints are two objects.** Course marks are the minimum course, with rounding-side symbols and numbers, not connected on the chart, and movable by the user. Waypoints are deflection points along the sailed track (tack, gybe, possibly sail change) with symbols; the track connects them. Moving a waypoint makes it a hard point the route must pass through, and the plan is solved again. A 5-point design ticket (SCRUM-1417) settles the model, symbols, generated versus hard waypoints, data model, route check, exports and test impact before implementation tickets are created. | 2026-12-27 | SCRUM-1417 |
| 11 | **Round plan.** Gap through Tuesday 29 December (Pacific). The round opens on Wednesday 30 December when the pre-flight passes and the build is frozen. Testing runs to Sunday 3 January, about one week. The owner may start with the UX work and use a planned mid-increment unfreeze if development is late. (The mid-increment lift may not be needed if the testing branch is agreed; see Open issues.) | 2026-12-27 | SCRUM-1345; this page |
| 12 | **Course marks and sailed waypoints: owner answers.** Red triangle = round to port; green square = round to starboard. Every course mark is rounded in order, with waypoints as hard points between them. The planner minimizes elapsed time from start to finish for the boat, with the weather changing along the route. Initial condition: the user selects a loaded course (marks only), a boat and a start time. The plan has a first waypoint somewhere behind the start line, and waypoints at tacks, gybes and sail changes, connected by track lines. The user can move one or more waypoints; before the replan the system asks "Replan through these (highlighted on screen) waypoints (yes or no)". If yes, it replans through them as hard points for shortest elapsed time. A user-moved waypoint gets a glyph and a lock; right-click unchecks "user moved waypoint" so the planner can move it again. Moving a mark changes the course definition; moving a waypoint changes the plan only. Start and finish symbols depend on the course and need a check on real courses. Sailed-track import uses the GPX track; GPX waypoint items map to marks. | 2026-12-27 | SCRUM-1417; this page |
| 13 | **SCRUM-1417 in 0.2.7 and data work in parallel.** SCRUM-1417 stays a design ticket; implementation child tickets (8 points or less) come after the owner agrees the design. The owner wants the change in 0.2.7, using the testing branch. SCRUM-1369 and the other 0.2.7 data work do not wait for SCRUM-1417: 1369 adds stations and depth boxes and changes no planning logic, so it can run in parallel. Data preparation can sit with `0.2.7-other`; files under `apps/api/app/data/` are on the dev chat's ownership list and count as coding. | 2026-12-27 | SCRUM-1417, SCRUM-1369; this page |
| 14 | **Branching with a testing branch; `master` out of the flow.** The branches are `develop` (trunk), feature branches and one testing branch per round (`testing/<version>`, for example `testing/0.2.7`). `master` is not used until user-facing deployment is near; the branch stays as an old snapshot. Feature branches merge to `develop` and are deleted. At the round open the agent cuts `testing/<version>` from the frozen `develop` commit and records the round, `VERSION`, commit and branch in `docs/freeze.json`; `develop` stays open for code. Doc, data, step and test fixes: feature branch to `develop`, merge, then the same change into the testing branch (pull request), merge, delete the feature branch. A blocker code fix follows the same path, but the cherry-pick to the testing branch needs the owner's agreement in chat; the pull request carries `freeze-exception`, the new commit goes into `docs/freeze.json` and the master test ticket, and affected keys re-run. At the cut a release pull request into the testing branch sets `VERSION`, the notes with the `Review:` line and clears `docs/freeze.json`; the agent tags `v<version>-<sha>` on that commit, merges the testing branch into `develop` (this brings the version, notes and cleared freeze record to `develop`), and deletes the testing branch, or keeps it about a day if a bug must be re-tested. `./dev reset` follows the branch in `docs/freeze.json` (or `develop` when no round is open). | 2026-12-27 | SCRUM-1413; this page |
| 15 | **The dev chat is a trusted advisor and an execution machine.** The role spans both ends and changes with the situation. The agent may pause a topic and ask "why are we doing this" or "what is the use case". It may also carry agreed work through to done. The owner decides. Both aim for efficient and effective collaboration: shared goals, little friction, predictable results. | 2026-12-28 | SCRUM-1345; this page |
| 16 | **Topic loop and chat start pack.** We converge one topic at a time until agreement. The agent then writes the execution block, the owner confirms it, and the agent executes all steps without the owner: branches, pull requests, checks, merges, ticket comments and this log. The owner is released and is needed only for a decision, an agreed cherry-pick or a failed check. New topics wait until the block ends. Each new chat starts from a short start pack named at wrap-up: `docs/chat-ownership.md`, the last decision log, the latest retrospective, the iteration package page, `docs/freeze.json` and the chat's open-items table. The agent reads them, posts a short state summary and waits for the first topic. | 2026-12-28 | SCRUM-1345; [chat-ownership.md](../chat-ownership.md), [chat-wrapup.md](../chat-wrapup.md) |
| 17 | **Course marks and sailed waypoints contract (SCRUM-1417).** The owner agreed the design and the split on 2026-12-28. The contract is [marks-and-waypoints.md](../marks-and-waypoints.md), merged in PR #553 as `b939176`. T1 to T7 are created: SCRUM-1420 (T1, 5), SCRUM-1418 (T2, 8), SCRUM-1419 (T3, 5), SCRUM-1423 (T4, 5), SCRUM-1422 (T5, 5), SCRUM-1421 (T6, 5), SCRUM-1424 (T7, 5) = 38 points. Router MVP holds T1, T2, T3, T6, T7; UX MVP holds T4, T5; no Platform MVP ticket. T8 (GPX sailed-track import) moves to 0.2.8 and is noted on SCRUM-1417. Plan import is SCRUM-1426 (Router MVP, 5 points, `MVP +1`, 0.2.8 candidate). Helper hand-off is in [helper-handoff.md](../helper-handoff.md); the estimate sweep is SCRUM-1425 (1 point). | 2026-12-28 | SCRUM-1417; [marks-and-waypoints.md](../marks-and-waypoints.md), this page |
| 18 | **Round names, numbered lists and master Readiness check.** The round phases are round open, round close and cut; the time before round open is the pre-round. Drop freeze wording in chat and docs except the `docs/freeze.json` file name, the `freeze-exception` label and the guard. Every ticket description numbers its steps and Scope items, and a reference reads `SCRUM-XXXX step N`; test steps in `docs/manual-checks.md` stay numbered. The master test ticket carries a Readiness check block (data and step pre-flight, data work and the build), and the master and key test tickets open at round open or earlier so data work and pre-flight run in parallel. The 0.2.7 master is SCRUM-1436 with 14 key test tickets; SCRUM-1371 and SCRUM-1415 are mt data work, ready before the round opens. The end-of-iteration sequence and chat roles are in `docs/iteration-checklist.md`. | 2026-12-28 | SCRUM-1436, SCRUM-1444; [iteration-checklist.md](../iteration-checklist.md), [agents rule](../rules/local-agents.md), [release rule](../rules/local-release.md) |
| 19 | **Key 1 step 1 design answers (SCRUM-1434).** The owner answered the tester's items 1, 5, 6 and 7 on 30 December 2026. Item 1: keep the marks-and-waypoints model, no waypoint at each mark; draw a small rounding curve around each rounded mark on its rounding side, symbol above the line (SCRUM-1485, UX MVP, 0.2.8, 2 points). Item 5: when the Route check has no findings, show one compact line `Route check · No blocking findings` and open the full card on a finding, a warning or a click; the UX agent reminds the owner to decide this when reviewing the Route check card on SCRUM-1399, and the implementation ticket comes from that review. Item 6: keep the Conditions card as one line at rest, expand on request and remember the choice; no Conditions review ticket existed, so SCRUM-1483 (UX MVP, 0.2.8, 3 points) opens the screen review with the collapse default to consider and a check that the card does not cover the finish mark. Item 7: Show inputs adds the crew times (tack/gybe, sail change), the sails on board and boat performance values (draft, hull, class table) to the open list and the frozen saved-plan snapshot (SCRUM-1484, UX MVP, 0.2.8, 3 points, own ticket). SCRUM-1479 (router upwind edge) is a 0.2.7 fix with `freeze-exception` and a cherry-pick to `testing/0.2.7`. Answers: [key1-step1-review-answers-0-2-7.md](../key1-step1-review-answers-0-2-7.md). 0.2.8 has 33 open points at 30 December 2026; the order is agreed at the cut. | 2026-12-30 | SCRUM-1434, SCRUM-1483, SCRUM-1484, SCRUM-1485, SCRUM-1399, SCRUM-1479; [key1-step1-review-answers-0-2-7.md](../key1-step1-review-answers-0-2-7.md), [0-2-7-key1-step1.md](0-2-7-key1-step1.md) |
| 20 | **0.2.7 execution order and 0.2.8 follow-up answers (owner, 2026-12-31).** Implement SCRUM-1479 now with no cherry-pick at this time: the round tests continue on the current `testing/0.2.7` build and the next steps are considered after a few more keys. Then run the 0.2.8 tickets in order: SCRUM-1488, SCRUM-1490, SCRUM-1489, SCRUM-1486, SCRUM-1487, SCRUM-1480, then SCRUM-1269 when SCRUM-1488 merges. SCRUM-1487: the planning-model note on an older saved plan is an inline note at the top of Plan Results, not a modal. The develop CI reds (pillow CVE, tools tests) stay open; the owner expects the pillow fix soon. | 2026-12-31 | SCRUM-1479, SCRUM-1488, SCRUM-1490, SCRUM-1489, SCRUM-1486, SCRUM-1487, SCRUM-1480, SCRUM-1269 |
| 21 | **Plan Results rows become points (SCRUM-1490, owner decision from the SCRUM-1472 step 2 review, 2026-12-30).** The first column is Point: the marks and waypoints in course order with a row per sail change (`sc1`, `sc2`). Sail, TWS, TWA, SOG, SOW and CUR are the plan's own values at that point, ETA is the time the plan reaches it, and the leg facts (State, Tack to the next point, nm, leg time) sit on the row where the leg starts. The mock-up is updated in the same ticket. | 2026-12-30 | SCRUM-1490, SCRUM-1472, SCRUM-1480 |
| 22 | **Top bar weather model (SCRUM-1489).** The picker lists the models from /v1/forecast-models (the weather grid accepts them), opens on the list's first model (best match) when no choice is stored, remembers the choice in the browser settings record (v6, `weatherModel`), and drives the `/v1/weather-grid` request and the Settings source line. While a saved plan is open the picker shows the plan's own model and is locked; closing the plan returns to the crew's choice. | 2026-12-31 | SCRUM-1489, SCRUM-1269, SCRUM-1472 |
| 23 | **Older saved plan planning-model note (SCRUM-1487).** Owner agreed with the recommendation: no modal. \`model_note\` from \`GET /v1/saved-plans/{id}\` shows as an inline note at the top of Plan Results, above the schedule, while that saved plan is on screen. It goes when a fresh plan (Plan or Replan) replaces the plan or the plan is closed. A current plan has no note. | 2026-12-31 | SCRUM-1487, SCRUM-1206 |
| 24 | **0.2.7 dev chat, 31 December 2026: process reflection, rounding, GPX widgets and hover text.** (a) Process reflection: classify each follow-up by one of four classes: build defect (the build differs from the ticket); design flaw (the agreed design gives a poor or wrong outcome; fix and update the design note); use-case gap (the use case lacked detail; write the rule first, then the ticket); test-step gap (step wording or expected result led to a wrong check; fix the step under the round master). Pause and classify in chat before filing; never hold a clear defect or blocker; keep the words about the step, not the person. Ask at which gate the gap was first visible (use case, design review, step pre-flight, or only on the build); a true discovery is fine. Each follow-up description carries one line `Source: <class> — <reason>`; labels and backfill come later if useful. Pending screen review tickets (SCRUM-1399, 1380, 1447, 1407, 1406, 1483, 1450) carry the check: state what one row (or one object) is, and confirm that every column, label and symbol is a fact about that row or object. Removal rule: a removal ticket lists every place the capability appears and removes all of it or names the follow-up with its fix version; acceptance is a repository search for the old words. SCRUM-1344 takes fix version 0.2.8 with this scope. (b) Rounding (key 2, SCRUM-1472 step 2): no distance threshold. The rounding is drawn as part of the track, on the correct side in the side colour, with a minimum on-screen size, uncovered, on both plans. Merged into SCRUM-1485 (3 points, Relates SCRUM-1472). (c) GPX upload and download pulldowns: SCRUM-1491 (UX MVP, 0.2.8, 5 points) holds the two pulldowns, the type list, checks, messages and file names; CSV joins the Download pulldown; the words are upload and download, not import and export. Waypoints-only file shape: one `<trk>` of waypoint points (kind and id in `<name>`), no `<wpt>`. T8 track and waypoint upload is SCRUM-1492 (Router MVP, 0.2.8, 5 points); the Planned route upload entry rides SCRUM-1426. (d) Top-bar hover text: SCRUM-1493 (UX MVP, 0.2.8, 2 points): Plan Results `Plan Results: the schedule and saved plans`; Feedback hover text and spoken name `Send feedback`, dropping the build clause. Owner confirmed that key 1 design items 1, 5, 6 and 7 and SCRUM-1487 are resolved through the dev agent. | 2026-12-31 | SCRUM-1485, SCRUM-1491, SCRUM-1492, SCRUM-1493, SCRUM-1344, SCRUM-1426 |
| 25 | **Plan Results layout and copy follow-ups (SCRUM-1480, tester-agreed in SCRUM-1434 step 1).** The usage sentence sits under the plan basis in Show inputs. Locate me moved to the top bar beside the place search. The chart draws the track point to point (plan routed points through tacks and gybes, else the course mark to mark). One expandable legend in Plan Results covers marks, waypoints and sail changes, track states (planned, gap, estimated) and weather glyphs; the Schedule i legend and the old manoeuvre card are gone. The warning block preview is one line with More; leg warnings and the alternate-plan warning are expandables. The schedule header is sticky. The pinned bottom bar holds Export / Print, Save and Close. | 2026-12-31 | SCRUM-1480, SCRUM-1434 |
| 26 | **Weather grid on the chart (SCRUM-1269).** The chart draws wind barbs, current chevrons and wave arrows from `/v1/weather-grid` as one MapLibre symbol layer on the 80 px lattice (waves on the 160 px lattice), below the course line and above the base and overlays, redrawn on style load and hidden for the print capture. The layer refetches on settled pan or zoom; with no plan it asks for the live model over the visible chart box at the chart hour, and with an opened saved plan it asks for the plan's own model and start hour over its course box (`box=course`). Settings replaces the Weather overlay picker and Weather glyphs tick with Wind, Current and Waves ticks, all on at first run, stored in the browser settings record (v7, `weatherLayers`); the weather legend lives in Settings only, and the old per-leg glyph markers are off. The grid layer itself needs a browser check. | 2026-12-31 | SCRUM-1269, SCRUM-1488, SCRUM-1489, SCRUM-1266 |
| 27 | **Weather model run time and next update (SCRUM-1494 spike).** The Forecast API response carries no model run or next-update field (checked 2026-12-31 for `ncep_hrrr_conus` at 48.53, −122.95: only latitude, longitude, generation time, timezone, elevation and hourly data; headers only rate-limit and Date). Open-Meteo's Metadata API does expose a model's latest run: `GET https://api.open-meteo.com/data/<model>/static/meta.json`, with no API key; the docs say metadata calls are not counted toward request limits. Fields: `last_run_initialisation_time` (Unix seconds UTC, the model run time), `last_run_availability_time` and `last_run_modification_time` (Unix seconds UTC), `update_interval_seconds`, `data_end_time` and `temporal_resolution_seconds`. HRRR reads `ncep_hrrr_conus/static/meta.json`; `ncep_gfs_seamless` has no file (404) because seamless blends models, so GFS reads `ncep_gfs013/static/meta.json` (the 0.11° model). Measured at 2026-12-31 21:20 UTC: HRRR `last_run_initialisation_time` 1798743600 = 2026-12-31 15:00 UTC, `update_interval_seconds` 3600; GFS `ncep_gfs013` 1798718400 = 2026-12-31 12:00 UTC, `update_interval_seconds` 21600. The value is the latest run on the API server, not proof of which run the forecast copy used: Open-Meteo servers are eventually consistent and the docs advise waiting 10 minutes after the availability time. The Previous Runs and Single Runs APIs do not give a cheaper run time. Recorded payloads carry no run time (the `wind-hrrr.json` and `wind-gfs.json` files hold only the raw hourly response) and `fixtures/weather/index.json` rows hold source, retrieved and date range only, so recorded and archived copies have no run time. The API already has `Provenance.model_run_at`, passed to the conditions report and saved-plan `conditions_source.model_run_at`, but never fills it; `update_hours` and `update_cycles_utc` on the model are the published cadence. **Decision:** the model run time exists through the Metadata API as `last_run_initialisation_time` (Unix seconds UTC, rendered in local time) and may feed `Provenance.model_run_at`; archived and recorded copies carry no run time (`model_run_at = null`). There is no next-update fact: Open-Meteo publishes no next update time, and the run time plus `update_interval_seconds` is only a nominal cadence (runs can be late and servers can lag), so the footer shows no next update. The metadata read would be one extra JSON GET per model, cached with the model's update interval, and is not charged to request limits. The API does not call the metadata endpoint in 0.2.7: a live report's `model_run_at` stays null and SCRUM-1496 shows `Last update: Not available`; the metadata lookup that fills it is a later build ticket, not part of the footer wording change. | 2026-12-31 | SCRUM-1494, SCRUM-1496 |

| 28 | **No planning on hand-entered wind and current (SCRUM-1495, agreed removal).** The server always fetches the wind and current series from the model; the hand-entered path is removed. The refusal sits at the schema boundary: `PlanIn` and `RouteIn` refuse any request that carries `conditions`, `conditions_source` or `conditions_series` with a 422 naming the fields and saying the server fetches the series. The client no longer sends those fields; saved plan inputs still carry the fetched provenance, and legacy saved plans without a source read `no source recorded for this plan.` The typed fixture `san-juan-1025-plan` is rebuilt to fetch the recorded weekend (7-8 November 2026) and its manual-check setups start the stack with `./dev up --recorded`; steps that name it stay on develop only. `offshore-no-current-plan` already fetches its weather and stays. | 2026-12-31 | SCRUM-1495, SCRUM-1436, SCRUM-1457 |
| 29 | **0.2.7 is a shortened increment (SCRUM-1508, owner decision, 2026-12-31).** 0.2.7 ended early to take in the significant UX changes from the first delivery of the redesigned Map, Plan Setup and Plan Results screens. The cut released the tested build 3b407ab (PR #684, tag `v0.2.7-9c65591`) and testing/0.2.7 merged into develop (PR #685) and was deleted. The 16 unrun keys carried to 0.2.8 with SCRUM-1506 as the new master, and SCRUM-1393 and SCRUM-1399 carried beside them; no key was waived or closed Won't Do. The 0.2.7 retrospective is abbreviated to the metrics, and the well/improved and decisions run at the combined 0.2.7/0.2.8 retrospective at the 0.2.8 close. | 2026-12-31 | SCRUM-1508, SCRUM-1436, SCRUM-1506 |

## Open issues

| Issue | State | Owner | Next step |
| --- | --- | --- | --- |
| Coding during the freeze | Settled (decision 14): testing branch, `master` out of the flow. | Owner and agent | Land the rules and tooling in SCRUM-1413 before the round opens. |
| Mid-increment freeze lift for 0.2.7 | Not needed: `develop` stays open and the round tests `testing/0.2.7`. | Owner and agent | Close when SCRUM-1413 lands. |
| `./dev reset` under the testing branch | Agreed: reset follows the branch in `docs/freeze.json`, or `develop` when no round is open. The start block and the steps keep `./dev reset`. | Agent | Change in SCRUM-1413 with the start block, the recorded-check line and the tests. |
| Round open date | Target Wednesday 30 December, when the pre-flight passes. Past Tuesday 29 December close of business leaves less testing time. | Agent and owner | Run the pre-flight and record the round-open build. |
| Course marks and waypoints design | Settled 2026-12-28 (decision 17): contract [marks-and-waypoints.md](../marks-and-waypoints.md), PR #553 merged as `b939176`. T1–T7 created; T8 is noted on SCRUM-1417 for 0.2.8. | Agent | Start T1 (SCRUM-1420), then T2 (SCRUM-1418) and T3 (SCRUM-1419). |
| SCRUM-1417 timing in 0.2.7 | Option A agreed: T1–T7 land on `develop` before the round open on Wednesday 30 December. If T1–T3 are late, the owner chooses path B (agreed cherry-pick to `testing/0.2.7`) or 0.2.8 on Tuesday evening. | Agent and owner | Land T1–T3 Mon to Tue. |
| SCRUM-1369 parallel work and ownership | Agreed 2026-12-28: data preparation goes to `0.2.7-other` under an ownership line for the data files; the helper ready note is posted. | Agent and `0.2.7-other` | Do the data work and merge before round open. |
| Testing strategy after the new marks and waypoints model | Open. Several keys and steps assume one list of waypoints. | Agent and `0.2.7-mt` | Review the 19-key package after SCRUM-1417 is agreed. |
| End-of-iteration goals discussion | Agreed to discuss beside the retrospective. | Owner and agent | Put it on the round-close ticket. |
| Rules budget and slimming | Local budget rises to 18,000 on SCRUM-1413; slimming is SCRUM-1416. | Agent | Land SCRUM-1413 and SCRUM-1416. |
| Pre-flight before the round opens | SCRUM-1411 (data) and SCRUM-1414 (steps) must pass before the first key. | Agent and `0.2.7-mt` | Build and run both. |
| UX mock-up reviews | At least the top three screens need an owner review and produce 0.2.8 tickets. | Owner and `0.2.7-ux` | Continue in the agreed order. |
| Helper chats for T4, T5, T7 | Agreed 2026-12-28: `0.2.7-other` takes T4 (SCRUM-1423) and T7 (SCRUM-1424); `0.2.7-ux` takes T5 (SCRUM-1422). Messages are in [helper-handoff.md](../helper-handoff.md). | Agent and owner | Post the ready note when T1 (and T3) merge. |
| Estimate backfill and round-close check | SCRUM-1425 sets 1 point on the seven unpointed 0.2.6 tickets. The round-close estimate check goes in `.rules/local/planning.md` with SCRUM-1413. No metrics report change (owner, 2026-12-28). | Agent | Run SCRUM-1425 and add the rule line in SCRUM-1413. |
| SCRUM-1479 router upwind edge fix | Implemented on 2026-12-31 in a feature branch to `develop` (SCRUM-1479). The owner said no cherry-pick at this time: the round continues on the current `testing/0.2.7` build. | Owner | Decide the cherry-pick after a few more keys. |

## Key 1 step 1 design answers — agreed 2026-12-30 (SCRUM-1434)

The owner answered the tester's design items 1, 5, 6 and 7 from key 1 (SCRUM-1434) step 1 on
build `0.2.6-3b407ab` in the `0.2.7-dev` chat on 30 December 2026. The review sheet with the
observation, the recommendation and the answer for each item is
[key1-step1-review-answers-0-2-7.md](../key1-step1-review-answers-0-2-7.md). All four go to 0.2.8;
none gets a 0.2.7 freeze exception.

- **Item 1, marks and waypoints on the chart.** Keep the model: a mark is a course constraint, a
  waypoint is a point the track passes through. No waypoint at each mark. The planner already
  rounds each mark at `ROUNDING_GAP_NM = 0.02` nm; the chart draws a small rounding curve on the
  rounding side and keeps the mark symbol above the track line. SCRUM-1485 (UX MVP, 2 points).
- **Item 5, Route check card always visible.** With no findings, one compact line
  `Route check · No blocking findings`; the full card opens on a finding, a warning or a click.
  The review request is a comment on SCRUM-1399; the UX agent reminds the owner at review time,
  and the implementation ticket comes from that review.
- **Item 6, Conditions card.** Keep the card, one line at rest, expand on request, remember the
  choice. No Conditions mock-up review ticket existed, so SCRUM-1483 (UX MVP, 3 points) was
  created as a screen review that considers collapsed as the default and checks that the card
  does not cover the finish mark.
- **Item 7, Show inputs.** Add the crew times (tack/gybe, sail change), the sails on board and the
  boat performance values (draft, hull, class table) to the open list and the frozen saved-plan
  snapshot; an older plan reads Not recorded. SCRUM-1484 (UX MVP, 3 points), its own ticket.
- **Same day:** SCRUM-1479 is a 0.2.7 fix with `freeze-exception` and a cherry-pick to
  `testing/0.2.7`; key 2 (SCRUM-1457) records the finish-mark cover on the current build (the code
  change is 0.2.8); the owner removed the archived 0.2.5 from SCRUM-1095; 0.2.8 has 33 open
  points.

## 0.2.7 execution order — owner instructions 2026-12-31

The owner gave the work order in the `0.2.7-dev` chat on 31 December 2026.

- **SCRUM-1479:** implement now. No cherry-pick to `testing/0.2.7` at this time; testing continues on
  the current test branch and next steps are considered after a few more key tests.
- **Then, in order:** SCRUM-1488 (API weather grid, 5 points; blocks SCRUM-1269), SCRUM-1490 (Plan
  Results rows, 3 points), SCRUM-1489 (model picker, 3 points), SCRUM-1486 (Saved plans, 3 points),
  SCRUM-1487 (planning-model note, 2 points), SCRUM-1480 (Plan Results layout and copy, 5 points),
  then SCRUM-1269 (8 points) when SCRUM-1488 merges. SCRUM-1490 and SCRUM-1480 run one after the
  other because they touch the same table.
- **SCRUM-1487 design answer:** an inline note at the top of Plan Results, not a modal.
- **SCRUM-1479 fix, as built:** the router refuses a heading inside the polar's TWA edge (below the
  smallest angle or above the largest) and counts the refusals in the leg warnings; a leg whose
  course lies inside the edge is stepped at the ground the boat makes good on one board at the edge
  angle; a cell keeps a boat on each tack apart in the dominance table; a mark is reached when the
  step lands a hand's width past it, and a finish may be crossed on any legal board that is closing
  on it. On the recorded `san-juan-offshore` course leg 2 tacks 24 times inside the 52° edge with
  tack waypoints and `Tacks 24 · Gybes 0`; the `needs a tack` warning stays with the walked plan.

## Course marks and waypoints — agreed 2026-12-28 (SCRUM-1417)

The owner agreed the design review and the child split on 2026-12-28. The contract is
[marks-and-waypoints.md](../marks-and-waypoints.md). PR #553 merged as `b939176`.

- **Marks and symbols:** the roles are confirmed on Round Whidbey and Round the County day 1.
  The symbols table is accepted. The rounding sentence names the clock glyph for log marks and
  points to the symbols table. A circle is every waypoint (`start`, `tack`, `gybe`, `user`); a
  star is a sail change; a lock badge is a user-moved waypoint. Tack and gybe have no own glyph.
- **Track-line click and replan:** a click on the track adds a locked user-moved waypoint at
  once. No alert, no yes/no prompt, no replan. A waypoint drag locks the waypoint with no alert
  and no replan. The user adds or moves several waypoints, then presses **Replan**. The yes/no
  replan question goes.
- **Mark move alert:** "You are changing the course. Your changes will be lost unless you
  save." with **Save**, **Save as** and **Cancel**. It appears for every mark move, and not for a
  waypoint move or a track-line click. Save and Save as solve the plan for the changed course;
  Cancel restores the mark.
- **Depth plans:** baseline = the fastest plan in known-depth water, shown by default; alternate
  = a faster plan that may cross unknown depth. When the alternate is faster: "The course could
  be finished HH:MM sooner, but the track touches areas not covered by existing reference data.",
  **Show alternate plan**, and the **Baseline | Alternate** toggle. While the alternate is
  shown, a warning goes in the results table, print, CSV and GPX. With no baseline the alternate
  is the only plan shown, with the warning.
- **GPX plan export:** writes the marker `plan export` in the metadata `<metadata><desc>`. A
  file without the marker is a course. A marked file is refused in 0.2.7 with "This file is a
  saved plan export. Importing saved plans is not supported at this time." Plan import is
  SCRUM-1426 (Router MVP, 5 points, Delivery phase `MVP +1`, 0.2.8 candidate), linked `Relates`
  to SCRUM-1417; its shape may change.
- **Leg finding:** selects the nearest waypoint on that leg.
- **T8 (GPX sailed-track import)** moves to 0.2.8 and is noted on SCRUM-1417; no ticket yet.
- **Epics and helpers:** Router MVP: T1, T2, T3, T6, T7. UX MVP: T4, T5. No Platform MVP ticket.
  `0.2.7-other` takes T4 and T7; `0.2.7-ux` takes T5; `0.2.7-mt` takes SCRUM-1411; the dev chat
  takes SCRUM-1413, 1414, T1, T2, T3 and T6. T4, T5 and T7 carry one ownership line each.
- **Helper hand-off:** [helper-handoff.md](../helper-handoff.md) holds the shared recipe and the
  `Helper done`, `Helper blocked` and `Dev answer` formats. The dev chat prepares the ticket and
  the ready note with the start line; the owner copies the line to the helper chat. The helper
  replies with one filled message; the owner copies it to the dev chat. The dev chat merges the
  pull request or answers a block.
- **Estimate sweep:** SCRUM-1425 sets 1 point on the seven unpointed 0.2.6 tickets (SCRUM-1346,
  664, 1396, 1397, 1398, 1401, 1402). The round-close estimate check goes into
  `.rules/local/planning.md` with SCRUM-1413. No metrics report change.
- **Execution block done:** contract PR #553 merged (`b939176`); T1–T7 created; plan-import ticket
  SCRUM-1426 and estimate ticket SCRUM-1425 created. Next: start SCRUM-1413, SCRUM-1414 and
  T1–T3; post the helper ready notes when T1 (and T3) merge.

## Coding during the freeze — testing branch (agreed 2026-12-27)

The owner agreed the testing branch model (decision 14). The owner's words: we do not have users or
a release location yet, all testing is local, and `develop`, feature and testing branches are
enough. `master` is not used until user-facing deployment is near.

- **Branches:** `develop` is the trunk; feature branches merge to `develop` and are deleted; one
testing branch per round, named `testing/<version>`, for example `testing/0.2.7`. `master` stays
  where it is, as an old snapshot, and receives nothing.
- **Round open (freeze):** cut the testing branch from the frozen `develop` commit. The freeze
  record (`docs/freeze.json`) names the round, `VERSION`, the commit and the testing branch.
  `develop` stays open for code; no pull request is held; no mid-round freeze lift is needed.
- **Doc, data, step and test fixes:** feature branch from `develop`, pull request to `develop`,
  merge, then the same change into the testing branch (pull request), merge, delete the feature
  branch. No separate agreement is needed.
- **Blocker code fix:** feature branch from `develop`, pull request to `develop`, merge, then
  cherry-pick to the testing branch after the owner agrees in chat. The pull request into the
  testing branch carries `freeze-exception`; the new commit is recorded in `docs/freeze.json` and on
  the master test ticket; affected keys re-run.
- **`./dev reset`:** follows the testing branch named in `docs/freeze.json` from the remote, pulls
  it, restarts the stack and prints the branch and the build served (`checkout:` and `served:`).
  When no round is open it follows `develop`. The test steps keep `./dev reset`; the start block
  (`docs/manual-checks.md`, section "Every test plan starts here") changes its comment and freeze
  paragraph. A recorded-weather check names the branch under test in place of `develop`.
- **Cut:** release pull request into the testing branch sets `VERSION`, writes the notes with the
  `Review:` line and clears `docs/freeze.json`; the agent tags `v<version>-<sha>` on that commit,
  merges the testing branch into `develop` (this brings the version, notes and cleared freeze
  record to `develop`), and deletes the testing branch. The branch is kept about a day if the owner
  must re-test a bug, then deleted. The next round cuts its own branch.
- **Gates:** `rules check` and the gates run on every pull request, so pull requests into the
  testing branch get them with no new job. The freeze guard refuses coding changes only on pull
  requests into the testing branch. The `develop` deploy site is not a test target.
- **Later:** a release branch returns when user-facing deployment starts (alpha and trial users).

## Course marks and waypoints — answers agreed 2026-12-27

1. Red triangle = round to port; green square = round to starboard.
2. Every course mark is rounded in order; waypoints are hard points between them.
3. The planner minimizes elapsed time from start to finish for the boat, with the weather changing
   along the route; the app picks the sailable route.
4. The user selects a loaded course (marks only), a boat and a start time. The plan has a first
   waypoint behind the start line, and waypoints at tacks, gybes and sail changes, joined by track
   lines. The user can move waypoints and asks the system to replan through them after a
   yes-or-no question. A user-moved waypoint has a glyph and a lock; right-click unchecks "user
   moved waypoint" to release it.
5. Moving a mark changes the course definition; moving a waypoint changes the plan only.
6. Start and finish depend on the course; check some real courses.
7. Route check and export: the owner asked for context. In plain words: route check is the list of
   findings on the plan (land, shallow water, and so on), and each finding can offer a "Move
   waypoint" action. With two objects, a finding can sit on a mark, a waypoint or a leg between
   them, so the design must say what that action moves and what the panel shows. Exports are the
   marks list, GPX, CSV and PDF: the design must say which shows marks, which shows waypoints, and
   which shows the sailed track.
8. GPX import: agree, and the system can tell them apart because GPX has two shapes. A waypoint
   item (`wpt`) is a mark; a track (`trk`) is a sailed track for real data. The design says where a
   sailed track is stored.

Still to settle in the design: start and finish symbols on real courses; definition of the
sail-change symbol; the data model and what a saved plan stores; route check attachment and "Move
waypoint"; exports; and the manual-test impact.
