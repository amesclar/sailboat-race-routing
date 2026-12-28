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
- **Owner answer, 2026-12-28 (comment 12725):** Option A, agreed. The owner added that the
  replan also re-assesses blocking and warning, so a replan clears the accepted break too.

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
- **Owner answer, 2026-12-28 (comment 12725):** deferred until the issue resurfaces. The new
  routing model aims at sailable routes, so the owner expects fewer blocking findings. The rule is
  not decided for 0.2.7; the blocking cards stay as drawn with both actions, and SCRUM-1173
  records the gap question as open.

### F4 — Warning card: Acknowledge and how long it lasts (UC-3)

- **Screen:** a warning card; the rounding warning sentence.
- **Accepted answer (SCRUM-1172):** a warning card keeps both **Move waypoint** and
  **Acknowledge**. The rounding sentence stays `Rounding side does not match the chart. Please
  review WP02 and WP03.` for now; the raw code stays in the header as a quiet label.
- **Open question:** the mock-up settles the accepted break's life, not the acknowledged warning's.
  Recommended: **Acknowledge** follows the same rule as F2 — it clears on a mark change or a new
  check — so one rule covers both levels. Warnings never gate a plan or an export.
- **Owner answer, 2026-12-28 (comment 12725):** yes, or whatever is easier to build. The owner
  pointed to the answer to F2: the replan re-assesses blocking and warning. So **Acknowledge**
  clears on a mark change, a new check or a replan, the same rule as the accepted break.
- **Carried by:** SCRUM-1173.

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
- **Owner answer, 2026-12-28 (comment 12725):** the owner asked for a visual to assess the
  context. Parts 9 and 10 of [waypoint-dialog-mockup.html](waypoint-dialog-mockup.html) now draw
  the symbol key today and proposed, and the two stale-report options side by side.
- **Owner wording, 2026-12-28 (chat):** the symbol key drops the "no constraint" row, shows
  **P/S** in the swatch with the label **Port/Starboard rounding**, and the square reads just
  **Comment** (no "a constraint wins"). Applied in the mock-up.
- **Owner answer on the two F6 choices, 2026-12-28 (chat):** the owner picked the recommendation
  for both. The symbol key sits above the button bar (part 9). A stale report shows no finding
  block; Option A (part 10). F6 is agreed.
- **Owner direction on the symbol key legend, 2026-12-28 (chat, after the built mark dialog):**
  the owner looked at the built mark edit card and said the symbol key needs to go behind a
  **Legend** expandable, like **More** in the Route check card. This replaces the agreement that
  moved the key above the button bar. Part 9 now draws today (built, full key under the header),
  proposed closed (**Legend** line under the header, above **Name**) and proposed open. The Legend
  holds the built key words; the shorter words (P/S Port/Starboard rounding, Comment) are not
  used in it.
- **Owner answer on the Legend, 2026-12-28 (chat and drawing):** agreed as drawn. The **Legend**
  expandable sits under the header, where the key is today and above **Name**; closed it shows one
  line; open it shows the built key words. The three dialogs in part 9 are shortened excerpts; the
  full dialog, with the constraint, comment and Latitude/Longitude fields, is drawn in parts 1, 4,
  5 and 6. The dialogs keep the built **WPx** labels for course marks; the owner asked if a mark
  should use an **Mx** label instead, which is a later naming question under SCRUM-1417 (marks and
  waypoints), not settled here. F6 is agreed in full.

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
- **In the mock-up:** part 1, part 6 and part 9. Recorded for SCRUM-1173.

### O3 — Do we tell the crew what blocking and warning mean?

- **Owner question:** somewhere, do we tell the user what blocking and warning mean?
- **Answer drawn in the mock-up (part 8):** yes. An **i** button beside the **Route check**
  heading opens a short legend above the verdict line and closes on the second press, on the
  same pattern as the Plan Results legend (SCRUM-1351). Text:
  - **Blocking**: the route crosses land, crosses water too shallow for the boat, enters a
    restricted area, or a mark is not rounded. Move the waypoint, or accept the track break.
  - **Warning**: something to look at. The route does not do what the course says, for example
    the rounding side. A warning does not stop the plan or an export.
- **Owner answer, 2026-12-28 (comment 12725):** yes and yes. The legend text and the **i**
  button place are agreed as drawn.
- **Carried by:** SCRUM-1173.

## Owner answers, 2026-12-28 (SCRUM-1399 comment 12725)

The owner passed the updated mock-up with one comment: what does "shipped" mean in
`Checked against the shipped land grid.`

### The word "shipped"

"Shipped" means **bundled with the app**. The API carries the GLOBE v1.0 1 km land/sea grid in its
image, and the route check reads it by default. The built panel never prints the word "shipped":
it prints `Checked against {report.checked_against.source}.`, which on the real screen is
`Checked against GLOBE v1.0 1 km land/sea grid (NOAA/NCEI, doi:10.7289/V52R3PMS).` When the
OpenStreetMap shoreline and NOAA ENC recordings are present too, the same line names both sources.
The mock-up now uses the real line. "Shipped" was mock-up shorthand for the grid the app comes
with, not a grid a crew loads.

### The five answers

