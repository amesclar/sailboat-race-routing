<!-- GENERATED FILE. Do not edit by hand. -->
<!-- Source of truth: .rules/local/release.md.
     Change a rule there, then run: python scripts/rules.py render -->

# Releases here

- **Release notes live in `docs/release-notes.md`** (SCRUM-922): one `## <X.Y.Z>` section per release,
  newest first, named for `VERSION` and written in the pull request that sets it; `./dev release`
  tags it.
- **An iteration is the release unit** (SCRUM-922): its last merge sets `VERSION`, keeps both
  manifests in step, and writes that version's section. Merges before it bump nothing; the top bar
  names the iteration and the hash names the build.
- **A release tags the version `develop` carries:** its pull request adds the date and `Review:`
  line, and bumps nothing.
- **Every release's section ends with a `Review:` line** — `clean`, or the follow-up tickets opened
  before the tag — and `./dev release` refuses a section without one.
- **A manual round tests a `testing/<version>` branch, not `develop`** (SCRUM-1413): the branch is
  cut from the frozen `develop` commit and `docs/freeze.json` records round, `VERSION`, commit,
  branch, opened date and `round_closed`. `develop` stays open for code. One round at a time, one
  week max.
- **Doc, data, step and test fixes:** merge to `develop`, then the same change into the testing
  branch (pull request), merge, delete the feature branch. No agreement.
- **Blocker code fix:** feature branch to `develop`, merge, then cherry-pick to the testing branch
  after the owner agrees in chat. The pull request carries `freeze-exception`; record the commit in
  `docs/freeze.json` and on the master test ticket; affected keys re-run.
- **The release is the tested build** (SCRUM-1404, option C): the cut pull request into the testing
  branch sets `VERSION`, keeps both manifests in step, writes that version's section with its
  `Review:` line and clears the record (`"round": null`); it changes no other code. `./dev release`
  tags it on the testing branch; merge the testing branch into `develop`; delete it, or keep it
  about a day for a re-test. `master` stays untouched until user-facing deployment is near.
- **A closed round stays frozen:** when the owner closes the master test ticket,
  `docs/freeze.json` sets `round_closed: true`; `freeze.py status` says "round closed, freeze until
  cut". `develop` stays open.
- **A carried key is an owner decision at the cut:** its code is in the frozen build. The owner
  holds the release, or accepts it and names the carried keys in the notes as not checked by hand.
- **A freeze exception needs the owner in chat** (2026-12-23): the owner names the ticket; it
  qualifies only when it blocks a current-round step or fixes a tested screen that is wrong; no new
  feature or nice-to-have, one per round.
- **One end-of-iteration ticket per iteration** (SCRUM-1413): the shared wrap-up/check-in ticket
  opens at round close, when the master test ticket closes; it holds the next iteration's work and
  the chat wrap-up. For 0.2.7, SCRUM-1413 covers the 0.2.6 wrap-up and 0.2.7 start.
- **A master manual test ticket per iteration and one key test ticket per key** (SCRUM-922,
  SCRUM-1348), labelled `manual-test`, the master linked `Relates` to the previous one;
  `.rules/local/agents.md` gives their shape.
- **A cut names the round it opens.** The reply gives the version, tag, the new manual test ticket
  by key, and each item that waits on the owner: a decision, a carry-over, a step the build cannot
  test, and the previous round if still open.
