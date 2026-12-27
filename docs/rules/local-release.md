<!-- GENERATED FILE. Do not edit by hand. -->
<!-- Source of truth: .rules/local/release.md.
     Change a rule there, then run: python scripts/rules.py render -->

# Releases here

- **Release notes live in `docs/release-notes.md`** (owner decision, 2026-12-09, SCRUM-922): one
  document, one `## <X.Y.Z>` section per release, newest first, named for `VERSION` and written in the
  pull request that sets it. `docs/release.md` is the procedure; `./dev release` tags the section.
- **An iteration is the release unit** (owner decision, 2026-12-09, SCRUM-922, replacing the per-merge
  bump of SCRUM-894). The iteration's last merge sets `VERSION`, keeps both manifests in step, and
  writes that version's section. Merges before it bump nothing, so the top bar names the iteration
  and the hash beside it names the build.
- **`0.1.0` was the first release,** cut on 2026-12-06. `0.0.0` was handed to nobody. `0.1.1` to
  `0.1.22` moved the patch digit per merge; `0.2.0` is the first per-iteration release.
- **A release tags the version `develop` carries:** its release pull request adds the date and the
  `Review:` line to that section, and bumps nothing.
- **Every release's section ends with a `Review:` line** — `clean`, or the follow-up tickets opened
  before the tag — and `./dev release` refuses a section without one.
- **A manual round freezes `develop`** (SCRUM-1058): while a round is open, only docs and non-code
  changes merge; a coding change waits on its branch, small and rebased, with its pull request
  unmerged, so the tested build hash does not change. At the cut, after the last key is reviewed,
  queued requests merge in priority order. One round at a time, one week max.
- **A freeze exception needs the owner in chat** (2026-12-23): the owner names the ticket. It
  qualifies only when it blocks a current-round step or fixes a tested screen that is wrong. No new
  feature, no nice-to-have, one exception per round. Its pull request carries `freeze-exception`,
  records its commit in `docs/freeze.json` and the round ticket, and only the affected section
  re-runs; later sections are checked for impact.
- **The cut closes the round and opens the next** (2026-12-23): the cut pull request sets `VERSION`,
  keeps both manifests in step and writes that version's section with its `Review:` line;
  `./dev release` tags it; the freeze lifts; the next round opens on the new build hash.
- **A `dev-iteration` ticket holds the next iteration's work** (2026-12-23): opened at the
  end-of-iteration ceremony beside the manual test ticket under the `Iteration MVP` epic, labelled
  `dev-iteration`, unpointed; `.rules/local/agents.md` gives its shape.
- **`docs/freeze.json` names the open round and build**, or null; `scripts/freeze.py check` refuses a
  coding pull request.
- **A master manual test ticket per iteration and one key test ticket per key** (SCRUM-922,
  SCRUM-1348), labelled `manual-test`, the master linked `Relates` to the previous one;
  `.rules/local/agents.md` gives their shape.
- **A cut names the round it opens.** The reply to a cut gives the version, the new manual test ticket
  by key, and each item that waits on the owner before or during the round: a decision, a held pull
  request, a step the build cannot test, and the round before it if still open.
