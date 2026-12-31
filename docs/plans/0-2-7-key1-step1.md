# 0.2.7 key 1 step 1 — findings, decisions and open items

- **Recorded:** 2026-12-30, by the agent from the 0.2.7 manual round chat on
  [SCRUM-1434](https://nehes.atlassian.net/browse/SCRUM-1434) (step 1 of section SCRUM-1420).
- **Round:** 0.2.7, master test ticket
  [SCRUM-1436](https://nehes.atlassian.net/browse/SCRUM-1436), build `0.2.6-3b407ab` on
  `testing/0.2.7`. Key 1 is SCRUM-1434 (section SCRUM-1420).
- **Status:** working note for the round. Tester step 1 result: ⚠️. Follow-ups opened on
  30 December 2026: [SCRUM-1479](https://nehes.atlassian.net/browse/SCRUM-1479) (router upwind edge)
  and [SCRUM-1480](https://nehes.atlassian.net/browse/SCRUM-1480) (Plan Results layout and copy).
  The owner answers to the design questions (items 1, 5, 6 and 7) are recorded on
  30 December 2026 in [key1-step1-review-answers-0-2-7.md](../key1-step1-review-answers-0-2-7.md)
  and decision 19 of the decision log; follow-ups opened for 0.2.8:
  [SCRUM-1485](https://nehes.atlassian.net/browse/SCRUM-1485),
  [SCRUM-1484](https://nehes.atlassian.net/browse/SCRUM-1484) and
  [SCRUM-1483](https://nehes.atlassian.net/browse/SCRUM-1483). The tester started step 2 on
  30 December 2026 and closed SCRUM-1434 as Done.

## Step 1 result on the build

**Held:** 3 legs for 4 marks (`M01 → M02`, `M02 → M03`, `M03 → M04`), mark names beneath each leg;
plan waypoints are `WP01` (start behind the start line) and `WP02`/`WP03` (sail changes at South
and East), no waypoint at Finish, no leg or mark uses `WP`; marks show `Mnn` symbols and waypoints
show `WPnn` circles on the chart; no plan-model note above the plan; **Show inputs** lists no Route
line.

**Did not hold:** leg 2 shows TWA 8.8° in 6.5 kn of wind — about 9° off the bow — and the plan
shows no tack. This is a planner finding (see topic 2). The finish mark sits at the top of the
chart behind the **Conditions** card (SCRUM-1457 framing, key 2).

**Step wording fixes agreed (for `docs/manual-checks.md`, section SCRUM-1420):** say that waypoints
are the circles with `WPnn` ids and marks are the `Mnn` symbols; make the tack/gybe wording
conditional; read positions from the **CSV** or **Planned route** in the **Download** pulldown or the **Plan waypoints** table
in the print; run the **Show inputs** check before closing the drawer; say "no mark uses `WP` or
`W`". Screenshot attached to SCRUM-1434 (Plan Results after **Plan the route**,
`san-juan-offshore`, 1440 × 900).

## Topics and decisions

| # | Topic | Decision | Where it goes |
| --- | --- | --- | --- |
| 1 | Marks vs waypoints: what the test shows | The test shows sailing a course, not sailing point to point. A **mark** is a course constraint (rounded on a side, or a start, finish or log line); a **waypoint** is a point on the plan's track. On this course the marks are `M01`..`M04` and the waypoints are `WP01`..`WP03`; the plan's `WP02`/`WP03` are sail changes, not marks. Step 1 wording is fixed so the two terms cannot be swapped; the chart was right. Tester accepted on 30 December 2026 and holds judgement until later testing shows the app knows the two apart. | `docs/manual-checks.md` SCRUM-1420 step 1 wording fix |
| 2 | Tack and gybe on leg 2 | Real planner finding. The `J/120 - Generic` polar covers TWA 52° to 150°; at TWA 8.8° the table has no data. The router prices a heading inside the upwind edge at the edge speed (`route_geometry._ground_vector` → `PolarTable.speed`), so the search can point straight into the wind at the 52° speed and never tack. Reproduced on the recorded `san-juan-offshore` data: leg 2 starts at 3.9° TWA, track points go down to 2.75° TWA, manoeuvres are empty and no "needs a tack" warning is raised on a routed leg. A boat cannot hold 8.8° TWA: the router must refuse headings below the polar's smallest TWA (or tack), so tacks and gybe waypoints appear. | Follow-up ticket [SCRUM-1479](https://nehes.atlassian.net/browse/SCRUM-1479) opened 30 December 2026: Router MVP, fix 0.2.7, 3 points, Relates SCRUM-1434, SCRUM-1418 and SCRUM-1417. Owner confirmed on 30 December 2026: fix 0.2.7, with `freeze-exception` and a cherry-pick to `testing/0.2.7`. Code work starts when the owner says `implement SCRUM-1479`. SCRUM-1418 step 1 expects `Tacks 0, Gybes 0` and changes with the fix. |
| 3 | "No leg or mark uses WP" | Wording fix: a mark never uses `WP` or `W`. | SCRUM-1420 step 1 wording fix |
| 4 | Exact positions | Accepted: read positions from the GPX, CSV or the printed **Plan waypoints** table, not from hard-coded latitude and longitude. | SCRUM-1420 step 1 wording fix |
| 5 | Finish | Finish is the mark `M04`, with no waypoint. The finish mark hidden under the **Conditions** card is a chart framing check in key 2 (SCRUM-1457). | Key 2 (SCRUM-1472) |
| 6 | Show inputs | Accepted: check **Show inputs** before closing the drawer. | SCRUM-1420 step 1 wording fix |
| 7 | Design decisions for the owner (items 1, 5, 6, 7 of the tester's notes) | Answered on 30 December 2026 in the `0.2.7-dev` chat; see [key1-step1-review-answers-0-2-7.md](../key1-step1-review-answers-0-2-7.md) and decision 19. Item 1: chart rounding curve, [SCRUM-1485](https://nehes.atlassian.net/browse/SCRUM-1485) (UX MVP, 0.2.8, 2 points). Item 5: compact Route check line when clean, review request on [SCRUM-1399](https://nehes.atlassian.net/browse/SCRUM-1399); the implementation ticket comes from that review. Item 6: one-line Conditions card, expanded on request, [SCRUM-1483](https://nehes.atlassian.net/browse/SCRUM-1483) (screen review, 0.2.8, 3 points). Item 7: crew times, sails on board and boat performance values in Show inputs and the snapshot, [SCRUM-1484](https://nehes.atlassian.net/browse/SCRUM-1484) (0.2.8, 3 points). Owner confirmed on 31 December 2026 that items 1, 5, 6 and 7 and the SCRUM-1487 design answer are resolved through the dev agent; SCRUM-1485 was widened the same day to the rounding as part of the track, in the side colour, 3 points (decision 24). | [key1-step1-review-answers-0-2-7.md](../key1-step1-review-answers-0-2-7.md); [decisions-0-2-7.md](decisions-0-2-7.md) |
| 8 | Plan Results layout and copy (tester's items 2, 3, 4, 8–14) | Agreed as one follow-up UX ticket: plan provenance under **Plan basis** or an expandable; **Locate me** in the top bar beside **Search a place**; track point to point and a course that needs a tack; expandable legend for all symbols (marks, waypoints, sail changes, broken or estimated track); one-line schedule warning with **More**; drop mark names from the **Leg** column; warning blocks as expandables or an algorithm section; sticky table header; **Close** beside **Print plan**; bottom button group **Export / Print**, **Save**, **Close**. Tester agreed. Opened as [SCRUM-1480](https://nehes.atlassian.net/browse/SCRUM-1480) on 30 December 2026: UX MVP, fix 0.2.8, 5 points, Relates SCRUM-1434. |
| 9 | Plan Setup icon and text order (item 15) | Settled on 2026-12-28 in the Map screen review: **Plan Setup** is the clipboard icon then the word `Plan Setup`; at 520 px the icon only. **Plan Results** is the icon only. The build matches the agreed order. | Closed; `docs/map-screen-review-questions.md` |
| 10 | Map picker (item 16) | Closed: the weather model picker is disabled on purpose (`MODEL_NOT_WIRED`); the map picker chooses the chart source. | Closed |
| 11 | Step 1 mark and comment | Tester marks step 1 ⚠️ and adds the step comment supplied in chat. Do not reload the steps into SCRUM-1434: `./dev steps` replaces the description and loses the tester's marks. The wording fixes live in `docs/manual-checks.md` for the next round and the comment records them for this ticket. | SCRUM-1434 description and comment |
| 12 | Saved plans card: delete confirmation layout and Save twice (step 2) | Pressing **Save this plan** twice with no change saves two plans with the same name and data. With **Delete** pressed on a plan, the confirmation message and its two buttons sit beside the plan name in one row, so at a narrow drawer width the plan name and details shrink to one word per line. Agreed layout: the plan name and details keep full width above, with the message and its two buttons in a row below, wrapped as needed; a second Save with no change makes no new copy. Also step 2 now reloads the page before opening the saved plan, so the test shows the saved copy reloads. | Follow-up ticket [SCRUM-1486](https://nehes.atlassian.net/browse/SCRUM-1486) opened 30 December 2026: UX MVP, fix 0.2.8, 3 points, Relates SCRUM-1434. Screenshot attached to SCRUM-1434. Tester's step 2 comment (30 December 2026): "⚠️ 2026-12-30_12-31-27.png - delete confirmation wraps in first cell - should be placed over delete warning text and buttons and wrapped as needed - SCRUM-1486". |
| 13 | Planning-model note on an older saved plan (step 3) | The API returns `model_note` for a plan saved under an older model; it now names version 4 and the areas that changed, including `tack/gybe penalty`. The web page does not show the field, so the opened plan shows no note. The step 3 expected text was also stale (version 3); fixed to version 4 in `docs/manual-checks.md`. Owner question: is the note a modal? Recommendation: no modal; an inline note at the top of Plan Results. | Follow-up ticket [SCRUM-1487](https://nehes.atlassian.net/browse/SCRUM-1487) opened 30 December 2026: UX MVP, fix 0.2.8, 2 points, Relates SCRUM-1434. Step 3 expected text fixed under SCRUM-1436. |

## Which round keys test tack and gybe

No key in the 0.2.7 round is blocked by the missing fix. The keys that read tacks or gybes:

- **Key 7, SCRUM-1435 (SCRUM-1418)** is the tack and gybe key. Step 1 expects `Tacks 0, Gybes 0`,
  which the bug satisfies today, so the key would pass wrongly without the fix; step 3 names tack and
  gybe waypoint kinds in the print table. Its step 1 changes when the fix lands.
- **Key 8, SCRUM-1433 (SCRUM-1423)** step 4 checks the key names the waypoint circle for a tack or
  gybe. It does not count tacks.
- **Key 12, SCRUM-1445 (SCRUM-1424)** checks the Plan waypoints table in the print and exports, whose
  rows include the tacks, gybes or sail changes the plan made. It does not require a tack.
- Key 1 (SCRUM-1434, already tested) and key 9 (SCRUM-1438) use the same route; their steps do not
  assert a tack count.

With the fix in the build, key 7 (row 7) has not run yet, so no retest is needed; update its step 1
before it starts. Keys already tested on the round build keep their results.

## Open items

| Item | Owner | Next step |
| --- | --- | --- |
| Router upwind edge: a heading inside the polar's smallest TWA is priced at the edge speed, so upwind legs show no tacks | Agent | Settled 30 December 2026: 0.2.7 fix with `freeze-exception`; SCRUM-1479. Fix on `develop`, PR, then cherry-pick to `testing/0.2.7` with label `freeze-exception`; record the commit in `docs/freeze.json` and SCRUM-1436. Start when the owner says `implement SCRUM-1479`. |
| SCRUM-1420 step 1 wording fixes | Agent | Edit `docs/manual-checks.md` (section SCRUM-1420), PR to `develop`; check with `./dev preflight --round SCRUM-1436`. Do not merge into `testing/0.2.7` during the round. |
| Plan Results layout and copy follow-up ticket | Agent | SCRUM-1480 opened (UX MVP, fix 0.2.8, 5 points). |
| Owner design questions 1, 5, 6, 7 | Agent | Answered 30 December 2026; tickets opened: SCRUM-1483, SCRUM-1484, SCRUM-1485 (0.2.8), and the review request on SCRUM-1399. Owner confirmed 31 December 2026: resolved through the dev agent (decision 24). |
| SCRUM-1418 step 1 expectation `Tacks 0, Gybes 0` | Agent | Update that expected result, and any test that pins the routed `san-juan-offshore` waypoints, when SCRUM-1479 lands. |
| Key 2 (SCRUM-1472, section SCRUM-1457) chart framing | Tester | Check that the finish mark and the track end are visible with the **Conditions** card open. |
| Saved plans card: delete confirmation layout and Save twice | Agent | SCRUM-1486 opened (UX MVP, fix 0.2.8, 3 points, Relates SCRUM-1434). Do not implement until the owner says `implement SCRUM-1486`. |
| Planning-model note not shown on an opened older saved plan (step 3) | Owner and agent | Follow-up ticket [SCRUM-1487](https://nehes.atlassian.net/browse/SCRUM-1487) opened 30 December 2026: UX MVP, fix 0.2.8, 2 points, Relates SCRUM-1434. The API returns `model_note`; the web page does not show it. Owner question: a modal or an inline note; recommendation is an inline note at the top of Plan Results. No code until the owner says `implement SCRUM-1487`. |
| Master table row 1 spawned tickets | Agent | Add SCRUM-1479, SCRUM-1480, SCRUM-1486 and SCRUM-1487 to the spawned ticket(s) cell when SCRUM-1434's result comment and marks are in. |
