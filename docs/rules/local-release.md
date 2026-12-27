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
- **A release tags the version `develop` carries:** its pull request adds the date and the `Review:`
  line, and bumps nothing.
- **Every release's section ends with a `Review:` line** — `clean`, or the follow-up tickets opened
  before the tag — and `./dev release` refuses a section without one.
- **A manual round freezes `develop`** (SCRUM-1058, SCRUM-1404): while a round is open, and until the
  cut, only docs and non-code changes merge; a coding change waits on its branch, small and rebased,
  with its pull request unmerged, so the tested build hash does not change. The freeze ends at the
  cut, not when the round ticket closes. One round at a time, one week max.
- **The release is the tested build** (owner decision, 2026-12-27, SCRUM-1404, option C): the cut
  takes the frozen build. Its pull request sets `VERSION`, keeps both manifests in step, writes that
  version's section with its `Review:` line and clears `docs/freeze.json` (`"round": null`); it
  changes no other code. `./dev release` tags it; the freeze lifts when the cut merges. Held pull
  requests merge after the cut, in priority order, small and rebased; the next round opens on the new
  build hash.
- **A carried key is an owner decision at the cut:** its code is still in the frozen build. The owner
  holds the release, or accepts it and names the carried keys in the notes as not checked by hand.
- **A freeze exception needs the owner in chat** (2026-12-23): the owner names the ticket. It
  qualifies only when it blocks a current-round step or fixes a tested screen that is wrong; no new
  feature or nice-to-have, one per round. Its pull request carries `freeze-exception`, records its
  commit in `docs/freeze.json` and the round ticket; only the affected section re-runs, later sections
  are checked for impact.
- **A `dev-iteration` ticket holds the next iteration's work** (2026-12-23): opened at the
  ceremony beside the manual test ticket under `Iteration MVP`, labelled `dev-iteration`,
  unpointed; `.rules/local/agents.md` gives its shape.
- **`docs/freeze.json` names the open round and build**, or null; `scripts/freeze.py check` refuses a
  coding pull request.
- **A master manual test ticket per iteration and one key test ticket per key** (SCRUM-922,
  SCRUM-1348), labelled `manual-test`, the master linked `Relates` to the previous one;
  `.rules/local/agents.md` gives their shape.
- **A cut names the round it opens.** The reply to a cut gives the version, the new manual test ticket
  by key, and each item that waits on the owner during the round: a decision, a held pull request, a
  step the build cannot test, and the round before it if still open.
