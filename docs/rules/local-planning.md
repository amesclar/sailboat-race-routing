<!-- GENERATED FILE. Do not edit by hand. -->
<!-- Source of truth: .rules/local/planning.md.
     Change a rule there, then run: python scripts/rules.py render -->

# Planning, reports and the MVP epics

- **A change rides its owning ticket.** A ticket is the unit of work: its branch, commit, pull
  request and follow-ups stay on it until it is Done. Open a new ticket only for a new outcome;
  after Done, follow-ups go in one new ticket grouped by theme, not one per commit.
- **A test-step fix rides the round test ticket** (owner decision, 2026-12-25). A wrong step, setup
  or test-data line in `docs/manual-checks.md` is not a new outcome: it goes under the master test
  ticket of the round, or the key test ticket where key tickets hold the steps. No new ticket.
- **Delivery phase** (owner decision, 2026-12-23): a required select field at create, with values
  `MVP`, `MVP +1` and `Not Applicable`. Set it on every new ticket; a ticket without a value goes
  on the next report for the owner.
- **The MVP epics.** `Iteration MVP` holds the round tickets. `UX MVP`, `Data MVP`, `Router MVP`,
  `Validation MVP`, `Tooling MVP` and `Platform MVP` hold the work of each area. A candidate ticket
  stays under its area epic; the `dev-iteration` ticket links to its candidates with `Relates`.
- **The ticket shuffle** (2026-12-23): review the open tickets with parent SCRUM-832 and re-parent
  each one to its area epic with Delivery phase `MVP`; leave the rest under SCRUM-832 and send that
  list to the owner; re-parent the round manual test tickets to `Iteration MVP`; set the new epics
  to `MVP`.
- **The Delivery phase review at each cut** (2026-12-23): before packaging, the agent scans the open
  `MVP +1` tickets. It closes finished or superseded ones as Done with the evidence in a comment and
  sets `Not Applicable`; it names the Won't Do candidates for the owner's word; it posts the rest,
  grouped by area epic with age and last update. The owner pulls a ticket back to MVP by changing
  its Delivery phase. At the delivery-phase cut the same review covers the `Not Applicable` tickets.
- **`Not Applicable`** covers work in another repository and parking-lot ideas for this one. A
  parking-lot epic stays open until the delivery-phase review says otherwise.
- **The report goes to chat.** At the start of the owner's day, and when an outcome changes, the
  cut slips, or a slip moves another ticket out of the iteration window, post:
  - **List A:** tickets changed since the last report, except those that moved to Done.
  - **List B:** tickets that need the owner's guidance.
- **Changes the agent makes without asking.** The agent may change acceptance criteria and the
  estimate, and notes the change on the ticket.
- **An unclear ticket.** Post one comment with the agent's reading and options, then wait. The
  ticket goes on List B.
- **Story points measure the iteration.** Story points are a planning aid. Development velocity
  is the sum of Done development points per iteration; key test points do not count in it. The
  manual test measure is the sum of Done key test points per iteration and its ratio to the Done
  development points. We compare both with the prior iteration.
- **One refactor ticket per iteration at most.** It covers a code area the planned work does not
  touch. More needs the owner's word; if no area fits, the `dev-iteration` ticket says so.
- **Agree the ticket breakdown first** (owner decision, 2026-12-26, SCRUM-1374): in a planning or
  review chat, do not create tickets while questions are open. Converge with the owner on a running
  summary, then create the agreed tickets with estimates. A concrete defect or blocker is still a
  ticket.
