<!-- GENERATED FILE. Do not edit by hand. -->
<!-- Source of truth: .rules/local/agents.md.
     Change a rule there, then run: python scripts/rules.py render -->

# Agent writes in the tracker

- **An agent marks its own tracker writes.** Every comment, attachment note and description change an
  agent posts begins with `[agent]` on the first line, then the text. The tracker attributes a write to
  the account whose credential made it, and an integration signs in as a person, so the marker is the
  only durable way to tell an agent's note from that person's.
- **The marker is not a signature.** Do not add a name, a model or a vendor after it; the marker says
  who wrote the text, not which tool ran.
- **Do not rewrite a past write to add it.** The marker starts at the next write; editing history to
  make old notes match is the one change that makes the record less honest.
- **A manual test ticket is the iteration's plan.** The agent opens it at the cut: labelled
  `manual-test`, parented to the epic, `System` set to the repository, `Fix version` to the
  iteration, unpointed, and linked `Relates` to the previous. At creation the description holds
  only the iteration goal and the manual test ticket list, key and summary, oldest first. The agent
  posts the start block at setup and adds each section before its test runs. The results table
  numbers rows (`1. SCRUM-996 — ❌`); new rows join at the end. The copy is a snapshot; the document
  stays live. The tester records pass, fail or question per step and closes it; the agent never
  closes it and names an open previous round.
- **A development ticket for the next iteration.** At the end-of-iteration ceremony the agent opens
  it beside the manual test ticket: labelled `dev-iteration`, parented to `Iteration MVP`, `System`
  set, left unpointed. Its description holds the goal, the screen priority list, the scope boundary
  and pointers to this file and the freeze rule in `.rules/local/release.md`; candidate tickets are
  linked with `Relates`, not listed in prose. At the next cut, the new manual test ticket takes its
  content from it.
- **Carry-over.** A carried key goes first and is tested by the next round's end; two deferrals put
  it at the top of the priority list; a new finding's clock starts when its fix enters the pool.
- **Fix version marks iteration scope.** Set the current iteration when work starts or the ticket
  joins; add the next on carry-over and when a completed ticket misses Sunday's merge; keep
  earlier values.
- **A regression ticket opens each round** (SCRUM-1065).
- **The reason:** a plan in a reply carries no repository, cannot be marked Done and keeps no record
  of what a tester saw, so nobody can tell later whether it ran.
- **The reason for the marker:** a bot account is the alternative and it costs a licensed seat per
  tracker, so a repository with one maintainer marks the writes instead. A copy with a bot account
  drops this rule by override.
