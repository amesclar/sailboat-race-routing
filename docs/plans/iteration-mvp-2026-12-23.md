# MVP iteration plan — agreement of 2026-12-23

This page records the discussion between the owner and the agent (Freebuff) on 2026-12-23, the
agreements reached, and the next steps. The tracker stays the plan of record; the rules that came
out of this discussion are in `.rules/local/planning.md` and `.rules/local/release.md`.

## Agreements

### 1. MVP and the screen priority list

- The MVP serves the Margaret II crew and the Round the County race.
- It uses real weather and current data and shows correct results. The crew can save, retrieve and
  print a plan, and send feedback without outside help.
- Known limits: no sharing, no accounts, no live tracking.
- Screen priority order:
  1. Plan setup
  2. Plan results
  3. Map (top and bottom toolbars, pan and zoom, waypoint move and edit)
  4. Conditions and Route check
  5. Feedback
  6. Settings
  7. Print view

### 2. Delivery phase field

- One required select field at create, named Delivery phase. Values: `MVP`, `MVP +1`,
  `Not Applicable`.
- The owner creates the field in Jira. After the ticket shuffle, the agent sets the value on the
  open tickets. The new epics get `MVP`.
- The feedback form sends `MVP` now. It changes to `MVP +1` when the MVP closes.

### 3. Velocity and the 0.2.6 round

- Velocity is about 5 keys per day.
- Round SCRUM-1247 is estimated to end before the normal Sunday iteration end.
- The only carry-over was SCRUM-996.
- Last count at the discussion: rows 1–10 reviewed — 0 pass, 8 with notes, 2 fail (SCRUM-996,
  SCRUM-1094), 34 follow-ups. Rows 11–19 remain.

### 4. Ticket rule — a change rides its owning ticket

- One ticket is one unit of work. It keeps its branch, commit, pull request and follow-ups until
  Done.
- A new ticket is only for a new outcome. After Done, follow-ups go in one new ticket grouped by
  theme, not one per commit.

### 5. SCRUM-1335

- It waits for 0.2.7 and is part of the Map screen delivery. The 0.2.7 goal is the screen redesign.

### 6. Reporting

- Chat is the report channel.
- At the start of the owner's day, and on a trigger, the agent posts two lists:
  - **List A:** tickets changed since the last report, except tickets that moved to Done.
  - **List B:** tickets that need the owner's guidance.
- Triggers: a change in outcome, a slip of the delivery cut-off, or a slip that moves another
  ticket out of the iteration window.
- The agent may change acceptance criteria and the estimate without asking, and notes the change on
  the ticket.
- An unclear ticket gets one comment with the agent's reading and options, then waits. The ticket
  goes on List B.
- Estimate rule: story points are a planning aid. We compare completed totals with the prior
  iteration to chart development and manual testing per iteration.
- Two measures: Done points by iteration, and the manual test share of Done development points (for
  example 75 of 175 points).

### 7. Freeze and held changes

- The freeze is already written in SCRUM-1058 on `develop`.
- Additions agreed on 2026-12-23:
  - A held change waits on its branch. Its pull request stays unmerged while the round is open, so
    the tested build hash does not change. Docs and non-code changes merge as usual.
  - A freeze exception needs the owner in chat. The owner names the ticket. It qualifies only when
    it blocks a current-round step or fixes a tested screen that is wrong. No new feature, no
    nice-to-have, one exception per round.
  - Retest is narrow: only the affected section runs again. Later sections are checked for impact.
  - At the cut, after the last key is reviewed, queued requests merge in priority order. The cut
    pull request sets `VERSION`, keeps both manifests in step and writes the notes with the
    `Review:` line. `./dev release` tags it. The freeze lifts. The next round opens on the new
    build hash.
  - **Changed on 2026-12-27 (SCRUM-1404):** the owner adopted option C. The freeze ends at the cut,
    the cut releases the frozen build, and held requests merge after the cut. See
    `.rules/local/release.md`.

### 8. Round tickets and epics

- The new epic `Iteration MVP` holds the round tickets: the manual test ticket for the current round
  and the `dev-iteration` ticket for the next round.
- The new area epics hold the work of each area: `UX MVP`, `Data MVP`, `Router MVP`,
  `Validation MVP`, `Tooling MVP`, `Platform MVP`.
- Candidate tickets stay under their area epic. The `dev-iteration` ticket links to its candidates
  with `Relates`. The description stays short.
- The `dev-iteration` ticket is unpointed and labelled `dev-iteration`.
- At the next cut, the new manual test ticket takes its content from the `dev-iteration` ticket.
- At most one refactor ticket per iteration covers a code area the planned work does not touch.
  More needs the owner's word. If no area fits, the `dev-iteration` ticket says so.

### 9. `docs/README.md` and SI/NOR

- Remove the rows and pages for the SI/NOR intake contract and the Round the County reference, and
  update the references in the other files. This is not a full docs review.
- A follow-up ticket removes the SI/NOR app code and the references to the removed pages.

### 10. Ticket shuffle

- Review the open tickets with parent SCRUM-832 and re-parent each one to its area epic with
  Delivery phase `MVP`.
