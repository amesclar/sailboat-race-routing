# 0.2.7 key 1 step 1: owner answers to the design questions (SCRUM-1434)

Review sheet for the tester's items 1, 5, 6 and 7 from step 1 of key 1 (SCRUM-1434, section
SCRUM-1420) on build `0.2.6-3b407ab` (`testing/0.2.7`). The findings and the rest of the note are
in [plans/0-2-7-key1-step1.md](plans/0-2-7-key1-step1.md). Owner answers were recorded in the
`0.2.7-dev` chat on 30 December 2026 and in the decision log
([plans/decisions-0-2-7.md](plans/decisions-0-2-7.md), decision 19).

| # | Part | What the build shows | Recommendation | Your answer |
| --- | --- | --- | --- | --- |
| 1 | Marks and waypoints on the chart | On `san-juan-offshore` the track line looks like it goes through marks M02 and M03, and M04 has no waypoint. The planner already rounds each mark at `ROUNDING_GAP_NM = 0.02` nm (about 37 m, about 3 px at the chart zoom); the mark symbol hides the gap. Marks are course constraints (rounded on a side); waypoints are points the track passes through (start, tack, gybe, sail change, user moved). | Keep the model. Do not add a waypoint at each mark. Draw a small rounding curve around each rounded mark on its rounding side, with the mark symbol above the track line. UX MVP, 2 points, 0.2.8. | **Agreed 30 December 2026.** Opened as [SCRUM-1485](https://nehes.atlassian.net/browse/SCRUM-1485) (UX MVP, fix 0.2.8, 2 points, Relates SCRUM-1417 and SCRUM-1434). No change to the planner, the data, the route check or the exports. |
| 5 | Route check card always visible | The Route check card is always open, also on a plan with no blocking findings, and it covers part of the chart. | When the check has no findings, show one compact line only (`Route check · No blocking findings` with a chevron). Open the full card when a finding or a warning exists, or when the user clicks it. UX MVP, 2 points, fits the SCRUM-1399 sign-off. | **Agreed 30 December 2026.** Comment added to [SCRUM-1399](https://nehes.atlassian.net/browse/SCRUM-1399): the UX agent reminds the owner to decide whether the card must always be visible when reviewing the Route check card. The implementation ticket comes from that review. |
| 6 | Conditions card always expanded | The Conditions card is always open at the top right of the chart, and it hides the finish mark M04 (key 2, SCRUM-1457). | Keep the card. At rest show one line (`Conditions at 10:00 · Wind 5.6 kn 072° · Current 0.55 kn`); expand on click; the page remembers the choice. UX MVP, 2 points, 0.2.8. | **Agreed 30 December 2026.** No Conditions mock-up review ticket existed, so [SCRUM-1483](https://nehes.atlassian.net/browse/SCRUM-1483) was created (UX MVP, fix 0.2.8, 3 points): screen review of the Conditions card, including the request to consider collapsed to one line as the default, expand on request, and a check that the card does not cover the finish mark. |
| 7 | Show inputs: more data | The open Show inputs list shows Boat hull, Polar table, Course, Start, Weather model, Sail-change margin and Wind/current/waves. It does not show the crew times, the sails on board or the boat performance values. | Add the crew times (tack/gybe, sail change), the sails on board, and boat performance values (draft, hull, class table) to the open list and to the frozen saved-plan inputs snapshot. UX MVP, 3 points, 0.2.8. | **Agreed 30 December 2026.** Opened as [SCRUM-1484](https://nehes.atlassian.net/browse/SCRUM-1484) (UX MVP, fix 0.2.8, 3 points, Relates SCRUM-1480, SCRUM-1434 and SCRUM-1262). It is its own ticket, not part of SCRUM-1480. An older saved plan that lacks a value reads Not recorded. |

## Other points agreed the same day

| Item | Your answer |
| --- | --- |
| SCRUM-1479 router upwind edge (no tacks on an upwind leg) | **0.2.7 fix with `freeze-exception`** and a cherry-pick to `testing/0.2.7`. Comment added to [SCRUM-1479](https://nehes.atlassian.net/browse/SCRUM-1479); fix version stays 0.2.7. |
| Finish mark under the Conditions card | Key 2 (SCRUM-1472, section SCRUM-1457) runs on build `3b407ab`, so it still sees the cover; the tester records it as a finding on the key 2 ticket. The code change is for 0.2.8 (SCRUM-1483 and its follow-up). |
| 0.2.8 size | 33 open points at 30 December 2026 (12 before, 8 SCRUM-1481 and 1482, 5 SCRUM-1480, 2 SCRUM-1485, 3 SCRUM-1483, 3 SCRUM-1484). The order is agreed at the cut. |
| SCRUM-1095 fix versions | The archived 0.2.5 was removed by the owner in the Jira UI. |
