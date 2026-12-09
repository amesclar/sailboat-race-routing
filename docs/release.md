# Releases

One product, one version, one tag. The API and the web ship from one commit in one Compose stack, so
there is no per-component version to keep in step: [`VERSION`](../VERSION) is the version, and the
top bar, `/health`, the images and the tag all read it or derive from it.

## Notes and tags

- **`docs/release-notes/<X.Y.Z>.md`** is where a release's notes live: one file per version, named for the
  contents of `VERSION`, committed in the pull request that sets it. A release whose notes are missing
  is not a release, and `./dev release` refuses to tag one.
- **The tag is `v<X.Y.Z>-<short sha>`** — `v0.1.0-2b0da1f`. The commit is part of the name because the
  stamp in the top bar and at `/health` is `<version>-<sha>`: the tag and the build's own identity are
  then the same string, and two builds of one version cannot share a tag. It is created on `master`
  from the release commit, with the notes file as its message, and it is never moved.
- **Every release's notes end with a `Review:` line** — `Review: 2026-12-06 — clean`, or `— follow-ups
  SCRUM-123` with every follow-up ticket opened before the tag. A minor release gets the deep review
  (`.rules/core/04-review.md`); the line is what makes that visible to whoever reads the notes.
- **Every merge into `develop` moves the patch digit** (SCRUM-894). The pull request sets `VERSION`,
  `apps/api/pyproject.toml` and `apps/web/package.json` one patch step above the `develop` it branched
  from, and writes that version's notes, so the number in the top bar changes with every integrated
  change and a screenshot names its merge without a hash. `0.0.0` was handed to nobody.

## The first release: 0.1.0

`0.1.0` was cut on 2026-12-06, when the first map was available to a user. What it carries is the
`develop` slice at that cut: the boat and its polar, a course taken from the SI/NOR documents and confirmed on the map, wind
and current with their provenance, the fixed-track schedule with GPX, CSV and the printable cockpit
sheet, the isochrone route saved as a run, and the build stamp with the feedback link.

What `0.1.0` does not carry, because it does not exist yet: the routed course drawn back on the page
(the route is an API answer, and the page still posts plans rather than routes), chart data for the
land check, the plotter's own limits, and a deployed instance for the crew — a release ships an image,
not a host ([deploy.md](deploy.md)). Those arrive in later releases, each with its own notes.

## Cutting a release

1. **A ticket** for the release, naming the `develop` slice it takes, because every change has one.
2. **The `Review:` line in one pull request into `develop`**: the version and its notes arrived with
   the merge that set them, so the pull request adds the release date and the `Review:` line to
   `docs/release-notes/<X.Y.Z>.md`, with `./dev verify` green. Nothing bumps here.
3. **The release merge**: merge `develop` into `master`. Nothing else lands on `master`.
4. **The tag, on `master`, with a clean tree**: `./dev release`. It refuses a tree that is not on
   `master`, a tree with uncommitted changes (the tag's hash would stop being the build's stamp), a
   `VERSION` still at `0.0.0`, a missing notes file, a notes file with no `Review:` line, and a tag
   that already exists. Otherwise it creates `v<X.Y.Z>-<sha>` with the notes as the message, and
   prints the tag and the stamp the build will report.
5. **Push the tag**: `git push origin v<X.Y.Z>-<sha>`. The repository has no registry, so the tag is
   the artifact that names the build.
6. **Check the build you tagged**: run the stack from that commit and confirm the top bar and `/health`
   both read `<X.Y.Z>-<sha>`, with no `-dirty` on either.
7. **On the ticket**: `Released <X.Y.Z> as v<X.Y.Z>-<sha>`, beside the merge hash.

`develop` deploys nothing, and no tag is a deploy: a release is the only routine way production
changes, and the deploy itself is asked for by name.

## The notes template

```markdown
# 0.1.0

Built from `develop` as `0.1.0-<sha>`. Released YYYY-MM-DD on `master` as `v0.1.0-<sha>`.

## Features

- What a crew can now do that it could not before, in their words rather than the module's.

## Fixes

- What was wrong, and what it does instead.

## Performance

- What got faster or cheaper, and how it was measured.

## Rules

- A rule, a gate or a threshold that changed, with the ticket and the new numbers.

Review: YYYY-MM-DD — clean
```

A section with nothing to say is dropped rather than left empty; the `Review:` line never is.

**The notes are written when the version is set, not when it is tagged.** A merge's notes open with the
build they belong to and say what the merge changed; the release pull request adds the `Released` line
when it is cut.
