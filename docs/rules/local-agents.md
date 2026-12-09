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
- **A manual test plan is a ticket.** When a change needs checks only a person's eyes can make, the
  agent files them as a ticket rather than handing the plan over in a reply: parented to that change's
  epic, `System` set to the repository the change lands in, left unpointed, with the steps as the
  description and the markers it wants reported back. `docs/manual-checks.md` holds the checks
  themselves, so the ticket points at that section rather than restating it. `./dev checks <section>`
  prints the section under the block every plan starts with — the commands, then the traps to rule
  out — so the description is copy-paste ready and its setup is never retyped from memory.
- **The reason:** a plan that lives only in a reply carries no repository, cannot be marked Done and
  keeps no record of what a tester saw, so nobody can tell afterwards whether it was run at all.
- **The reason for the marker:** a bot account is the alternative and it costs a licensed seat per
  tracker, so a repository with one maintainer marks the writes instead. A copy that does run a bot
  account can drop this rule by override.
