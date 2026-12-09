<!-- GENERATED FILE. Do not edit by hand. -->
<!-- Source of truth: .rules/core/01-git.md.
     Change a rule there, then run: python scripts/rules.py render -->

# Git, tickets and branches

Stack-blind: these hold whatever the language, framework or tracker. A repository fills the
placeholders from `rules.json`; it does not rewrite them.

- **A ticket first.** Every change — code, documentation, configuration, these rules — has a ticket in
  Jira. If none exists, create one with a story point estimate before the branch.
- **"Create ticket to …" means plan, not do.** Create it with a thorough plan — scope, steps, decisions
  needed, tests, acceptance criteria, estimate — and put the same plan in your reply. Creating the ticket,
  its links and its child tickets is allowed; unclear scope is a question in the reply.
- **Then wait for direction.** Do not implement, branch or change files for that ticket until the user
  says to proceed ("implement SCRUM-123", "go ahead").
- **Name the owning repository in the tracker's system field.** A ticket carries the repository its change
  lands in, in the tracker's field for it (`System` in Jira), using a value the field already offers. Read
  the options before the write: if the repository has none, stop, name the missing option and the
  repository that needs it, and leave the field unset — a person adds it in the field configuration. Never
  invent the option, create it, substitute a near match or reuse a retired one.
- **The value comes from the ticket, not the checkout:** the owning repository is the one whose code the
  ticket changes.
- **A change that spans repositories gets one ticket per repository,** never one merged in several: each
  carries its own `System` value, estimate and acceptance criteria.
- **One repository keeps one ticket.** The floor is one per repository touched, not a reason to split
  single-repository work.
- **The umbrella stays open until every child is Done.** List each child and its estimate on an unpointed
  epic, and close it only after a read of its children shows all of them Done.
- **A feedback report is a ticket, and its tickets hang off it.** Every ticket triage opens from a
  report names that report as its parent, or carries a `Relates` link when the report is not the
  umbrella, and cites it in the description.
- **A report closes when its work has a home.** When other tickets carry the work, move the report to
  Done once those tickets exist and are linked, naming them in the closing comment — not when the work
  lands.
- **The ticket appears in the branch, the commit and the pull request.** The project key is `SCRUM`.
- **Branch naming:** `feature/SCRUM-123-<description>` or `fix/SCRUM-123-<description>`,
  from an up-to-date `develop`.
- **Commit messages:** `SCRUM-123: <summary>` — the key, a colon, then what changed.
- **Pull request titles:** `[SCRUM-123] <summary>`.
- **Every change goes on a branch** and merges through a pull request. Never commit directly to `develop`
  or `master`, not even for a one-line or rules-only change; uncommitted work there belongs on a
  branch.
- **Nothing is complete until the required checks pass.** Merge only when every check branch protection
  requires is green: rules check. Do not use an administrator bypass; if one seems necessary, ask.
- **Mark the ticket done when the checks pass,** before the merge. Skip one already done, and do not mark
  a partly delivered one done — comment why. If a check fails afterwards or the pull request closes
  unmerged, move it back and say why.
- **Record the merge hash.** Right after the merge, comment `Merged PR #<n> into <target> as <short-hash>`,
  the merge commit on the target branch, not the branch commit.
- **Delete the branch after its merge,** locally and on the remote, as part of completing it — do not wait
  to be asked. Verify it is fully merged first (`git merge-base --is-ancestor`, then `git branch -d`, never
  `-D`); if the check fails, report it and ask instead of forcing.
- **Stacked pull requests:** retarget the dependent pull request to `develop` before deleting the branch it
  was based on, or the merge closes it.
- **Never delete** `develop` or `master`.
- **Estimate every ticket** with Fibonacci story points (1, 2, 3, 5, 8, 13) when you create it, and
  estimate a ticket you pick up that has none. Weigh complexity, uncertainty and work that is not code,
  not line count. Split anything above 8 points.
- **Give the estimate a rationale:** one line at the end of the description, `Estimate: <n> points. <why>.`
- **Create an epic when a ticket is split** into two or more and no existing epic covers the work:
  unpointed, titled for the outcome, listing every child with its estimate and the scope boundary. Set the parent on every resulting ticket, the spike included; a `Relates` link does not
  replace it. A fitting epic wins — do not force pieces into an unrelated one to avoid creating one.
- **Dependencies are links, not prose.** When one ticket cannot start or finish before another, link them:
  `Blocks` when one must be done first (the blocker points at the blocked ticket, which then "is blocked
  by" it), `Relates` for loose or parallel connections. Hierarchy is the parent field, not a link.
- **Check the blockers first.** When you pick up a ticket, read its "is blocked by" links; if a blocker is
  not done, say so before starting and ask how to proceed.
- **Say what you unblocked.** When you finish a ticket, name the tickets it blocked in your summary.
