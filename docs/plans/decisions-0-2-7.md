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
| 11 | **Round plan.** Gap through Tuesday 29 December (Pacific). The round opens on Wednesday 30 December when the pre-flight passes and the build is frozen. Testing runs to Sunday 3 January, about one week. The owner may start with the UX work and use a planned mid-increment unfreeze if development is late. | 2026-12-27 | SCRUM-1345; this page |

## Open issues

| Issue | State | Owner | Next step |
| --- | --- | --- | --- |
| Coding during the freeze | Open. Options below; no rule change yet. | Owner and agent | Choose an option before the round opens. |
| Mid-increment freeze lift for 0.2.7 | Open. A lift falls near New Year's Day in this round. | Owner and agent | Decide whether to lift, and on which day. |
| Round open date | Target Wednesday 30 December, when the pre-flight passes. Past Tuesday 29 December close of business leaves less testing time. | Agent and owner | Run the pre-flight and record the freeze build. |
| Course marks and waypoints design | SCRUM-1417 open, high priority. Answers needed on symbols and colours, rounding sides, generated and hard waypoints, data model, route check, exports and the GPX mapping. | Owner and agent | Agree the design and the child ticket breakdown. |
| Testing strategy after the new marks and waypoints model | Open. Several keys and steps assume one list of waypoints. | Agent and `0.2.7-mt` | Review the 19-key package after SCRUM-1417 is agreed. |
| End-of-iteration goals discussion | Agreed to discuss beside the retrospective. | Owner and agent | Put it on the round-close ticket. |
| Rules budget and slimming | Local budget rises to 18,000 on SCRUM-1413; slimming is SCRUM-1416. | Agent | Land SCRUM-1413 and SCRUM-1416. |
| Pre-flight before the round opens | SCRUM-1411 (data) and SCRUM-1414 (steps) must pass before the first key. | Agent and `0.2.7-mt` | Build and run both. |
| UX mock-up reviews | At least the top three screens need an owner review and produce 0.2.8 tickets. | Owner and `0.2.7-ux` | Continue in the agreed order. |

## Coding during the freeze — options to discuss

1. **Freeze the tested build, let `develop` move (recommended for a pilot).** The round still tests
   one fixed build hash and the cut releases that hash. Coding pull requests merge into `develop`
   during the round after the gates pass, so dev works in parallel and no pull requests are held.
   Code merged during the round is tested in the next round. The cut must build from the frozen
   commit rather than the head of `develop`, and a finding against the tested build still needs the
   one round exception. Needs a rule change and a check in the release script.
2. **Mid-round lift.** Keep the present freeze for the first part of the round. On a named day the
   freeze lifts, held pull requests merge, and the remaining keys test a second build. Earlier keys
   stay recorded against the first build. Simple to explain, but one round then has two builds, and
   regression testing of earlier keys is weaker.
3. **Keep the freeze and use held pull requests.** No rule change; the dev chat rebases the held
   pull requests mid-week and after conflicting docs merges, and merges them after the cut. This is
   the current rule. It costs merge debt at the cut.

## Course marks and waypoints — questions to settle

1. Which marks carry a rounding side, how the start and finish are shown, and the exact colours,
   shapes and numbers. (The proposal names a red triangle and a green square; confirm which is round
   to port and which is round to starboard.)
2. How marks and waypoints interleave: every course mark rounded in order, with waypoints as hard
   points between them.
3. Which waypoints the plan generates (tack, gybe, sail change) and how the user locks one by
   moving or adding it, and releases it again.
4. What moving a course mark changes (the course definition) against what moving a waypoint changes
   (a new plan).
5. The data model for course marks and waypoints, what a saved plan stores, and how GPX import maps
   to both.
6. How route check findings attach to a mark or a waypoint, and what "Move waypoint" does.
7. What the track, marks list, GPX, CSV and PDF show.
8. Which manual keys, steps and data sets change or retire.
