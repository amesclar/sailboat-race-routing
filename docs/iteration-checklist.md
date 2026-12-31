# Weekly iteration checklist

This page is the agreed working rhythm (SCRUM-1167). The owner and the agent run it at round close
and at the end of one iteration for the next. The binding rules stay in
[release.md](release.md), [`.rules/local/release.md`](../.rules/local/release.md) and
[`.rules/local/agents.md`](../.rules/local/agents.md); if this page and a rule file disagree, the rule
file wins.

**Round names:** **round open** cuts `testing/<version>` from `develop` and records it in
`docs/freeze.json`; **round close** is when the owner closes the master test ticket; the **cut** is
the release tag and merge. The time before round open is the **pre-round**.

## Roles

| Role | What it does |
| --- | --- |
| **Owner** | States the goal, gives input, confirms the next round, prepares retrospective notes, runs the manual test round and closes the master test ticket. Needs no git commands. |
| **`0.2.7-dev`** | Owns code, merges, release cut, shared docs and rules. Creates tickets, branches and pull requests, merges ready work, cuts the release, opens the manual test tickets, records the retrospective and sends the cut summary. |
| **`0.2.7-mt`** | Owns manual testing, test steps and data, round tickets and triage. Runs the pre-flight and the round. |
| **`0.2.7-ux`** | Owns mock-ups, screen reviews, flow and use-case notes. |
| **`0.2.7-other`** | Owns side-line work outside app features. |
| **If the owner edits a file** | The edit goes on the agent's branch, never directly on `develop`. |

Chat names use the iteration version; for 0.2.8 read `0.2.8-dev`, `0.2.8-mt`, `0.2.8-ux` and
`0.2.8-other`. See [chat-ownership.md](chat-ownership.md).

## End-of-iteration sequence

| # | When | Step | Owner |
| --- | --- | --- | --- |
| 1 | Round close | Close the master test ticket when all keys are done; set `round_closed: true` in `docs/freeze.json` | Owner closes; agent records |
| 2 | End of iteration | Prepare retro notes, compare, agree next steps and owners | Owner + agent |
| 3 | End of iteration | Goals review near iteration end (about 30 minutes, before the cut): agree the next iteration goals from the assessment's next steps and scope, and link the candidates on the next `dev-iteration` ticket (SCRUM-1345) | Owner + agent |
| 4 | End of iteration | Review open PRs; read Dependabot alerts and PRs; open tickets for findings | Agent; owner decides major items |
| 5 | End of iteration | Each chat adds one wrap-up comment and merges its findings page; dev writes `docs/retro/YYYY-MM-DD.md` | Each chat; dev owns final retro |
| 6 | Cut | Release PR into the testing branch: set `VERSION`, write notes with `Review:` line, clear `docs/freeze.json`; tag `v<version>-<sha>`; merge testing branch into `develop`; delete it (or keep about a day) | Agent |
| 7 | Cut | Merge ready PRs; mark tickets Done; record merge hash; delete branches | Agent |
| 8 | Cut | Release the current Jira version; confirm the next version exists | Owner |
| 9 | Cut | Package the next round: dev package and manual-test package (20 keys, 4 screens, one refactor slot) | Agent proposes; owner confirms |
| 10 | Next round open | Cut `testing/<next>`; record `docs/freeze.json`; open master and key test tickets; load each key's steps at key start | Agent (mt owns test tickets) |
| 11 | Next round start | Open the next `dev-iteration` ticket (goal, screen priority, scope); link candidates | Agent |
| 12 | After cut | Send the cut summary: version, tag, new master key, carried keys, owner items | Agent |

## The iteration

- **One week, one focus.** The owner states the iteration goal and the one focus at the start.
- **Goal shape** (owner decision, 2026-12-30, SCRUM-1345): each dev goal names one path that is
  scored on the 1 to 5 scale, and one unscored MVP check: plan a Round the County race for the
  Margaret crew with archived weather, and record pass, fail or gaps. Gaps become top candidates
  for the next iteration.
- **Assessment is a snapshot** (owner decision, 2026-12-30, SCRUM-1345): a mid-iteration
  assessment records its figures at one stated time and does not update them.
- **Screen review sign-off** (owner decision, 2026-12-30, SCRUM-1345): a mock-up or screen review
  counts as reviewed when the owner signs off and the sign-off includes the implementation
  tickets created. A Done ticket without that review does not count and goes back to In Review.
- **Round size:** 20 keys, and at most 4 screens (owner decision, 2026-12-28, SCRUM-1413).
- **No weekly copy is needed.** The retrospective records the counts and the carried keys. Jira
  filters give the ticket lists.

