# Mid-iteration assessment — 0.2.7 (2026-12-30)

- **Recorded:** 2026-12-30, by the owner and the agent (Freebuff), ticket
  [SCRUM-1345](https://nehes.atlassian.net/browse/SCRUM-1345).
- **Status:** snapshot. All figures are measured at the snapshot time and are not updated. Read
  Jira and git for the current state. The tracker stays the plan of record.

## MVP vision

Margaret crew can plan the Round the County race and understand the results without outside
assistance.

## Iteration

- **Iteration:** 0.2.7
- **Date:** AM 30 Dec 2026
- **Span:** AM 27 Dec 2026 to AM 3 Jan 2027 (Sunday)
- **Snapshot time:** 2026-12-30 09:15 PST
- **Snapshot rule:** all figures in this page are a snapshot at the time above. Do not update
  them. Counts appear only in the snapshot block; the other sections point to it.

## Snapshot — 2026-12-30 09:15 PST

| Item | State |
| --- | --- |
| `develop` | `df788cd` |
| `testing/0.2.7` (round build) | `3b407ab`; same app code as `develop` |
| `VERSION` | `0.2.6`; 0.2.7 is not released |
| Freeze record (`docs/freeze.json`) | Round SCRUM-1436 open on `testing/0.2.7`, commit `3b407ab`, opened 2026-12-29, `round_closed: false`. The record names version 0.2.6 because `VERSION` is 0.2.6 until the cut. |
| 0.2.7 tickets with fix version 0.2.7 | 111 in total: 90 dev and process tickets (82 Done, 1 In Review, 1 In Progress, 3 To Do, 3 Won't Do) and 21 manual test tickets (1 Done, 20 To Do; 61 points; master unpointed) |
| 0.2.7 dev Done | 82 tickets, 260 points |
| UX mock-ups and review (epic UX MVP) | SCRUM-1376 Map: Done, reviewed and signed off 28 Dec. SCRUM-1399 Route check: In Review (re-opened 30 Dec). SCRUM-1406 Feedback: In Review (re-opened 29 Dec). SCRUM-1407 Print view: In Review (re-opened 29 Dec). SCRUM-1380 Settings: In Review (re-opened 30 Dec). SCRUM-1447 Quick plan: In Review |
| 0.2.8 fix version | 8 tickets: 2 Done (SCRUM-1448, SCRUM-1459), 1 Duplicate (SCRUM-1470), 5 open (SCRUM-1449, SCRUM-1450, SCRUM-1451, SCRUM-1452, SCRUM-1478; 12 points) |
| Open tickets under the six area epics | 105 tickets, 320 points (UX 54, Iteration 22, Data 13, Router 6, Tooling 7, Validation 2, Platform 1). Manual test tickets in the round are in the Iteration group. |
| Open tickets outside the area epics | 124; the ticket shuffle sent these to the owner for review |
| Master SCRUM-1436 | 20 keys (limit 20); 1 tested (SCRUM-1442 ✅ pass); 19 not run |

## Assessment

Scale: 5 over-achieved; 4 over-achieved with small additions; 3 achieved; 2 miss goal, some work
not complete; 1 big miss; `*` provisional, track just started or blocked.

| track | goal | score | comment |
| --- | --- | --- | --- |
| dev | Plan a Round Whidbey race for a San Juan 24 for 3 January at 10:00 AM. The plan shows tacks, gybes and mark roundings that give the shortest elapsed time. The user may add waypoints to avoid areas that cannot be planned (for example, too shallow). The course marks and the rounding rules are obeyed. | `*` | The 0.2.7 work is in the round build: the 12 re-scoped tickets and the follow-ups from the 0.2.7 test start are merged (see snapshot for the counts). The goal run has no recorded result on the round build at snapshot time; the score stays provisional until the goal run records its result. **MVP check (not scored):** plan a Round the County race for the Margaret crew with archived weather and record pass, fail or gaps. Gaps become top 0.2.8 candidates. |
| ux | Create mock-ups for the remaining screens (SCRUM-1376 Map, SCRUM-1399 Route check, SCRUM-1406 Feedback, SCRUM-1380 Settings, SCRUM-1407 Print view) and complete owner reviews for at least the top three screens. Each sign-off creates the dev tickets for 0.2.8. | 2 | All five mock-ups are made, plus Quick plan (SCRUM-1447). The Map is reviewed and signed off, and its implementation ticket SCRUM-1457 is Done. Route check, Feedback, Print view and Settings wait for the owner review. No 0.2.8 dev ticket is created from these reviews at snapshot time (see snapshot for the 0.2.8 list). The score is 2 at snapshot; it becomes 3 when the top three reviews are signed off and their dev tickets exist. **Reviewed means:** the owner reviewed and signed off, and the sign-off includes the implementation tickets created. A Done ticket without that review does not count and is noted for transition back to In Review. |
| mt | Complete the manual round in master SCRUM-1436, with not more than 20 keys, by AM 3 Jan 2027. | `*` | The round is open on build `3b407ab` and restarted on 29–30 December. See the snapshot: 1 key tested, 19 keys wait. The remaining time is 4 days to AM 3 Jan. Keys 1–14 test the changed work; rows 15–19 are carried unchanged keys. No new key enters 0.2.7. |

### Cut readiness

| Item | State |
| --- | --- |
| Ready for the cut? | No |
| What holds it | 19 keys not run (see snapshot); 4 mock-ups and the Quick plan wait for the owner review; SCRUM-1393 is blocked by the CHS NONNA service (HTTP 503); SCRUM-1315 waits for a fixed pillow release; no 0.2.8 package yet |
| Freeze | Round SCRUM-1436 is open on `testing/0.2.7` at `3b407ab`. A code fix enters that build only after the owner names the ticket in chat as the one exception. The cut clears the record. |
| Next round | 0.2.8 candidates are in Next steps; the package is proposed at the cut |

## Next steps

### 1. Backlog dispositions (proposed; apply after owner approval)

Rule: change the status with a comment. Set the fix version to the delivered version when the
work is delivered, or to the targeted version when work is pending.

| Ticket | Now | Proposal | Reason |
| --- | --- | --- | --- |
| SCRUM-1121 | Bug, To Do, 0.2.7 | Done, fix 0.2.7 | Resolved by SCRUM-1457 (Done) |
| SCRUM-1183 | Bug, To Do, 0.2.7 | Done, fix 0.2.7 | Resolved by SCRUM-1457 (Done) |
| SCRUM-1285 | Router MVP, To Do | Done, fix 0.2.7 | Delivered by SCRUM-1465 (Done): the Route along the water checkbox is removed and the plan always routes over water |
| SCRUM-989 | Router MVP, To Do | Won't Do | Out of date: the checkbox is removed by SCRUM-1465 |
| SCRUM-1070 | In Review, no parent, no fix | Done, fix 0.2.7 | Delivered by SCRUM-1348 (`./dev add-startup` and `--startup` in `scripts/post_steps.py` are in); set parent Tooling MVP and Delivery phase `MVP` if missing |
| SCRUM-1095 | Bug, To Do, 0.2.5 | keep open, fix 0.2.8 | Pending 0.2.8 candidate. Remove the released 0.2.5 value. Check the ticket against the Map layout |
| SCRUM-1315 | Platform MVP, To Do, 0.2.7 | keep open, fix 0.2.8 | Pending: pillow 13.0.0 is the newest release and the CVE has no fix version. The advisory `api gates` stays red. Add a comment that the audit gate waits for a fixed release |
| SCRUM-1393 | Bug, In Progress, 0.2.7 | keep open, add 0.2.8 | Pending: the CHS NONNA WMS answers HTTP 503 "no healthy upstream". The app-side handling is merged. Add a comment and keep 0.2.7 too |
| SCRUM-1116 | Browser tests, To Do | Won't Do | Out of date: SCRUM-1449 records the owner decision of 2026-12-30 for a nightly suite with no pull request trigger |
| SCRUM-1067 | Browser tests, To Do | Won't Do | Out of date: SCRUM-1449 records the owner decision that the nightly suite is not a required check |
| SCRUM-1068, SCRUM-1069 | Browser tests, To Do | keep open, no fix version | Wait for SCRUM-1449 (nightly suite) to be green |
| SCRUM-1344 | Tooling MVP, To Do | keep open | Still valid: the SI/NOR files (`siNorPrompt.ts`, `IntakePanel.tsx`, `extract.py`, `intake.py`) are in the tree. 0.2.8 candidate |
| SCRUM-1426 | Router MVP, To Do, `MVP +1` | keep open, fix 0.2.8 | Pending 0.2.8 candidate; see the GPX item |
| UX follow-ups SCRUM-1173, 1175, 1253, 1254, 1255 and others from the reviews | UX MVP, To Do, no fix | keep open, no fix version yet | Add 0.2.8 after the owner signs off the matching mock-up; the review confirms or adds the implementation tickets |
| 124 open tickets outside the area epics | open | owner review | The ticket shuffle list waits for the owner; no dispositions are proposed here |

### 2. New tickets (proposed; create after owner approval)

1. **GPX export and import granularity — design/spike** (5 points, Router MVP, Delivery phase
   `MVP`, fix 0.2.8 candidate). Download choices: plan with marks and waypoints; sailable route
   plan; course marks only; waypoints only. Import intent: course marks; course waypoints; saved
   plan; sailed route data. Links: `Relates` SCRUM-1417, SCRUM-1426 and the T8 ticket. Then split
   the implementation into tickets of 8 points or less.
2. **T8 — GPX sailed-track import** (3 points, Router MVP, `MVP`, fix 0.2.8 candidate). Decision
   17 moved T8 to 0.2.8 and noted that it has no ticket yet. The GPX design sets the final shape.
3. **Implementation tickets for the open mock-ups** (Settings, Feedback, Print view, Route check,
   Quick plan). The UX chat creates or confirms them when the owner signs off each mock-up. Some
   already exist (for example SCRUM-1173, SCRUM-1175, SCRUM-1253, SCRUM-1254, SCRUM-1255).
4. **Browser tests.** There is no new ticket now: SCRUM-1449 is the nightly suite and SCRUM-1478
   is the test from manual key SCRUM-1442. After the round, pick more manual keys that a browser
   test can cover.

### 3. 0.2.8 candidates (while 0.2.7 testing runs)

- **In 0.2.8 now (12 points open):** SCRUM-1449 nightly browser suite (2), SCRUM-1478 browser
  test from SCRUM-1442 (2), SCRUM-1450 weather model comparison mock-up (3), SCRUM-1451 WRF
  spike (2), SCRUM-1452 blended model spike (3).
- **Owner items:** the GPX design/spike and T8 (new); SCRUM-1426 saved-plan import (5); the
  implementation tickets from the mock-up reviews (for example SCRUM-1173 (5), SCRUM-1175 (2),
  SCRUM-1253 (2), SCRUM-1254 (3), SCRUM-1255 (2)); the Settings, Print view and Quick plan
  tickets as the reviews create them.
- **Carry or pending:** SCRUM-1393 depth overlay (3, blocked by the CHS service); SCRUM-1315
  pillow CVE (1, waits for a fixed release); SCRUM-1095 (2); SCRUM-1344 SI/NOR app code (5).
- **Later, no fix version:** SCRUM-1068 and SCRUM-1069 browser coverage and WebKit; the plan
  snapshot group (SCRUM-1260, 1261, 1263, 1266, 1271); other open UX MVP tickets.

### 4. In-flight changes

- **UX:** SCRUM-1399, 1406, 1407, 1380 and 1447 are In Review. The owner reviews them today or
  tomorrow. The UX chat moves a mock-up to Done only after the owner signs off and the
  implementation tickets exist.
- **MT:** run the 19 remaining keys on build `3b407ab` by AM 3 Jan. No new key enters 0.2.7.
  SCRUM-1121 and SCRUM-1183 need no second key: key SCRUM-1472 tests SCRUM-1457 with both.
  SCRUM-1393 waits for the CHS service; record its state at key SCRUM-1437.
- **Dev:** no new 0.2.7 feature work. 0.2.8 candidates start on branches from `develop`. A code
  change enters the tested build only with the owner's named exception; there is none at
  snapshot time. SCRUM-1315 waits for a fixed pillow release; SCRUM-1393 waits for the CHS
  service.
- **Goals and process:** this change updates `docs/iteration-checklist.md`: the goals review sits
  near iteration end, each dev goal has one scored path and one unscored MVP check, an assessment
  is a snapshot, and a screen review counts only with owner sign-off and implementation tickets.
  Carry the sign-off rule into the rules at wrap-up if the owner wants it binding.

### 5. Decisions agreed on 2026-12-30

| # | Decision | Where it lives |
| --- | --- | --- |
| 1 | **Snapshot rule.** The assessment is a snapshot at its stated time. Its figures are not updated. Counts appear only in the snapshot block. | This page; [iteration-checklist.md](../iteration-checklist.md) |
| 2 | **Track rows.** The table has dev, ux and mt. The `other` row is dropped. | This page |
| 3 | **MVP check (option A).** Each dev goal keeps one scored path and adds one unscored MVP check: plan a Round the County race for the Margaret crew with archived weather, and record pass, fail or gaps. Gaps become top 0.2.8 candidates. | This page; [iteration-checklist.md](../iteration-checklist.md) |
| 4 | **UX reviewed definition.** A screen review or mock-up counts as reviewed when the owner signs off and the sign-off includes the implementation tickets created. A Done ticket without that review does not count and is noted for transition back to In Review. | This page; [iteration-checklist.md](../iteration-checklist.md) |
| 5 | **Goals review near iteration end.** The goals for the next iteration are set in a short goals review at iteration end, before the cut, with the assessment's next steps as input. | [iteration-checklist.md](../iteration-checklist.md) |
| 6 | **Backlog dispositions.** Status change with a comment. Fix version set to the delivered version when delivered, or to the targeted version when pending. | This page |
| 7 | **MT end date.** The 0.2.7 span ends AM 3 Jan 2027 (Sunday). | This page; SCRUM-1345 |
| 8 | **Re-opened mock-ups.** SCRUM-1399 (30 Dec) and SCRUM-1380 (30 Dec) are In Review; SCRUM-1406 and SCRUM-1407 are In Review (owner, 29 Dec). SCRUM-1376 (Map) stays Done. | SCRUM-1399, SCRUM-1380, SCRUM-1406, SCRUM-1407, SCRUM-1376 |
| 9 | **Where this page lives.** `docs/plans/mid-iteration-assessment-0-2-7-2026-12-30.md`, on a branch under SCRUM-1345, indexed in `docs/README.md`. | This page |
