# Screen review — the Route check card, based on use cases (SCRUM-1399)

- **Recorded:** 2026-12-27, by the agent from the `0.2.7-ux` chat,
  [SCRUM-1399](https://nehes.atlassian.net/browse/SCRUM-1399).
- **Status:** review note for the owner's sign-off. Each finding names its use case, its screen,
  and the answer or the follow-up ticket that carries it.
- **Reviewed against:** the accepted mock-ups
  [warning-panel-mockup.html](warning-panel-mockup.html) (SCRUM-1172, accepted 2026-12-16) and
  [waypoint-dialog-mockup.html](waypoint-dialog-mockup.html) (SCRUM-1176), and the screen as built
  on `develop` at `710fa71` (`apps/web/src/ValidationPanel.tsx`, `apps/web/src/validation.ts`,
  `apps/web/src/MarkModal.tsx`, `apps/api/app/constraint_checks.py`).
- **Running notes:** this page and its pull request. Nothing on the screen changes in SCRUM-1399:
  the code work is in SCRUM-1173, SCRUM-1175 and the new follow-up ticket for the waypoint dialog.
- **Blocks:** [SCRUM-1173](https://nehes.atlassian.net/browse/SCRUM-1173) (the Route check cards).
  Relates to SCRUM-1172, SCRUM-1175, SCRUM-1176 and SCRUM-1345.

## The use cases reviewed

The Route check card is read in six use cases. Each finding below names the use case it came from.

| Use case | The crew does | The screen must show |
| --- | --- | --- |
| **UC-1** | Plans a route and reads the panel with **no blocking findings**. | The verdict line counts warnings or reads clear; the clear sentence appears only after a full check; no "no problems" line when land was not checked. |
| **UC-2** | Reads a **blocking finding** and acts: **Move waypoint** or **Accept track break**. | Stop icon beside **Blocking**, a plain sentence, the two actions, and the accepted break with a gap and provisional later legs. |
| **UC-3** | Reads a **warning** and acts: **Move waypoint** or **Acknowledge**. | Warning triangle beside **Warning**, the plain rounding sentence, and both actions. |
| **UC-4** | Opens **More** on a card. | The original blue subject, the API message word for word, the evidence, the position and the code. |
| **UC-5** | Opens the **waypoint dialog** on a mark that has a finding. | A read-only finding block at the top above **Name**, or nothing when the mark has no finding or the report is stale. |
| **UC-6** | Selects a finding in the list or on the chart. | One selection: the list row, the chart marker and the waypoint are visibly the same finding, and look different from unselected markers. |

## What the screen shows today, and the findings

### F1 — The built panel is still the pre-mockup card (UC-1 to UC-4)

- **Screen:** Route check panel, `apps/web/src/ValidationPanel.tsx` as built at `710fa71`.
- **Today:** each row shows the waypoint, the level text, the raw code, the blue subject, the API
  message and a collapsed **Why**. There are no stop or triangle icons, no plain sentence, no
  **Move waypoint**, **Accept track break** or **Acknowledge** button, and **Why** is not renamed
  **More**.
- **Accepted answer:** the four card changes of SCRUM-1172 (icons with the text label kept, plain
  sentence with the depth range, **More** holding the original fields, the actions).
- **Carried by:** [SCRUM-1173](https://nehes.atlassian.net/browse/SCRUM-1173), which is blocked by
  this review. It can start once the owner answers F2, F3 and F4 below.

### F2 — How long an accepted track break lasts (UC-2)

- **Screen:** a blocking card with **Accept track break** pressed.
- **Open in SCRUM-1173:** Option A clears the accepted state when the marks change or a new check
  runs. Option B keeps it while the marks and the course stay the same.
- **Recommended answer (Option A):** the accepted break clears on a mark change or a new check.
  The panel already stands on "Checked on the marks on screen. A mark change needs Check again.",
  and the acceptance belongs to the card pressed. A crew that fixes one shoal should not carry an
  old acceptance into the next check. The accepted break shows as its own state on the card until
  then, so the crew can see what is accepted now.
- **Needs:** owner confirmation.

### F3 — Which blocking codes a track break can accept (UC-2)

- **Screen:** the plan after **Accept track break**; `docs/route-validation.md` and the router's gap
  walk.
- **Facts checked in `apps/api/app/constraint_checks.py` and `constraint_obstacles.py`:** the
  blocking codes are `crosses_land`, `crosses_shoal`, `enters_restricted_area` and
  `mark_not_rounded`. The plan's gap walk (SCRUM-1105, SCRUM-1107) reads the land grid and the
  depth recording, so it names gaps for `crosses_land` and `crosses_shoal`. A restricted area and
  an unrounded mark have no grid cell behind them, so the existing gap state cannot represent
  them without a rule.
- **Answer to settle in SCRUM-1173 before code:** **Accept track break** is drawn on a card whose
  code the plan can show as a gap (`crosses_land`, `crosses_shoal`). For `enters_restricted_area`
  and `mark_not_rounded`, either the router adds a gap reason for the obstacle polygon or the mark,
  or the card offers **Move waypoint** only. Recommended first: **Move waypoint** only for those
  two codes, because the fix is a mark move and no honest gap exists today. This keeps the API
  unchanged for 0.2.7.
- **Needs:** owner confirmation of the rule; SCRUM-1173 does the technical check.

### F4 — Warning card: Acknowledge and how long it lasts (UC-3)

- **Screen:** a warning card; the rounding warning sentence.
- **Accepted answer (SCRUM-1172):** a warning card keeps both **Move waypoint** and
  **Acknowledge**. The rounding sentence stays `Rounding side does not match the chart. Please
  review WP02 and WP03.` for now; the raw code stays in the header as a quiet label.
- **Open question:** the mock-up settles the accepted break's life, not the acknowledged warning's.
  Recommended: **Acknowledge** follows the same rule as F2 — it clears on a mark change or a new
  check — so one rule covers both levels. Warnings never gate a plan or an export.
- **Carried by:** SCRUM-1173, once the owner confirms the rule.

### F5 — More on a card keeps every original field (UC-4)

- **Screen:** an open **More** on a blocking card and on a warning card.
- **Accepted answer:** **Why** is renamed **More**. Opening it shows the blue subject, the API
  message word for word, the evidence, the waypoint position and the code. The closed card keeps
  the waypoint, the level icon, the plain sentence and the actions. Closed by default; nothing
  is removed from the screen, it moves behind **More**. The raw code also moves behind **More**
  (owner review 2026-12-28, O2).
- **Carried by:** SCRUM-1173. No separate decision.

### F6 — The waypoint dialog has no finding block yet, and no ticket builds it (UC-5)

- **Screen:** the mark dialog, `apps/web/src/MarkModal.tsx` as built at `710fa71`.
- **Today:** the dialog has the header, the symbol key under the header and the fields. It shows
  no Route check finding, because `MarkModal.tsx` takes no finding prop. The symbol key is still
  under the header, not above the button bar.
- **Accepted answer (SCRUM-1176):** a read-only finding block at the top under the header and above
  **Name** — level badge with icon, code, the panel's sentence, and the subject and evidence behind
  **Why**; no actions in the block; no block when the mark has no finding; no block when the report
  is stale (recommended in the mock-up, other option: show it with the stale sentence). The symbol
  key moves to the bottom, above the button bar. The block takes the same plain sentence as the
  panel when SCRUM-1173 lands it, so the two screens cannot disagree.
- **Finding:** SCRUM-1176 was the mock-up only. No code ticket carried the dialog work, so the gap
  would have stayed open after SCRUM-1173.
- **Follow-up ticket opened:**
  [SCRUM-1408](https://nehes.atlassian.net/browse/SCRUM-1408) — put the finding block at the top of
  the waypoint dialog and move the symbol key to the bottom. It is blocked by SCRUM-1173 (for the
  shared sentence and the finding the dialog reads), has 3 points and carries 0.2.7.
- **Needs:** owner confirmation of the two mock-up recommendations (no block when the report is
  stale; key at the bottom).

### F7 — The selected ring and the finding markers (UC-6)

- **Screen:** the list row, the waypoint mark and the finding marker on the chart.
- **Today:** the selected row and the selected chart marks use `ring-2 ring-accent`; the owner
  found the ring hard to tell apart from other chart icons and the × and ! markers too small
  (2026-12-16, SCRUM-1175).
- **Answer:** [SCRUM-1175](https://nehes.atlassian.net/browse/SCRUM-1175) already carries the
  bolder ring, the larger markers and keeping one selection model. This review confirms its scope
  and found nothing to add: a row press still selects the finding, flies to it and selects the
  named waypoint; a marker press still selects the row. The selected ring in the card follows
  when SCRUM-1173 redraws the card.
- **Carried by:** SCRUM-1175. No new ticket.

### F8 — Clear, partial and stale states (UC-1)

- **Screen:** the verdict line, the not-checked sentence, the stale line and the gaps line.
- **Checked against the accepted mock-ups and `docs/route-validation.md`:**
  `checked_against: null` never reads as clear — the panel prints the API's own
  `land_not_checked` sentence and lists no "no problems" line; `No blocking findings` appears only
  after a check that included land; the stale line stays under the list after an edit; the missing
  data line sits in the amber status box. None of these changes in SCRUM-1173. The clear verdict
  keeps its green text and the blocking verdict its alert text.
- **Answer:** no change. SCRUM-1173 keeps these lines.

## Owner review, 2026-12-28 (SCRUM-1399 comment 12718)

The owner worked through the six use cases on the mock-up and added three comments on the
cards. The mock-up and this note are updated to match.

### Use-case marks

| Use case | Owner mark | Where it is drawn now |
| --- | --- | --- |
| **UC-1** a plan with no blocking findings | ❌ not covered | Added to [warning-panel-mockup.html](warning-panel-mockup.html) part 7: a clear panel and a warning-only panel, with the words of `docs/route-validation.md`. |
| **UC-2** a blocking finding and its actions | ✅ covered | Part 1; title row updated (O2 below). |
| **UC-3** a warning and its actions | ✅ covered | Part 1; title row updated (O2 below). |
| **UC-4** More closed and open | ✅ covered | Part 1 and part 4; raw code now inside **More** (O2 below). |
| **UC-5** the waypoint dialog with a finding at the top | ❌ not covered | Drawn in [waypoint-dialog-mockup.html](waypoint-dialog-mockup.html) (SCRUM-1176); linked from warning-panel-mockup.html part 9. Code work is in SCRUM-1408. |
| **UC-6** the selected ring and the row on the chart and in the panel | ❌ not covered | Added to warning-panel-mockup.html part 10 as a sketch; SCRUM-1175 sets the final size, ring width and contrast. |

### O1 — The check line at the top of the panel

- **Owner comment:** is `Checked on the marks on screen. A mark change needs Check again.`;
  proposed `Route on screen has been checked. Move waypoint or Accept track break needs Check again`.
- **Agreed answer:** `Route on screen has been checked. Check again after Move waypoint or
  Accept track break.` The words name the two actions that make the check out of date, and
  state the action to take. When a card button becomes **Move WPx**, this general line keeps
  **Move waypoint**.
- **In the mock-up:** part 1, part 5 and part 7. Recorded for SCRUM-1173.

### O2 — The title row

- **Owner comment:** is `WPx <block-warning> <short-error>` then sentence then
  `"Move waypoint" "Accept track break"`, then `More`; proposed
  `WPx <block-warning-icon> "Move WPx" "Accept track break" <long-error>` then `More`.
- **Agreed answer:** the title row holds the waypoint, the level icon alone, **Move WPx** and
  the second action. The plain sentence sits under that row, and **More** follows it. **Move
  waypoint** becomes **Move WPx**, using the card's own waypoint (for example **Move WP02**).
  The raw code moves inside **More**; the level word stays as the icon's accessible name
  (`aria-label` **Blocking** or **Warning**) and in the legend (O3).
- **Change from the 2026-12-16 agreement:** the text label no longer sits beside the icon on
  the card. The legend (O3) now teaches the two icons.
- **In the mock-up:** part 1, part 6 and part 11. Recorded for SCRUM-1173.

### O3 — Do we tell the crew what blocking and warning mean?

- **Owner question:** somewhere, do we tell the user what blocking and warning mean?
- **Answer drawn in the mock-up (part 8):** yes. An **i** button beside the **Route check**
  heading opens a short legend above the verdict line and closes on the second press, on the
  same pattern as the Plan Results legend (SCRUM-1351). Text:
  - **Blocking**: the route crosses land, crosses water too shallow for the boat, enters a
    restricted area, or a mark is not rounded. Move the waypoint, or accept the track break.
  - **Warning**: something to look at. The route does not do what the course says, for example
    the rounding side. A warning does not stop the plan or an export.
- **Needs:** owner agreement on the legend text and on the **i** button place.
- **Carried by:** SCRUM-1173.

## What the review settles

| Part | Decision | Tag |
| --- | --- | --- |
| Check line: `Route on screen has been checked. Check again after Move waypoint or Accept track break.` | Owner proposal 2026-12-28 — O1 | agreed |
| Title row: waypoint, level icon alone, **Move WPx**, second action; plain sentence below; **More**; raw code inside **More** | Owner proposal 2026-12-28 — O2 | agreed |
| **i** legend beside the heading: what blocking and warning mean | Answer drawn 2026-12-28 — O3 | needs agreement (owner) |
| Card layout: plain sentence, actions, **More** | As accepted in SCRUM-1172 on 2026-12-16, title row updated 2026-12-28 | agreed |
| Warning card keeps **Move waypoint** and **Acknowledge**; warnings never gate the plan | As accepted in SCRUM-1172 | agreed |
| **Accept track break** applies only to the card pressed | As accepted in SCRUM-1172 | agreed |
| Accepted break lasts until the marks change or a new check runs (Option A) | Recommended | needs agreement (owner) — F2 |
| Accept track break only where a plan gap exists (`crosses_land`, `crosses_shoal`); restricted area and unrounded mark offer **Move waypoint** only | Recommended | needs agreement (owner) — F3 |
| **Acknowledge** follows the same life rule as the accepted break | Recommended | needs agreement (owner) — F4 |
| **More** holds the subject, API message, evidence, position and code; closed by default | As accepted in SCRUM-1172 | agreed |
| Waypoint dialog: read-only finding block above **Name**, no actions, no block when there is a finding-less mark | As accepted in SCRUM-1176 | agreed |
| Waypoint dialog: no block when the report is stale; symbol key moves above the button bar | Recommended in SCRUM-1176 | needs agreement (owner) — F6 |
| Selected ring and finding markers made easier to see | In SCRUM-1175 | agreed |
| Clear, not-checked, stale and missing-data lines unchanged | As built and documented | agreed |

## Follow-up tickets from this review

| Ticket | What it carries | State |
| --- | --- | --- |
| [SCRUM-1173](https://nehes.atlassian.net/browse/SCRUM-1173) | The Route check finding cards: icons, plain sentence, **More**, **Move waypoint**, **Accept track break**, **Acknowledge**, and the accepted state per F2 and F3 | To Do; blocked by SCRUM-1399 until this note is signed off |
| [SCRUM-1408](https://nehes.atlassian.net/browse/SCRUM-1408) | The waypoint dialog finding block and the symbol key at the bottom (F6) | To Do; blocked by SCRUM-1173 |
| [SCRUM-1175](https://nehes.atlassian.net/browse/SCRUM-1175) | The selected ring and the finding marker size and contrast (F7) | To Do |

## Sign-off

- **Owner:** pending. Sign off this note or mark a "needs agreement" line with the answer you want.
  The 2026-12-28 owner review settled O1 and O2 and added the UC-1, UC-5 and UC-6 drawings.
- **Still open for the owner:** F2 (accepted break life), F3 (which codes a track break can
  accept), F4 (acknowledge life), F6 (no block on a stale report; symbol key at the bottom) and
  O3 (legend text and **i** button place).
- **Next step:** the owner's answers to F2, F3, F4, F6 and O3 go on SCRUM-1399 and, once answered,
  into the SCRUM-1173 and SCRUM-1408 descriptions. Then SCRUM-1173 starts.