| Item | Question | Owner answer | Result |
| --- | --- | --- | --- |
| **O3** | Legend text and **i** button place | yes and yes | agreed as drawn |
| **F2** | Accepted break clears on a mark change or a new check (Option A) | yes; the replan re-assesses blocking and warning | agreed; the replan clears it too |
| **F3** | **Accept track break** only for `crosses_land` and `crosses_shoal` | defer until the issue resurfaces; the new routing model aims at sailable routes and should have fewer blocking findings | deferred; not built in 0.2.7 |
| **F4** | **Acknowledge** follows the same life rule | yes, or whatever is easier; same note as F2 | agreed; same rule as F2 |
| **F6** | No block on a stale report; symbol key above the button bar | needs a visual to assess the context | stale report agreed 2026-12-28 (chat): Option A; then the owner asked for the symbol key behind a **Legend** expandable (2026-12-28, replacing above the button bar), drawn in waypoint-dialog-mockup.html part 9; agreed as drawn later on 2026-12-28: Legend under the header above **Name**, open it shows the built key words |

### Implementation tickets

The owner asked for implementation tickets if they do not exist. They exist: SCRUM-1173 (the
Route check cards), SCRUM-1408 (the waypoint dialog finding block) and SCRUM-1175 (the selection
ring and markers). No new ticket is needed.

## What the review settles

| Part | Decision | Tag |
| --- | --- | --- |
| Check line: `Route on screen has been checked. Check again after Move waypoint or Accept track break.` | Owner proposal 2026-12-28 — O1 | agreed |
| Title row: waypoint, level icon alone, **Move WPx**, second action; plain sentence below; **More**; raw code inside **More** | Owner proposal 2026-12-28 — O2 | agreed |
| **i** legend beside the heading: what blocking and warning mean | Answer drawn 2026-12-28 — O3 | agreed (owner, comment 12725) |
| Card layout: plain sentence, actions, **More** | As accepted in SCRUM-1172 on 2026-12-16, title row updated 2026-12-28 | agreed |
| Warning card keeps **Move waypoint** and **Acknowledge**; warnings never gate the plan | As accepted in SCRUM-1172 | agreed |
| **Accept track break** applies only to the card pressed | As accepted in SCRUM-1172 | agreed |
| Accepted break lasts until the marks change, a new check runs or a replan runs (Option A); the replan re-assesses blocking and warning | Recommended | agreed (owner, comment 12725) — F2 |
| Accept track break only where a plan gap exists (`crosses_land`, `crosses_shoal`); restricted area and unrounded mark offer **Move waypoint** only | Recommended | deferred (owner, comment 12725) — F3 |
| **Acknowledge** follows the same life rule as the accepted break | Recommended | agreed (owner, comment 12725) — F4 |
| **More** holds the subject, API message, evidence, position and code; closed by default | As accepted in SCRUM-1172 | agreed |
| Waypoint dialog: read-only finding block above **Name**, no actions, no block when there is a finding-less mark | As accepted in SCRUM-1176 | agreed |
| Waypoint dialog: no block when the report is stale (Option A) | Recommended in SCRUM-1176; drawn in waypoint-dialog-mockup.html part 10 | agreed (owner, 2026-12-28, chat) — F6 |
| Waypoint dialog: symbol key behind a **Legend** expandable under the header above **Name**, closed by default, like **More**; open it shows the built key words | Owner direction 2026-12-28 (chat); drawn in waypoint-dialog-mockup.html part 9; replaces the earlier "above the button bar" agreement | agreed (owner, 2026-12-28, chat and drawing) — F6 |
| Waypoint dialog: symbol key words **P/S** Port/Starboard rounding and **Comment**; no "no constraint" row | Owner wording 2026-12-28 (chat) for the short key; not used inside the Legend | agreed for the short key; superseded for the Legend, which keeps the built key words |
| Mark label **Mx** for a mark instead of the built **WPx** | Owner question 2026-12-28 (chat) | not settled here; a later naming question under SCRUM-1417 (marks and waypoints) |
| Selected ring and finding markers made easier to see | In SCRUM-1175 | agreed |
| Clear, not-checked, stale and missing-data lines unchanged | As built and documented | agreed |

## Follow-up tickets from this review

| Ticket | What it carries | State |
| --- | --- | --- |
| [SCRUM-1173](https://nehes.atlassian.net/browse/SCRUM-1173) | The Route check finding cards: icons, plain sentence, **More**, **Move waypoint**, **Accept track break**, **Acknowledge**, the **i** legend (O3), the accepted state per F2 and the acknowledge state per F4 | To Do; SCRUM-1399 is passed, so it can start; F3 waits for a later model |
| [SCRUM-1408](https://nehes.atlassian.net/browse/SCRUM-1408) | The waypoint dialog finding block and the symbol key behind a Legend expandable (F6) | To Do; blocked by SCRUM-1173; F6 agreed in full (2026-12-28) |
| [SCRUM-1175](https://nehes.atlassian.net/browse/SCRUM-1175) | The selected ring and the finding marker size and contrast (F7) | To Do |

## Sign-off

- **Owner:** the mock-up passed with comments on 2026-12-28 (comment 12725). O1 and O2 were
  agreed on 2026-12-28 (comment 12718); O3, F2, F4 and F6 were agreed on 2026-12-28 (comment 12725
  and chat); F3 was deferred.
- **Owner answer on the Legend, 2026-12-28:** the **Legend** expandable under the header above
  **Name** is agreed as drawn in waypoint-dialog-mockup.html part 9; open it shows the built key
  words. The stale-report choice (Option A) is agreed. Nothing is open on this review.
- **Note for a later design:** the owner asked whether a mark should use an **Mx** label instead
  of the built **WPx**. That question belongs to the marks and waypoints naming (SCRUM-1417), not
  to this review.
- **Next step:** SCRUM-1173 can start with the agreed rules (O1, O2, O3, F2, F4, F5, F8); SCRUM-1408
  can start when SCRUM-1173 is done. F3 waits for a later model.
