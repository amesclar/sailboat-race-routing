<!-- GENERATED FILE. Do not edit by hand. -->
<!-- Source of truth: .rules/local/agents.md.
     Change a rule there, then run: python scripts/rules.py render -->

# Agent writes in the tracker

- **An agent marks its own tracker writes.** Every comment, attachment note and description change an
  agent posts begins with `[agent]` on line 1. The tracker names the account, not the tool; an
  integration signs in as a person, so the marker tells an agent's note from a person's.
- **The marker is not a signature.** Do not add a name, a model or a vendor; it says who wrote the
  text, not which tool ran.
- **Do not rewrite a past write to add it.** The marker starts at the next write; editing old notes
  to match makes the record less honest.
- **Number steps and Scope lists.** Number each step and Scope item (`1.`, `2.`) in every ticket
  description; refer to one as `SCRUM-XXXX step N`. Other lists may use bullets.
- **A round has a master test ticket and one key test ticket per key** (SCRUM-1348). The agent
  opens them at round open, or earlier so data work and pre-flight run in parallel. Both are Tasks,
  parented to `Iteration MVP`, labelled `manual-test`, `System` set, `Fix version` to the
  iteration, `Delivery phase` `MVP`; the master is unpointed, the key tickets pointed.
- **The master test ticket is the round's home.** It is linked `Relates` to the previous master.
  Its description holds the iteration goal, a Readiness check block (data and step pre-flight, data
  work and the build), the setup block and a summary table of the key test tickets; there is no
  separate list. The agent runs `./dev add-startup SCRUM-<master>` at round open; a second run
  replaces only the setup block. The agent updates the table as keys close. The tester closes the
  master ticket when every key is done; the agent never closes it and names an open previous round.
- **One key per shared test** (owner, 2026-12-26, SCRUM-1389). Group keys by the tester's sitting,
  not by dev ticket: steps that share one setup and one screen are one key ticket, linked to every
  dev ticket they cover. A step that repeats a check made at another key is trimmed to the new
  facts and names that key.
- **A key test ticket carries one key's steps in its description.** It is linked `Relates` to the
  master and to every dev ticket the key covers, and its summary is `<version> MT <covered dev keys
  as CSV>` (`0.2.7 MT SCRUM-1103, SCRUM-1104`, no `[agent]`). At creation the description holds one
  placeholder line: `Steps load when this key's test starts.` The agent estimates the key at
  creation from the net set of activities across the dev tickets it covers, with
  `Estimate: n points. <why>.`; the owner may change it; no 13: 1 simple validation, 2 short flow on
  one screen without special setup, 3 special setup or manual steps, 5 card or form validation, 8
  full page validation (expand/collapse and expanded form). At key start the agent runs
  `./dev steps SCRUM-<master> SCRUM-<key-section> SCRUM-<key-ticket>`: the description then starts
  with `[agent]`, the linked line `For environment setup see SCRUM-<master>.` and the steps from
  that heading of `docs/manual-checks.md`. The tester edits the description in place, may remove
  the `[agent]` line when starting, and closes the key ticket when complete. A later run keeps line 1 and the pointer line and replaces the steps. The agent
  assesses findings, updates the steps and keeps the tester's marks, opens follow-ups linked
  `Relates` to the key ticket, reads the closed key ticket and updates the master summary table.
- **A carried key keeps its ticket.** A carried, pushed or waived key is not Done: it stays open,
  joins the next master's summary table, is linked `Relates` to the new master, and its `Fix
  version` adds the version it is pushed into while earlier values stay. A key dropped from the
  plan closes as Won't Do with a one-line reason, also not Done.
- **A screenshot attaches to the key test ticket** whose test it shows.
- **A development ticket for the next iteration.** At round close, when the master test ticket
  closes, the agent opens it beside the manual test ticket: labelled `dev-iteration`, parented to
  `Iteration MVP`, `System` set, left unpointed. Its description holds the goal, the screen priority
  list, the scope boundary and pointers to this file and the round rules in
  `.rules/local/release.md`; candidate tickets are linked with `Relates`, not listed in prose. At the
  next cut, the new manual test ticket copies its content.
- **Carry-over.** A carried key goes first and is tested by the next round's end; two deferrals put
  it at the top of the priority list; a new finding's clock starts when its fix enters the pool.
- **Fix version marks iteration scope.** Set the current iteration when work starts or the ticket
  joins; add the next on carry-over and when a completed ticket misses Sunday's merge; keep
  earlier values.
- **A regression ticket opens each round** (SCRUM-1065).
- **Pause rule.** If a step does not sound right, pause and ask before running it (SCRUM-1413).
- **The reason:** a plan in a reply carries no repository, cannot be Done and keeps no record of
  what a tester saw.
- **The reason for the marker:** a bot account costs a seat per tracker, so one maintainer marks
  the writes; a copy with a bot account drops this rule.