- Leave the remaining open tickets under SCRUM-832 and send that list to the owner for manual
  review and follow-up.
- Re-parent the 0.2.5 and 0.2.6 manual test tickets to `Iteration MVP`.

### 11. Delivery phase review at each cut

- Before packaging, the agent scans the open `MVP +1` tickets.
  - It closes finished or superseded ones as Done, with the evidence in a comment, and sets
    `Not Applicable`.
  - It names the candidates for Won't Do for the owner's word.
  - It posts the rest, grouped by area epic with age and last update. The owner pulls a ticket
    back to MVP by changing its Delivery phase.
- At the delivery-phase cut the same review covers the `Not Applicable` tickets: is each one still
  wanted, or does it close?
- `Not Applicable` covers work in another repository and parking-lot ideas for this one. A
  parking-lot epic stays open until the delivery-phase review says otherwise.
- SCRUM-832 closed as Done on 2026-12-23 after a read of its children: 310 Done, 6 Won't Do, none
  open. SCRUM-664 closed as Done the same day: the symlink is no longer tracked. SCRUM-47 is in
  another repository and stays open.

### 12. Manual test tickets from 0.2.7 (owner discussion, 2026-12-24)

- A round has one master test ticket and one key test ticket per key. Both are Tasks, parented to
  `Iteration MVP`, labelled `manual-test`, `System` set and `Delivery phase` `MVP`; the master is
  unpointed, the key tickets carry story points.
- The master ticket is the round's home. Its description holds the goal, the setup block and a
  summary table of the key test tickets; there is no separate ticket list. `./dev add-startup
  SCRUM-<master>` writes the setup block into the master description once; a second run replaces
  only that block.
- A key test ticket holds the steps in its description. At the cut the description is one
  placeholder line; the agent loads the steps at key start with `./dev steps SCRUM-<master>
  SCRUM-<key-section> SCRUM-<key-ticket>`. The description then starts with `[agent]`, the line
  `For environment setup see SCRUM-<master>.` linked to the master, then the steps. The tester edits
  the description in place, may remove the `[agent]` line when starting, and closes the key ticket.
- The agent runs both commands, not the tester. The `<key-section>` argument is a heading of
  `docs/manual-checks.md`, found by any part of its text.
- Key ticket summary: `<version> MT <covered dev keys as CSV>` (`0.2.7 MT SCRUM-1103, SCRUM-1104`),
  no `[agent]`. Linked `Relates` to the master and to each dev ticket the key covers.
- Key points: estimated at the cut for the net set of activities across the covered dev tickets,
  with `Estimate: n points. <why>.`; the owner may change it; no 13. Basis: 1 simple validation,
  2 short flow on one screen without special setup, 3 special setup or manual steps, 5 card or form
  validation, 8 full page validation.
- Story points: development velocity is the sum of Done development points per iteration; key test
  points do not count in it. The manual test measure is the sum of Done key test points per
  iteration and its ratio to Done development points.
- A carried key keeps its ticket: not Done, joins the next master's summary table, `Relates` to the
  new master, and its Fix version adds the version it is pushed into while earlier values stay. A
  key dropped from the plan closes Won't Do with a reason, also not Done.
- Screenshots attach to the key test ticket. The 0.2.6 round stays on the current process.
- Written in SCRUM-1348.

## Next steps

### Owner

1. Create the Delivery phase field in Jira: `MVP`, `MVP +1`, `Not Applicable`.
2. Review the screen mock-ups. SCRUM-1312 (Plan Results modal) is the first one.
3. Continue the 0.2.6 round: test rows 11–19, starting with SCRUM-1103 (comment 12429). Ask
   questions and send step updates to the agent.

### Agent

1. Write this plan document. Done: SCRUM-1343.
2. Edit the rules: held changes and exception, a change rides its owning ticket, the estimate
   wording, reports and triggers, the `dev-iteration` ticket, `Iteration MVP`, the shuffle steps
   and the refactor allowance. Done: SCRUM-1343.
3. Do the `docs/README.md` changes and the reference updates. Done: SCRUM-1343.
4. Open the SI/NOR app removal ticket. Done: SCRUM-1344.
5. Create the epics `Iteration MVP`, `UX MVP`, `Data MVP`, `Router MVP`, `Validation MVP`,
   `Tooling MVP` and `Platform MVP`. Done: SCRUM-1336 to SCRUM-1342.
6. Create the candidate 0.2.7 development ticket, `0.2.7 during the 0.2.6 round`, and link its
   candidates. Done: SCRUM-1345; more links follow the shuffle.
7. Do the ticket shuffle: re-parent the SCRUM-832 children, re-parent the 0.2.5 and 0.2.6 manual
   test tickets, set Delivery phase, and make the list for manual review.
8. Start 0.2.7 development from the 0.2.7 development ticket, on branches during the round.
9. Support the 0.2.6 round: answer questions and update the steps.
10. Record the Delivery phase review in the planning rule and this page. Done: SCRUM-1347.
11. Write the manual test ticket process in the rules, docs, helper script, tests and `./dev` help.
    Done: SCRUM-1348.