## Sunday, in order

1. **Owner goal.** The owner states the next iteration's goal and focus, with one scored path and
   one unscored MVP check per dev goal, from the goals review near iteration end.
2. **Retrospective notes.** The owner and the agent each prepare notes. They compare the notes in
   chat and compile the net retrospective, including the agreed next steps and their owners. See
   [Retrospective](#retrospective) below for what the notes carry and when the check-in happens.
3. **Review open pull requests.** The owner and the agent review each open pull request. It stays
   open until the item is resolved.
4. **Dependencies.** The agent checks GitHub Dependabot alerts and open Dependabot pull requests.
   Green routine updates go to the merge step. For every other finding, the agent opens a Jira
   ticket with the package, the severity and the owner. A finding that needs no code fix closes
   with a link and needs no ticket.
5. **Cut.** The agent writes the version and the release notes section, adds the `Review:` line,
   clears `docs/freeze.json` in the cut pull request into the testing branch, runs `./dev release`
   on that branch, pushes the tag and checks the build stamp as [release.md](release.md) says. The
   cut takes the tested build: the cut pull request changes no app code (owner decision, 2026-12-27,
   SCRUM-1404, option C). Then the agent merges the testing branch into `develop` and deletes it, or
   keeps it about a day for a re-test. `master` stays untouched until user-facing deployment is
   near. If the round did not finish a key, the owner decides: hold the release, or accept it and
   name the carried keys in the notes as not checked by hand. Deploy stays separate and is asked
   for by name.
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
      test ticket and its key test tickets (step 10), the round record (`docs/freeze.json`) and the
      build it tests. Steps load at key start.
    - **Development package:** the ordered ticket list to work on branches during the round — its
      groups and order, what may start now, the blocker cherry-pick path (step 6), the refactor slot
      and Dependabot pull requests. At most one refactor ticket per week, at the end of the
      development package, and never on files an active feature branch changes.
9. **Owner input.** The owner gives input and confirms both packages. For each carried key that
   enters the round, the agent adds the new iteration's fix version; earlier values stay. The
   carried key keeps its ticket and joins the new master's summary table. No other candidate gets a
   fix version on Sunday.
10. **Create the next manual test tickets.** At round open, or earlier so data work and pre-flight
    can run in parallel, the agent opens one master test ticket and one key test ticket per key.
    Both are Tasks, parented to `Iteration MVP`, labelled `manual-test`, `System` set and `Fix
    version` set to the iteration; the master is unpointed and linked `Relates` to the previous
    master. Key test tickets carry story points. The agent does the ticket setup steps below.
    - **Agent: write the master description.** It holds the iteration goal, a summary table at the
      top, the Readiness check block and the setup block, with no separate ticket list. The
      Readiness check names data and step pre-flight, data work and the build; record each result
      on the master or the key test ticket. Run `./dev add-startup SCRUM-<master>` once to write the
      setup block into the description; a second run replaces only that block. Add the summary
      table below the goal and above the Readiness check and setup blocks, one row per key in run
      order in 3 columns: `test key — result`, `dev ticket(s)`, `spawned ticket(s)`. The first cell
      starts with the row number, then the key test ticket and its net result glyph
      (`1. SCRUM-1434 — ❌`); `dev ticket(s)` lists each covered dev ticket with its glyph;
      `spawned ticket(s)` lists follow-ups or `—`. Rows keep their order and a new result adds a
      row at the bottom, so the numbers stay fixed for the round.
    - **Agent: write the key test tickets.** Each is linked `Relates` to the master and to every dev
      ticket the key covers, and its summary is `<version> MT <covered dev keys as CSV>`
      (`0.2.7 MT SCRUM-1103, SCRUM-1104`, no `[agent]`). Its description holds one placeholder line:
      `Steps load when this key's test starts.` Its description carries
      `Estimate: n points. <why>.` at the end, from the estimate guideline in
      [`.rules/local/agents.md`](../.rules/local/agents.md).
    - **Agent: open the testing branch and round record.** Cut `testing/<version>` from the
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
    and the round holds its build until the cut; the cut clears the record (`"round": null`) in the
    cut pull request (step 5).
12. **Record the retrospective.** The agent creates `docs/retro/YYYY-MM-DD.md`, commits on a branch
    from `develop`, opens a pull request, merges it after the required checks pass, and lists it in
    [README.md](README.md).
13. **Send the cut summary.** The agent sends the version and tag, the merge hashes, the new manual
    test ticket key, the carried keys, and each item that waits on the owner.

## Carry-over

- **A carried key goes first** in the next round.
- **A carried key's code is in the round build.** An accepted release names it in its notes as not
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
