# 0.2.7 decision log

- **Recorded:** 2026-12-27, by the owner and the agent
  ([SCRUM-1345](https://nehes.atlassian.net/browse/SCRUM-1345),
  [SCRUM-1413](https://nehes.atlassian.net/browse/SCRUM-1413)).
- **Status:** running record. Decisions are added as the owner and the agent agree them. The dev
  chat summary in `docs/retro/YYYY-MM-DD-0.2.7-dev.md` and the retrospective carry this page
  forward at wrap-up, as [chat-wrapup.md](../chat-wrapup.md) says.
- **Source:** agreements in the `0.2.7-dev` chat on 2026-12-27, and the earlier 0.2.7 planning
  review in [iteration-0-2-7-2026-12-26.md](iteration-0-2-7-2026-12-26.md). The tracker stays the
  plan of record.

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
| 9 | **0.2.7 package agreed.** Development groups A (Plan Setup, Plan Results, SCRUM-1369, 1368 and 1371), B (Map, Route check, conditions, feedback, print and messages, SCRUM-1207 and 758), C (SCRUM-1384, 1315 and one refactor slot), and D (non-coding work during the freeze: SCRUM-1372, 1388, 1411, 1414, 1416 and 1413). The manual package has 19 keys, with carried keys SCRUM-1103 and SCRUM-1104 first. The key list is reviewed again after the marks and waypoints design. | 2026-12-27 | SCRUM-1345; this page |
| 10 | **Course marks and sailed waypoints are two objects.** Course marks are the minimum course, with rounding-side symbols and numbers, not connected on the chart, and movable by the user. Waypoints are deflection points along the sailed track (tack, gybe, possibly sail change) with symbols; the track connects them. Moving a waypoint makes it a hard point the route must pass through, and the plan is solved again. A 5-point design ticket (SCRUM-1417) settles the model, symbols, generated versus hard waypoints, data model, route check, exports and test impact before implementation tickets are created. | 2026-12-27 | SCRUM-1417 |
| 11 | **Round plan.** Gap through Tuesday 29 December (Pacific). The round opens on Wednesday 30 December when the pre-flight passes and the build is frozen. Testing runs to Sunday 3 January, about one week. The owner may start with the UX work and use a planned mid-increment unfreeze if development is late. (The mid-increment lift may not be needed if the testing branch is agreed; see Open issues.) | 2026-12-27 | SCRUM-1345; this page |
| 12 | **Course marks and sailed waypoints: owner answers.** Red triangle = round to port; green square = round to starboard. Every course mark is rounded in order, with waypoints as hard points between them. The planner minimizes elapsed time from start to finish for the boat, with the weather changing along the route. Initial condition: the user selects a loaded course (marks only), a boat and a start time. The plan has a first waypoint somewhere behind the start line, and waypoints at tacks, gybes and sail changes, connected by track lines. The user can move one or more waypoints; before the replan the system asks "Replan through these (highlighted on screen) waypoints (yes or no)". If yes, it replans through them as hard points for shortest elapsed time. A user-moved waypoint gets a glyph and a lock; right-click unchecks "user moved waypoint" so the planner can move it again. Moving a mark changes the course definition; moving a waypoint changes the plan only. Start and finish symbols depend on the course and need a check on real courses. Sailed-track import uses the GPX track; GPX waypoint items map to marks. | 2026-12-27 | SCRUM-1417; this page |
| 13 | **SCRUM-1417 in 0.2.7 and data work in parallel.** SCRUM-1417 stays a design ticket; implementation child tickets (8 points or less) come after the owner agrees the design. The owner wants the change in 0.2.7, using the testing branch. SCRUM-1369 and the other 0.2.7 data work do not wait for SCRUM-1417: 1369 adds stations and depth boxes and changes no planning logic, so it can run in parallel. Data preparation can sit with `0.2.7-other`; files under `apps/api/app/data/` are on the dev chat's ownership list and count as coding. | 2026-12-27 | SCRUM-1417, SCRUM-1369; this page |

## Open issues

| Issue | State | Owner | Next step |
| --- | --- | --- | --- |
| Coding during the freeze | Owner proposes a testing branch; agent will reply with the gaps and a recommendation. No rule change yet. | Owner and agent | Confirm the model before the round opens; then change the rule, `scripts/freeze.py` and the freeze record. |
| Mid-increment freeze lift for 0.2.7 | Open, and likely not needed: with a testing branch, `develop` stays open and the round tests the frozen test branch. | Owner and agent | Confirm with the testing branch decision. |
| Round open date | Target Wednesday 30 December, when the pre-flight passes. Past Tuesday 29 December close of business leaves less testing time. | Agent and owner | Run the pre-flight and record the freeze build. |
| Course marks and waypoints design | SCRUM-1417 open, high priority. Owner answers 1 to 8 are recorded in decision 12. Still open: start and finish on real courses, the data model, route check attachment and "Move waypoint", exports, and the manual-test impact. The owner asked for context on route check and export. | Owner and agent | Start the design, agree it, then create the child tickets. |
| SCRUM-1417 timing in 0.2.7 | The owner wants the change in 0.2.7. The design is not done yet, so the code cannot be in the frozen build on Wednesday 30 December unless it lands before the freeze or is cherry-picked to the test branch by agreement. | Owner and agent | Agree the design on 28 or 29 December and decide: land before the freeze, cherry-pick, or 0.2.8. |
| SCRUM-1369 parallel work and ownership | 1369 can run in parallel with SCRUM-1417. Data preparation can go to `0.2.7-other`; the data files under `apps/api/app/data/` need the dev chat or an ownership change. To be tested in 0.2.7, the files must be in the frozen build or an agreed cherry-pick. | Owner and agent | Confirm who does the preparation and whether 1369 lands before the freeze. |
| Testing strategy after the new marks and waypoints model | Open. Several keys and steps assume one list of waypoints. | Agent and `0.2.7-mt` | Review the 19-key package after SCRUM-1417 is agreed. |
| End-of-iteration goals discussion | Agreed to discuss beside the retrospective. | Owner and agent | Put it on the round-close ticket. |
| Rules budget and slimming | Local budget rises to 18,000 on SCRUM-1413; slimming is SCRUM-1416. | Agent | Land SCRUM-1413 and SCRUM-1416. |
| Pre-flight before the round opens | SCRUM-1411 (data) and SCRUM-1414 (steps) must pass before the first key. | Agent and `0.2.7-mt` | Build and run both. |
| UX mock-up reviews | At least the top three screens need an owner review and produce 0.2.8 tickets. | Owner and `0.2.7-ux` | Continue in the agreed order. |

## Coding during the freeze — testing branch (owner proposal, 2026-12-27)

Owner proposal: at the freeze, cut a testing branch. The tester tests on that branch. Test script
and data fixes go to the test branch and to `develop`. Coding changes are cherry-picked into the
test branch after agreement. Both streams work in parallel.

What it gives: `develop` takes coding pull requests during the round after the gates pass, so no
pull request is held, and the round tests one named branch. The mid-round lift is then not needed.

What to settle:

1. **The cut releases the test branch.** The cut merges the test branch to `master` and tags it,
   not `develop`. Then merge the test branch back into `develop` so no fix is lost, and delete it.
   Code merged to `develop` during the round ships in the next version.
2. **Non-coding fixes follow both.** A docs or test fix merged to `develop` during the round must
   also reach the test branch, or the released `master` misses it. Simplest rule: apply the fix to
   `develop` first, then cherry-pick it to the test branch.
3. **Agreed coding cherry-picks change the tested hash.** Each cherry-pick makes a new build on the
   test branch, and earlier keys were tested on the old hash. Keep the present exception
   discipline: one coding cherry-pick per round unless the owner says more, only for a finding that
   blocks a key or fixes a tested screen, affected keys re-run, and record the new hash in
   `docs/freeze.json` and the master ticket.
4. **Fix path.** A code finding is fixed on a branch from `develop`, merged to `develop` after the
   gates, then cherry-picked to the test branch after the owner agrees. One source of truth.
5. **Freeze check changes.** `scripts/freeze.py check` stops refusing coding pull requests to
   `develop`; it guards the test branch instead (no coding there without the `freeze-exception`
   label or an agreed cherry-pick). `docs/freeze.json` names the test branch and its commit. The
   tester resets to the recorded branch commit.
6. **The develop deploy differs.** `develop` may serve newer code than the tested build. The tester
   uses the recorded test branch build; the develop site is not a test target.
7. **Gates on the test branch.** `rules check` and the data checks run on pull requests to the test
   branch too.
8. **Short life.** One test branch per round, cut at the round open or freeze and deleted at the
   cut. The next round cuts its own branch from the new frozen commit on `develop`.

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
