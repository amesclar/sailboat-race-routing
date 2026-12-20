# Weekly iteration checklist

This page is the agreed working rhythm (SCRUM-1167). The owner and the agent run it each Sunday
morning, at the end of one iteration and the start of the next. The binding rules stay in
[release.md](release.md), [`.rules/local/release.md`](../.rules/local/release.md) and
[`.rules/local/agents.md`](../.rules/local/agents.md); if this page and a rule file disagree, the rule
file wins.

## Roles

- **The owner** states the goal, gives input, confirms the next round, prepares retrospective notes,
  runs the manual test round and closes the manual test ticket. The owner needs no git commands.
- **The agent** creates the ticket, branch and pull request, merges ready work after the required
  checks pass, cuts the release, creates the manual test ticket, records the retrospective and sends
  the cut summary.
- **If the owner edits a file,** the edit goes on the agent's branch, never directly on `develop`.

## The iteration

- **One week, one focus.** The owner states the iteration goal and the one focus at the start.
- **Round size:** 5 to 7 keys, and at most 4 screens.
- **No weekly copy is needed.** The retrospective records the counts and the carried keys. Jira
  filters give the ticket lists.

## Sunday, in order

1. **Owner goal.** The owner states the next iteration's goal and focus.
2. **Retrospective notes.** The owner and the agent each prepare notes. They compare the notes in
   chat and compile the net retrospective, including the agreed next steps and their owners. See
   [Retrospective](#retrospective) below for what the notes carry and when the check-in happens.
3. **Review held pull requests.** The owner and the agent review each held pull request. It stays
   open until the item is resolved.
4. **Merge ready work.** The agent merges each ready pull request after the required checks pass.
   For each merge the agent records the merge hash, marks the ticket Done, deletes the merged branch
   and retargets stacked pull requests.
5. **Release cut.** The agent writes the version and the release notes section, adds the `Review:`
   line, merges `develop` into `master`, runs `./dev release`, pushes the tag and checks the build
   stamp as [release.md](release.md) says. Deploy stays separate and is asked for by name.
6. **Release the Jira version.** The owner releases the current iteration's version in Jira and
   verifies that the next iteration's version exists. A released version takes no new fix version
   entries, so do this before any ticket must still receive the current version.
7. **Propose the next manual test round.** The agent proposes 5 to 7 keys and at most 4 screens,
   carried keys first.
8. **Owner input.** The owner gives input and confirms the round. After confirmation the agent
   updates the new iteration's fix version on each ticket: add it to the tickets in the round and
   remove it from the tickets not in the round. Earlier values stay.
9. **Create the next manual test ticket.** At creation the ticket holds only the iteration goal and
   the list of manual test tickets. The agent adds the test steps, including the environment
   setup steps and the test execution steps, just before each test is run.
10. **Close the current manual test ticket.** The owner closes it after testing. The agent never
    closes it.
11. **Record the retrospective.** The agent creates `docs/retro/YYYY-MM-DD.md`, commits on a branch
    from `develop`, opens a pull request, merges it after the required checks pass, and lists it in
    [README.md](README.md).
12. **Send the cut summary.** The agent sends the version and tag, the merge hashes, the new manual
    test ticket key, the carried keys, and each item that waits on the owner.

## Carry-over

- **A carried key goes first** in the next round.
- **Every round key is tested by the end of the next round.** For example, 0.2.4 keys are done by
  the end of 0.2.6.
- **Two deferrals put the key at the top** of the priority list.
- **A new finding starts its own clock** when its fix enters the pool.

## Retrospective

- **One retrospective document** (`docs/retro/YYYY-MM-DD.md`), agreed in chat and kept in git.
- **Timing:** the owner and the agent prepare notes before the Sunday chat, compare them at step 2
  of the Sunday order, and compile the net document. The agent writes and merges the document after
  the cut, at step 11.
- **Both prepare notes,** then compare them in chat and compile the net document with the agreed
  next steps and their owners.
- **The document records** the round counts and the carried keys, not the full ticket list.
- **The agent manages it in the code base** through its own Jira ticket, branch and pull request.

## Fix version in Jira

- **Fix version names the iteration** whose scope includes the ticket, for example `0.2.4`.
- **The values are created once** by the owner: `0.2.4`, `0.2.5`, `0.2.6` and later.
- **The agent sets it** on every agent ticket and on every ticket that needs manual testing.
- **Carry-over adds the next iteration** value and keeps the older one, so the ticket shows each
  iteration that carried it.
- **A confirmed round can change the set:** the agent adds the new iteration's value to the tickets
  in the round and removes it from the tickets not in the round, as step 8 says. Never remove an
  earlier value.
- **At the cut** the owner releases the current version in Jira and verifies that the next version
  exists, as step 6 says. A released version takes no new fix version entries.
