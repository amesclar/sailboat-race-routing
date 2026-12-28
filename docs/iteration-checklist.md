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
- **Round size:** 20 keys, and at most 4 screens (owner decision, 2026-12-28, SCRUM-1413).
- **No weekly copy is needed.** The retrospective records the counts and the carried keys. Jira
  filters give the ticket lists.

## Sunday, in order

1. **Owner goal.** The owner states the next iteration's goal and focus.
2. **Retrospective notes.** The owner and the agent each prepare notes. They compare the notes in
   chat and compile the net retrospective, including the agreed next steps and their owners. See
   [Retrospective](#retrospective) below for what the notes carry and when the check-in happens.
3. **Review open pull requests.** The owner and the agent review each open pull request. It stays
   open until the item is resolved.
4. **Dependencies.** The agent checks GitHub Dependabot alerts and open Dependabot pull requests.
   Green routine updates go to the merge step. For every other finding, the agent opens a Jira
   ticket with the package, the severity and the owner. A finding that needs no code fix closes
   with a link and needs no ticket.
5. **Release cut.** The agent writes the version and the release notes section, adds the `Review:`
   line, clears `docs/freeze.json` in the cut pull request into the testing branch, runs
   `./dev release` on that branch, pushes the tag and checks the build stamp as
   [release.md](release.md) says. The cut takes the tested build: the cut pull request changes no
   app code (owner decision, 2026-12-27, SCRUM-1404, option C). Then the agent merges the testing
   branch into `develop` and deletes it, or keeps it about a day for a re-test. `master` stays
   untouched until user-facing deployment is near. If the round did not finish a key, the owner
   decides: hold the release, or accept it and name the carried keys in the notes as not checked
   by hand. Deploy stays separate and is asked for by name.
6. **Merge ready work.** The agent merges each ready pull request after the required checks pass,
   in priority order, small and rebased. For each merge the agent records the merge hash, marks the
   ticket Done, deletes the merged branch and retargets stacked pull requests. `develop` stays open
   for code during the round. Doc, data, step and test fixes merge to `develop`, then into the
   testing branch. A blocker code fix merges to `develop`, then is cherry-picked into the testing
   branch after the owner agrees in chat (SCRUM-1413).
7. **Release the Jira version.** The owner releases the current iteration's version in Jira and
   verifies that the next iteration's version exists. A released version takes no new fix version
   entries, so do this before any ticket must still receive the current version.
8. **Package the next iteration.** The agent proposes two groups in one list:
    - **Manual-test package:** 20 keys and at most 4 screens, carried keys first; the master
      test ticket and its key test tickets (step 10), the freeze record and the build it tests.
      Steps load at key start.
    - **Development package:** the ordered ticket list to work on branches during the round — its
      groups and order, what may start now, the blocker cherry-pick path (step 6), the refactor slot
      and Dependabot pull requests. At most one refactor ticket per week, at the end of the
      development package, and never on files an active feature branch changes.
9. **Owner input.** The owner gives input and confirms both packages. For each carried key that
   enters the round, the agent adds the new iteration's fix version; earlier values stay. The
   carried key keeps its ticket and joins the new master's summary table. No other candidate gets a
   fix version on Sunday.
10. **Create the next manual test tickets.** At the cut the agent opens one master test ticket and
    one key test ticket per key. Both are Tasks, parented to `Iteration MVP`, labelled `manual-test`,
    `System` set and `Fix version` set to the iteration; the master is unpointed and linked `Relates`
    to the previous master. Key test tickets carry story points. The agent does the ticket setup
    steps below.
    - **Agent: write the master description.** It holds the iteration goal, the setup block and the
      summary table, with no separate ticket list. Run `./dev add-startup SCRUM-<master>` once to
      write the setup block into the description; a second run replaces only that block. Then add
      the summary table, one row per key in run order: key, key test ticket, points and status
      (`1. SCRUM-1103 — ❌`). Rows keep their order and a new result adds a row at the bottom, so
      the numbers stay fixed for the round.
    - **Agent: write the key test tickets.** Each is linked `Relates` to the master and to every dev
      ticket the key covers, and its summary is `<version> MT <covered dev keys as CSV>`
      (`0.2.7 MT SCRUM-1103, SCRUM-1104`, no `[agent]`). Its description holds one placeholder line:
      `Steps load when this key's test starts.` Its description carries
      `Estimate: n points. <why>.` at the end, from the estimate guideline in
      [`.rules/local/agents.md`](../.rules/local/agents.md).
    - **Agent: open the testing branch and freeze record.** Cut `testing/<version>` from the frozen
      `develop` commit. `docs/freeze.json` names the round, `VERSION`, commit, branch, opened date
      and `round_closed: false`; `./dev reset` follows that branch. That docs pull request merges
      during the round.
    - **Agent: load the steps at key start** with
      `./dev steps SCRUM-<master> SCRUM-<key-section> SCRUM-<key-ticket>`. The description then holds
      `[agent]`, the line `For environment setup see SCRUM-<master>.` linked to the master, and the
      steps. The tester edits the description in place and closes the key ticket when complete.
      The agent updates the master summary table.
11. **Close the current manual test ticket.** The owner closes the round's master test ticket after
    testing. The agent never closes it. When it closes, `docs/freeze.json` sets `round_closed: true`
    and the round stays frozen until the cut; the cut clears the record (`"round": null`) in the
    cut pull request (step 5).
12. **Record the retrospective.** The agent creates `docs/retro/YYYY-MM-DD.md`, commits on a branch
    from `develop`, opens a pull request, merges it after the required checks pass, and lists it in
    [README.md](README.md).
13. **Send the cut summary.** The agent sends the version and tag, the merge hashes, the new manual
    test ticket key, the carried keys, and each item that waits on the owner.

## Carry-over

- **A carried key goes first** in the next round.
- **A carried key's code is in the frozen build.** An accepted release names it in its notes as not
  checked by hand; the owner may hold the release instead (owner decision, 2026-12-27, SCRUM-1404).
- **Every round key is tested by the end of the next round.** For example, 0.2.4 keys are done by
  the end of 0.2.6.
- **Two deferrals put the key at the top** of the priority list.
- **A new finding starts its own clock** when its fix enters the pool.

## Retrospective

- **One retrospective document** (`docs/retro/YYYY-MM-DD.md`), agreed in chat and kept in git.
- **Timing:** the owner and the agent prepare notes before the Sunday chat, compare them at step 2
  of the Sunday order, and compile the net document. The agent writes and merges the document after
  the cut, at step 12.
- **Both prepare notes,** then compare them in chat and compile the net document with the agreed
  next steps and their owners.
- **The document records** the round counts and the carried keys, not the full ticket list.
- **The agent manages it in the code base** through its own Jira ticket, branch and pull request.

## Fix version in Jira

- **Fix version names each iteration** whose scope includes the ticket, for example `0.2.4`.
- **The values are created once** by the owner: the current and next iterations always exist. At the
  cut the owner releases the current version in Jira and verifies that the next version exists, as
  step 7 says. A released version takes no new fix version entries.
- **The agent sets the current iteration's value when work starts:** when it cuts the branch or
  moves the ticket to In Progress, not when it files a finding. A ticket added to an ongoing
  iteration gets that iteration's value. The master and key test tickets get the iteration's value
  at creation.
- **A carried key** gets the new iteration's value added when it enters the confirmed round.
  Earlier values stay. The key keeps its ticket. No other candidate gets a fix version on Sunday.
- **A completed ticket that does not merge on Sunday** gets the next iteration's value added, so it
  names the iteration that will carry it.
- **A ticket that needs manual testing** carries every iteration value whose round tests it.
