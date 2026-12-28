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
| 9 | **0.2.7 package agreed.** Development groups A (Plan Setup, Plan Results, SCRUM-1369, 1368 and 1371), B (Map, Route check, conditions, feedback, print and messages, SCRUM-1207 and 758), C (SCRUM-1384, 1315 and one refactor slot), and D (non-coding work during the freeze: SCRUM-1372, 1388, 1411, 1414, 1416 and 1413). The manual package has 19 keys, with carried keys SCRUM-1103 and SCRUM-1104 first. The key list is reviewed again after the marks and waypoints design. | 2026-12-27 | SCRUM-1345; this page |
| 10 | **Course marks and sailed waypoints are two objects.** Course marks are the minimum course, with rounding-side symbols and numbers, not connected on the chart, and movable by the user. Waypoints are deflection points along the sailed track (tack, gybe, possibly sail change) with symbols; the track connects them. Moving a waypoint makes it a hard point the route must pass through, and the plan is solved again. A 5-point design ticket (SCRUM-1417) settles the model, symbols, generated versus hard waypoints, data model, route check, exports and test impact before implementation tickets are created. | 2026-12-27 | SCRUM-1417 |
| 11 | **Round plan.** Gap through Tuesday 29 December (Pacific). The round opens on Wednesday 30 December when the pre-flight passes and the build is frozen. Testing runs to Sunday 3 January, about one week. The owner may start with the UX work and use a planned mid-increment unfreeze if development is late. (The mid-increment lift may not be needed if the testing branch is agreed; see Open issues.) | 2026-12-27 | SCRUM-1345; this page |
| 12 | **Course marks and sailed waypoints: owner answers.** Red triangle = round to port; green square = round to starboard. Every course mark is rounded in order, with waypoints as hard points between them. The planner minimizes elapsed time from start to finish for the boat, with the weather changing along the route. Initial condition: the user selects a loaded course (marks only), a boat and a start time. The plan has a first waypoint somewhere behind the start line, and waypoints at tacks, gybes and sail changes, connected by track lines. The user can move one or more waypoints; before the replan the system asks "Replan through these (highlighted on screen) waypoints (yes or no)". If yes, it replans through them as hard points for shortest elapsed time. A user-moved waypoint gets a glyph and a lock; right-click unchecks "user moved waypoint" so the planner can move it again. Moving a mark changes the course definition; moving a waypoint changes the plan only. Start and finish symbols depend on the course and need a check on real courses. Sailed-track import uses the GPX track; GPX waypoint items map to marks. | 2026-12-27 | SCRUM-1417; this page |
| 13 | **SCRUM-1417 in 0.2.7 and data work in parallel.** SCRUM-1417 stays a design ticket; implementation child tickets (8 points or less) come after the owner agrees the design. The owner wants the change in 0.2.7, using the testing branch. SCRUM-1369 and the other 0.2.7 data work do not wait for SCRUM-1417: 1369 adds stations and depth boxes and changes no planning logic, so it can run in parallel. Data preparation can sit with `0.2.7-other`; files under `apps/api/app/data/` are on the dev chat's ownership list and count as coding. | 2026-12-27 | SCRUM-1417, SCRUM-1369; this page |
| 14 | **Branching with a testing branch; `master` out of the flow.** The branches are `develop` (trunk), feature branches and one testing branch per round (`testing/<version>`, for example `testing/0.2.7`). `master` is not used until user-facing deployment is near; the branch stays as an old snapshot. Feature branches merge to `develop` and are deleted. At the round open the agent cuts `testing/<version>` from the frozen `develop` commit and records the round, `VERSION`, commit and branch in `docs/freeze.json`; `develop` stays open for code. Doc, data, step and test fixes: feature branch to `develop`, merge, then the same change into the testing branch (pull request), merge, delete the feature branch. A blocker code fix follows the same path, but the cherry-pick to the testing branch needs the owner's agreement in chat; the pull request carries `freeze-exception`, the new commit goes into `docs/freeze.json` and the master test ticket, and affected keys re-run. At the cut a release pull request into the testing branch sets `VERSION`, the notes with the `Review:` line and clears `docs/freeze.json`; the agent tags `v<version>-<sha>` on that commit, merges the testing branch into `develop` (this brings the version, notes and cleared freeze record to `develop`), and deletes the testing branch, or keeps it about a day if a bug must be re-tested. `./dev reset` follows the branch in `docs/freeze.json` (or `develop` when no round is open). | 2026-12-27 | SCRUM-1413; this page |
| 15 | **The dev chat is a trusted advisor and an execution machine.** The role spans both ends and changes with the situation. The agent may pause a topic and ask "why are we doing this" or "what is the use case". It may also carry agreed work through to done. The owner decides. Both aim for efficient and effective collaboration: shared goals, little friction, predictable results. | 2026-12-28 | SCRUM-1345; this page |
| 16 | **Topic loop and chat start pack.** We converge one topic at a time until agreement. The agent then writes the execution block, the owner confirms it, and the agent executes all steps without the owner: branches, pull requests, checks, merges, ticket comments and this log. The owner is released and is needed only for a decision, an agreed cherry-pick or a failed check. New topics wait until the block ends. Each new chat starts from a short start pack named at wrap-up: `docs/chat-ownership.md`, the last decision log, the latest retrospective, the iteration package page, `docs/freeze.json` and the chat's open-items table. The agent reads them, posts a short state summary and waits for the first topic. | 2026-12-28 | SCRUM-1345; [chat-ownership.md](../chat-ownership.md), [chat-wrapup.md](../chat-wrapup.md) |

