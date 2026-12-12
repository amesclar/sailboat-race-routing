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
- **A manual test ticket is the iteration's plan.** When an iteration is cut, the agent opens it —
  labelled `manual-test`, parented to the epic, `System` set to the repository, left unpointed, and
  linked `Relates` to the previous manual test ticket. Its description opens with the tickets merged
  since the previous labelled ticket, key and summary, oldest first; then the startup block; then for
  each ticket its key, summary, the steps copied from `docs/manual-checks.md` at that cut, and one
  line of acceptance. The copy is a snapshot, and the document stays the live copy: a later change
  writes a new section and does not rewrite an older one. The tester updates the ticket with pass,
  fail or question per step and closes it; the agent never closes it, and says so when the previous
  one is still open at the cut.
- **A regression test ticket opens with each round** (SCRUM-1065); `docs/manual-checks.md` gives
  its shape.
- **The reason:** a plan that lives only in a reply carries no repository, cannot be marked Done and
  keeps no record of what a tester saw, so nobody can tell afterwards whether it was run at all.
- **The reason for the marker:** a bot account is the alternative and it costs a licensed seat per
  tracker, so a repository with one maintainer marks the writes instead. A copy that does run a bot
  account can drop this rule by override.
