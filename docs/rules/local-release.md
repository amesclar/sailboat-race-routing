<!-- GENERATED FILE. Do not edit by hand. -->
<!-- Source of truth: .rules/local/release.md.
     Change a rule there, then run: python scripts/rules.py render -->

# Releases here

- **Release notes live in `docs/release-notes/<X.Y.Z>.md`** (owner decision, 2026-12-06), one file per
  version, named for the contents of `VERSION`, committed in the pull request that sets it. The
  procedure is `docs/release.md`, and `./dev release` performs its tagging step.
- **Every merge into `develop` moves the patch digit** (owner decision, 2026-12-09, SCRUM-894). The
  pull request that lands a change sets `VERSION` one patch step above the `develop` it branched from,
  keeps `apps/api/pyproject.toml` and `apps/web/package.json` in step, and writes that version's notes
  in the same pull request. The number in the top bar then names the merge a person is looking at,
  without reading the hash beside it.
- **`0.1.0` was the first release,** cut on 2026-12-06 when the first map was available to a user.
  `0.0.0` was handed to nobody.
- **A release tags the version `develop` carries,** so its notes already exist: the release pull
  request adds the release date and the `Review:` line to them, and bumps nothing.
- **Every release's notes end with a `Review:` line** — `clean`, or the follow-up tickets opened before
  the tag — and `./dev release` refuses notes without one.
