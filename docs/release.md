# Releases

One product, one version, one tag. The API and the web ship from one commit in one Compose stack, so
there is no per-component version to keep in step: [`VERSION`](../VERSION) is the version, and the
page's footer, `/health`, the images and the tag all read it or derive from it.

## Notes and tags

- **`docs/release-notes.md`** is where a release's notes live: one document, one `## <X.Y.Z>` section
  per release, newest first, named for the contents of `VERSION` and written in the pull request that
  sets it. A release whose section is missing is not a release, and `./dev release` refuses to tag one.
- **The tag is `v<X.Y.Z>-<short sha>`** — `v0.1.0-2b0da1f`. The commit is part of the name because the
  stamp in the page's footer and at `/health` is `<version>-<sha>`: the tag and the build's own identity are
  then the same string, and two builds of one version cannot share a tag. It is created on `master`
  from the release commit, with the notes file as its message, and it is never moved.
- **Every release's notes end with a `Review:` line** — `Review: 2026-12-06 — clean`, or `— follow-ups
  SCRUM-123` with every follow-up ticket opened before the tag. A minor release gets the deep review
  (`.rules/core/04-review.md`); the line is what makes that visible to whoever reads the notes.
- **An iteration is the release unit** (SCRUM-922, replacing the per-merge bump of SCRUM-894). The
  last merge of an iteration sets `VERSION`, keeps `apps/api/pyproject.toml` and
  `apps/web/package.json` in step, and writes that version's section. Merges before it bump nothing,
  so the number in the footer names the iteration a crew tests, and the hash beside it names the
  exact build. `0.0.0` was handed to nobody.

## The first release: 0.1.0

`0.1.0` was cut on 2026-12-06, when the first map was available to a user. What it carries is the
`develop` slice at that cut: the boat and its polar, a course taken from the SI/NOR documents and confirmed on the map, wind
and current with their provenance, the fixed-track schedule with GPX, CSV and the printable cockpit
sheet, the isochrone route saved as a run, and the build stamp with the feedback link.

What `0.1.0` did not carry, because none of it existed at that cut: the routed course drawn back on
the page, chart data for the land check, the plotter's own limits, and a deployed instance for the
crew — a release ships an image, not a host ([deploy.md](deploy.md)). Each arrived in a later
release, and [release-notes.md](release-notes.md) names the one that carried it.

## The manual-round freeze (SCRUM-1058)

A manual round freezes `develop` while it is open, so the build the tester resets to cannot move
under the round. [`docs/freeze.json`](freeze.json) records the open round, its `VERSION` and its
commit, and the round ticket carries the same build from `./dev reset` (`checkout:` and `served:`).
The freeze starts when the round opens and ends when the cut merges (owner decision, 2026-12-27,
SCRUM-1404).

- **Documentation and non-coding changes still merge:** docs, rules, manual checks, tests, test
  data, scripts and CI. They cannot change what the stack builds or serves.
- **A coding change waits on its branch,** small and rebased, with its pull request unmerged,
  until the cut, so the tested build hash does not change. That includes `apps/api/app`,
  `apps/web/src` outside its tests and test fixtures, dependencies, build config, images, Compose,
  deploy and `VERSION`.
- **One exception: a change the owner asks for by name in chat** (2026-12-23). It qualifies only
  when it blocks a current-round step or fixes a tested screen that is wrong; no new feature and no
  nice-to-have; one exception per round. Its pull request carries the label `freeze-exception`;
  `scripts/freeze.py` lets it through. The new commit is recorded in `docs/freeze.json` and on the
  round ticket, and only the affected section is re-run; later sections are checked for impact.
- **At the cut, the release is the frozen build** (owner decision, 2026-12-27, SCRUM-1404, option C).
  The cut pull request sets `VERSION`, keeps both manifests in step, writes that version's section
  with its `Review:` line and clears the freeze record; it changes no other code. `./dev release`
  tags it; the freeze lifts when the cut merges. Held pull requests merge after the cut, in priority
  order, small and rebased, and the next round opens on the new build hash.
- **A carried key is an owner decision at the cut.** Its code is still in the frozen build. The owner
  either holds the release, or accepts it; an accepted release names the carried keys in its notes
  as not checked by hand.
- **The gate is the `rules check` job:** it runs `python3 scripts/freeze.py check` on every pull
  request. It reads `docs/freeze.json` and fails a coding diff while a round is open unless the
  pull request carries the label.
- **The cut clears the freeze record** with `"round": null` in `docs/freeze.json` in the cut pull
  request. One round is open at a time, capped at one week.
- **A docs merge moves the hash, not the code.** A documentation or non-coding merge after the
  freeze starts gives `develop` and the page stamp a new commit beside the same `VERSION`; the app
  code is still the frozen one. `docs/freeze.json` keeps the commit the code was frozen at, and the
  round ticket notes any new hash the tester resets to.

## Cutting a release

1. **A ticket** for the release, naming the `develop` slice it takes, because every change has one.
2. **The `Review:` line in one pull request into `develop`**: the version and its notes arrived with
   the merge that set them, so the pull request adds the release date and the `Review:` line to that
   version's section of `docs/release-notes.md`, with `./dev verify` green. Nothing bumps here.
3. **The release merge**: merge `develop` into `master`. Nothing else lands on `master`.
4. **The tag, on `master`, with a clean tree**: `./dev release`. It refuses a tree that is not on
   `master`, a tree with uncommitted changes (the tag's hash would stop being the build's stamp), a
   `VERSION` still at `0.0.0`, a missing section, a section with no `Review:` line, and a tag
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

**The notes are written when the iteration's version is set, not when it is tagged.** A section opens
with the build it belongs to and says what the iteration carries; the release pull request adds the
`Released` line when it is cut.