## Open issues

| Issue | State | Owner | Next step |
| --- | --- | --- | --- |
| Coding during the freeze | Settled (decision 14): testing branch, `master` out of the flow. | Owner and agent | Land the rules and tooling in SCRUM-1413 before the round opens. |
| Mid-increment freeze lift for 0.2.7 | Not needed: `develop` stays open and the round tests `testing/0.2.7`. | Owner and agent | Close when SCRUM-1413 lands. |
| `./dev reset` under the testing branch | Agreed: reset follows the branch in `docs/freeze.json`, or `develop` when no round is open. The start block and the steps keep `./dev reset`. | Agent | Change in SCRUM-1413 with the start block, the recorded-check line and the tests. |
| Round open date | Target Wednesday 30 December, when the pre-flight passes. Past Tuesday 29 December close of business leaves less testing time. | Agent and owner | Run the pre-flight and record the freeze build. |
| Course marks and waypoints design | SCRUM-1417 open, high priority. Owner answers 1 to 8 are recorded in decision 12. Still open: start and finish on real courses, the data model, route check attachment and "Move waypoint", exports, and the manual-test impact. The owner asked for context on route check and export. | Owner and agent | Start the design, agree it, then create the child tickets. |
| SCRUM-1417 timing in 0.2.7 | The owner wants the change in 0.2.7. The design is not done yet, so the code cannot be in the frozen build on Wednesday 30 December unless it lands before the freeze or is cherry-picked to the testing branch by agreement. | Owner and agent | Agree the design on 28 or 29 December and decide: land before the freeze, cherry-pick, or 0.2.8. |
| SCRUM-1369 parallel work and ownership | 1369 can run in parallel with SCRUM-1417. Data preparation can go to `0.2.7-other`; the data files under `apps/api/app/data/` need the dev chat or an ownership change. To be tested in 0.2.7, the files must be in the frozen build or an agreed cherry-pick. | Owner and agent | Confirm who does the preparation and whether 1369 lands before the freeze. |
| Testing strategy after the new marks and waypoints model | Open. Several keys and steps assume one list of waypoints. | Agent and `0.2.7-mt` | Review the 19-key package after SCRUM-1417 is agreed. |
| End-of-iteration goals discussion | Agreed to discuss beside the retrospective. | Owner and agent | Put it on the round-close ticket. |
| Rules budget and slimming | Local budget rises to 18,000 on SCRUM-1413; slimming is SCRUM-1416. | Agent | Land SCRUM-1413 and SCRUM-1416. |
| Pre-flight before the round opens | SCRUM-1411 (data) and SCRUM-1414 (steps) must pass before the first key. | Agent and `0.2.7-mt` | Build and run both. |
| UX mock-up reviews | At least the top three screens need an owner review and produce 0.2.8 tickets. | Owner and `0.2.7-ux` | Continue in the agreed order. |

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
