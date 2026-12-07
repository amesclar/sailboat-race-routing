<!-- GENERATED FILE. Do not edit by hand. -->
<!-- Source of truth: .rules/local/release.md.
     Change a rule there, then run: python scripts/rules.py render -->

# Releases here

- **Release notes live in `release-notes/<X.Y.Z>.md`** (owner decision, 2026-12-06), one file per
  version, named for the contents of `VERSION`, committed in the pull request that sets it. The
  procedure is `docs/release.md`, and `./dev release` performs its tagging step.
- **The tag carries the commit:** `v<X.Y.Z>-<short sha>`, cut on `master` with the notes as its
  message. The core release rule's tag is the version alone; the owner added the short commit on
  2026-12-06 so a tag names exactly one build and reads as the stamp `/health` reports. A tag is never
  moved or reused.
- **The first release is `0.1.0`,** cut when the first map is available to a user or the first artifact
  is out for a user's review, carrying the `develop` slice at that moment. `0.0.0` is handed to nobody:
  the patch digit moves when a build goes to someone to review.
- **Every release's notes end with a `Review:` line** — `clean`, or the follow-up tickets opened before
  the tag — and `./dev release` refuses notes without one.
