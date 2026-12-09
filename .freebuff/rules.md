<!-- GENERATED FILE. Do not edit by hand. -->
<!-- Source of truth: the .rules/ layers (core at https://github.com/amesclar/ai-rules v0.2.10, stack python-react, then group and local).
     Change a rule there, then run: python scripts/rules.py render -->

# Project rules for AI coding tools

You must follow every rule below for every task, without waiting to be asked. Every agent tool this
repository supports reads the same generated body.

<!-- from .rules/core/01-git.md -->

<!-- rule: git -->
# Git, tickets and branches

Stack-blind: these hold whatever the language, the framework or the tracker. A repository fills the
placeholders from `rules.json`; it does not rewrite them.

- **A ticket first.** Every change — code, documentation, configuration and these rule files — has a
  ticket in Jira. If it has none, create one with a story point estimate before you create the branch.
- **"Create ticket to …" means plan, not do.** Create it with a thorough plan — scope, steps, decisions
  needed, tests, acceptance criteria and an estimate — and put the same plan in your reply. Creating the
  ticket, its links and its child tickets is allowed; questions about unclear scope go in the reply.
- **Then wait for direction.** Do not implement, branch or change files for that ticket until the user
  explicitly says to proceed (for example "implement SCRUM-123" or "go ahead").
- **Name the owning repository in the tracker's system field.** A ticket carries the repository its change
  lands in, in the field the tracker keeps for it (`System` in Jira), using a value the field already
  offers. Read its options before the write: if the repository has none, stop, name the missing option and
  the repository that needs it, and leave the field unset — a person adds it in the tracker's field
  configuration first. Never invent the option, create it, substitute a near match or reuse a retired one.
- **The value comes from the ticket, not from the checkout:** the owning repository is the one whose code
  the ticket changes, not the one the working copy happens to be.
- **A change that spans repositories gets one ticket per repository,** never one ticket merged in
  several: each carries its own `System` value, its own estimate and its own acceptance criteria, written
  against that repository's copy of the work.
- **One repository keeps one ticket.** The floor is one per repository touched; it is not a reason to
  split single-repository work.
- **The umbrella stays open until every child is Done.** List each child and its estimate on an unpointed
  epic, and close it only after a read of its children shows all of them Done.
- **The ticket appears in the branch, the commit and the pull request.** The project key is
  `SCRUM`.
- **Branch naming:** `feature/SCRUM-123-<description>` or `fix/SCRUM-123-<description>`,
  created from an up-to-date `develop`.
- **Commit messages:** `SCRUM-123: <summary>` — the key, a colon, then what changed.
- **Pull request titles:** `[SCRUM-123] <summary>`.
- **Every change goes on a branch** and is merged through a pull request. Never commit directly to
  `develop` or `master`, not even for a one-line or rules-only change. If you notice uncommitted
  work on either branch, create the branch first and commit there.
- **Nothing is complete until the required checks pass.** Merge only when every check branch protection
  requires is green: rules check. Do not use an administrator bypass; if a bypass seems necessary,
  ask.
- **Mark the ticket done when the checks pass,** before the merge. Skip a ticket that is already done,
  and do not mark one done when the pull request only partly delivers it — comment why instead. If a check
  fails afterwards or the pull request is closed unmerged, move the ticket back and say why.
- **Record the merge hash.** Right after the merge, comment on the ticket:
  `Merged PR #<n> into <target> as <short-hash>`, where the hash is the merge commit on the target branch,
  not the branch commit.
- **Delete the branch after its merge,** locally and on the remote, as part of completing the merge. Do
  not wait to be asked. Verify first that it is fully merged (`git merge-base --is-ancestor`, then
  `git branch -d`, never `-D`); if the check fails, report it and ask instead of forcing.
- **Stacked pull requests:** retarget the dependent pull request to `develop` before deleting the branch
  it was based on, or the merge closes it.
- **Never delete** `develop` or `master`.
- **Estimate every ticket** with Fibonacci story points (1, 2, 3, 5, 8, 13) when you create it, and
  estimate a ticket you pick up that has none. Line count is an anchor, not the definition: weigh
  complexity, uncertainty and work that is not code. Split anything above 8 points.
- **Give the estimate a rationale:** one line at the end of the description,
  `Estimate: <n> points. <why>.`
- **Create an epic when a ticket is split** into two or more tickets and no existing epic covers the
  work: unpointed, titled for the outcome, listing every child with its estimate, the scope boundary and
  what is out of scope. Set the parent on every resulting ticket, the spike included; a `Relates` link
  between the pieces does not replace it. A fitting epic wins — use it rather than making another, but do
  not force pieces into an unrelated epic to avoid creating one.
- **Dependencies are links, not prose.** When one ticket cannot start or finish before another, link them:
  `Blocks` when one must be done first (the blocker points at the blocked ticket, which then "is blocked
  by" it), `Relates` for loose or parallel connections. Hierarchy is the parent field, not a link.
- **Check the blockers first.** When you pick up a ticket, read its "is blocked by" links; if a blocker
  is not done, say so before starting and ask how to proceed.
- **Say what you unblocked.** When you finish a ticket, name the tickets it blocked in your summary.

<!-- from .rules/core/02-tests.md -->

<!-- rule: tests -->
# Tests and gates

The policy here is stack-blind. Which command runs is the stack profile's business: this file says
"your gates", the profile says which command they are, and a stack is named in one place only.

- **Tests ship with the change.** Create or update unit tests for every functional code change without
  waiting to be asked.
- **A task is complete only when the declared gates run and exit 0.** No gates, no completion: a
  repository whose gate commands are unknown is not finished, whatever the code looks like.
- **Run the same checks CI runs before you push.** The commands come from the stack profile
  (`.rules/stack.md`), not from memory.
- **Branch protection is the enforcement:** `develop` and `master` require the checks to pass,
  and nothing is pushed through them.
- **Fix findings; do not hide them.** Never make a check pass by disabling it, lowering a coverage
  threshold or adding a blanket suppression. A suppression needs a one-line reason next to it, in the
  code or the config.
- **Coverage thresholds ratchet up.** Each coverage gate a profile declares in its `coverage-gates`
  line sits at that gate's measured baseline rounded down, so it fails on a drop instead of tolerating
  one. The threshold is that gate's own parameter in `rules.json` — `backend_coverage` for a declared
  backend gate, `frontend_coverage` for a declared frontend gate — and a copy sets only the gates it
  has: no frontend gate, no `frontend_coverage`, and no sentence here claiming one. Raise a threshold
  with the release in which the baseline rises above it; lower one only with a linked ticket that
  states why, and record the new numbers in that release's notes.
- **One source, generated files.** A value that appears in more than one file is generated from one
  source, and a test fails when a generated file drifts. Do not edit a generated file by hand; change the
  source and regenerate.
- **A how-to is a skill, a what is a rule.** A reusable workflow (a skill, a runbook) explains how to do
  something and stays tool-neutral; a rule says it must be done. Keep the two consistent, and never put
  the same command in both places with different flags.
- **A profile that names no gates cannot satisfy this rule,** and there is no profile that can excuse it.

<!-- from .rules/core/03-docs.md -->

<!-- rule: docs -->
# Documentation

- **Documentation moves with the code.** Update the documentation in the same change, before or alongside
  the code, never afterwards.
- **The requirements record is live.** A capability that arrives, changes or leaves gets its requirement
  written down in the project's requirements file, naming the ticket that did it. The section titles are
  fixed by the repository's documentation rule: a new capability joins the matching group rather than
  adding a group.
- **Never complete a change of scope or of a technical dependency without the documentation for it.**
- **The front page stays a front page.** The README says what the project is, shows it, maps its
  architecture and links to the detail; longer material lives in `docs/`, whose index lists every page,
  and every relative link and image path resolves. The repository's documentation rule names the pages
  and the size limit.

<!-- from .rules/core/04-review.md -->

<!-- rule: review -->
# Release review

What the periodic deep review is, when it runs and what it must leave behind. It is not a release gate:
CI gates the release, the review produces tickets.

- **Every release is reviewed automatically.** The gates already run the documented tests, the linters,
  the dependency audits and the image scan; the review adds no blocking step to that list.
- **The deep review runs on a cadence:** every minor release, and any patch that touches dependencies,
  authentication or the content security policy. A handful of times a year.
- **Never by version parity.** An even-numbered patch is not structurally different from an odd one, and
  gating on parity would skip exactly the releases that change dependencies.
- **Between releases,** dependency updates and a periodic audit pass cover drift; the deep review is
  about structure, not advisories.
- **Documentation:** the documentation tests are green, the front page is inside its size limit and names
  only files that exist, every documentation page is still true, and nothing points at a file, route or
  setting that has gone.
- **Dependencies:** every audit is clean or every finding has a ticket; the dependency queue has been read
  and anything stale was merged or closed with a reason.
- **Maintainability on five axes.** *Size* — every source file under about 400 lines (list the
  largest); *duplication* — a helper used twice is shared, not copied; *coupling* — a module's imports
  stay inside its layer, and a service does not reach into the web layer; *coverage and tests* — the gates
  are at or above the measured baseline and no test only asserts a mock; *churn* — the files changed most
  often since the last minor are the ones worth splitting next.
- **Security and configuration:** headers on every response, every exception still justified in a
  comment, rate limits on the proxied endpoints, no secret in the repository or in a client bundle, and
  the deployed service still reporting its configured keys.
- **Record the outcome in one line, in the release notes,** and open every ticket it names before the
  release is tagged:

  ```
  Review: YYYY-MM-DD — clean
  Review: YYYY-MM-DD — follow-ups SCRUM-123, SCRUM-124
  ```

  A clean review says so; it never leaves the line out.
- **Read the override list.** Once a quarter, read every override in `rules.json`; an override nobody can
  explain any more is a rule waiting to be written upstream or dropped.

<!-- from .rules/core/05-release.md; overridden, approved at 2026-12-06 -->

<!-- rule: release -->
# Releases and versions

- **One source for the version.** A `VERSION` file holds plain semver `MAJOR.MINOR.PATCH` with no `v`.
  Nothing else is the version, and it starts at `0.0.0`: it is the version of record, not the version a
  running build reports.
- **A build reports its commit.** The version an app reports is `VERSION` plus `-` plus the short hash
  of the commit it was built from — `0.0.0-<hash>` before the first release, `1.2.3-<hash>` after it.
  The hash is the build's `GIT_SHA` argument when the build sets one, otherwise
  `git rev-parse --short HEAD` from the checkout, and when there is neither the reported version is
  plain `VERSION`: no hash is invented. A health endpoint and anything the interface displays report
  the composed value; nothing writes it back into `VERSION`.
- **Keep the manifests in sync with it** using the mechanism the stack profile names, with a test that
  fails when they disagree. The version is never hardcoded in code or markup: the build reads the file.
- **Release notes for every release,** one file per version, covering features, fixes, performance and
  rules, committed with the version bump. A release whose notes are missing is not a release.
- **Tag from the release branch,** `v` plus the contents of `VERSION` plus `-` plus the short hash of
  the commit being tagged — `v1.2.3-a1b2c3d` — with the notes as the tag message. The hash is the one
  the build reports, so a tag names exactly one build. A tag is never moved or reused.
- **Dependency updates ride the next release:** they merge into `develop` like any other change.
- **A security fix may go straight to production:** cherry-pick the bump onto a
  `fix/SCRUM-123-<description>` branch from `master`, open the pull request against
  `master`, and cut a patch release so the image tag and the health endpoint stay traceable.
- **Dependency updates are scheduled, grouped and reviewed:** a weekly bot opens pull requests against
  `develop`, routine minor and patch bumps grouped per ecosystem, a major version on its own. The queue is
  read at review time rather than left to age.
- **Deploys are deliberate.** Nothing deploys `develop` automatically; a release is the only routine way
  production changes. A deploy from anywhere else is asked for by name, and the repository's deployment
  rule says where that is allowed.

<!-- from .rules/stack.md -->

<!-- profile: python-react -->
<!-- coverage-gates: backend_coverage -->
# Stack profile: python-react (FastAPI and React, one repository)

`apps/api` is a FastAPI service on Python 3.12, locked with uv. `apps/web` is React 19 with
TypeScript, built by Vite, styled with Tailwind CSS 4, and the map is MapLibre GL JS.
`compose.yaml` runs both beside a fixtures service, so the stack needs no network. The store is
SQLite through SQLAlchemy; the JSON API lives under `/v1`.

This file holds only what a change must obey. How the stack works - the evaluator, the router, the
chart shell, the run page, the local loop and their measured numbers - is
`docs/rules/stack-python-react.md`, generated from `.rules/prose/stack.md`. Read it before changing
behaviour; obey this file on every change.

Every command below runs from the repository root, and `.github/workflows/gates.yml` runs the same
strings. Change a gate in one place and change it in the other.

## Gates

1. **Build** - `npm --prefix apps/web run build` runs `tsc --noEmit` and then emits the bundle to
   `apps/web/dist`. The API has nothing to build: it is interpreted, and its container's last step
   is `uvicorn`.
2. **Test** - `uv --directory apps/api run pytest --cov=app --cov-report=term-missing
   --cov-fail-under=100` and `npm --prefix apps/web run test:coverage`
   (`vitest run --coverage`, thresholds in `apps/web/vite.config.ts`, which also collects the copied
   web suites from `apps/web/src/vendor`), plus the copied tool's own API suite,
   `uv --directory apps/api run pytest feedback`.
3. **Lint and format-check** - the API: `uv --directory apps/api run ruff check .` for lint and
   `uv --directory apps/api run ruff format --check .` for formatting, with
   `uv --directory apps/api run mypy .` in strict mode for types. The web:
   `npm --prefix apps/web run lint` (ESLint, flat config) and
   `npm --prefix apps/web run typecheck` (`tsc --noEmit`).
4. **Audit** - `uv --directory apps/api run pip-audit` and
   `npm --prefix apps/web audit --audit-level=high`. Both cover the whole tree, development
   tooling included, and both are run in CI at every pull request.

`rules check` is the required status on `develop` and `master`; `Gates` runs beside it. The images
workflow builds the API, the web bundle and the deploy target on every pull request and push.

## Coverage

One gate is declared: `backend_coverage` at 100%, the API's measured baseline on
2026-12-05. It only ratchets up, so a change that adds code adds its tests in the same change.

No frontend gate is declared: the web's measured baseline is 67% against the upstream floor of 80,
so `apps/web/vite.config.ts` holds a local threshold at 66 instead. Declare `frontend_coverage` only
in the change that lifts the number to 80, which means a real browser suite for the map.

## Tests

- Tests sit beside the code they cover: `apps/api/tests/` for the API, `src/*.test.tsx` for the web.
- Mock every external network call; a test never touches production state or a shared cache.
- `MapCanvas` needs WebGL, so it mounts only outside `MODE === "test"` and its drawing is asserted
  nowhere; a path only a browser, database or device can reach belongs in an integration suite.
- A test asserts behaviour, never that a mock was called, and selects by role, text or
  `data-testid` - never by class.

## Dependencies

- One committed lockfile per ecosystem - `apps/api/uv.lock` and `apps/web/package-lock.json` -
  installed by the lockfile, never edited by hand.
- **Every declared version is an exact pin, never a range.** Python dependencies are `==`; npm
  dependencies are a bare version, with `apps/web/.npmrc` setting `save-exact=true`. A range is a
  promise to resolve something else tomorrow. A version is raised deliberately, in the change that
  needs it, carrying the rebuilt lockfile and the audit run.
- **Images and tools are pinned the same way**: a patch tag for every base image
  (`python:3.12.16-slim`, `node:24.22.1-alpine`, `nginx:1.29.8-alpine`), and the uv binary CI
  installs (`uv==0.13.13`) is the one the API image installs.
- An advisory found by an audit is fixed or pinned, never suppressed.

## Styling

- `apps/web/src/index.css` is the one stylesheet: `@import "tailwindcss"`, the `@theme` block and the
  element defaults in `@layer base`, in that order. A component carries utilities over the token set,
  not a semantic class.
- Every colour comes from a token; a new utility class needs no ticket, a new token does.
- A test never selects by class.

<!-- from .rules/local/agents.md -->

# Agent writes in the tracker

- **An agent marks its own tracker writes.** Every comment, attachment note and description change an
  agent posts begins with `[agent]` on the first line, then the text. The tracker attributes a write to
  the account whose credential made it, and an integration signs in as a person, so the marker is the
  only durable way to tell an agent's note from that person's.
- **The marker is not a signature.** Do not add a name, a model or a vendor after it; the marker says
  who wrote the text, not which tool ran.
- **Do not rewrite a past write to add it.** The marker starts at the next write; editing history to
  make old notes match is the one change that makes the record less honest.
- **A manual test plan is a ticket.** When a change needs checks only a person's eyes can make, the
  agent files them as a ticket rather than handing the plan over in a reply: parented to that change's
  epic, `System` set to the repository the change lands in, left unpointed, with the steps as the
  description and the markers it wants reported back. `docs/manual-checks.md` holds the checks
  themselves, so the ticket points at that section rather than restating it. `./dev checks <section>`
  prints the section under the block every plan starts with — the commands, then the traps to rule
  out — so the description is copy-paste ready and its setup is never retyped from memory.
- **The reason:** a plan that lives only in a reply carries no repository, cannot be marked Done and
  keeps no record of what a tester saw, so nobody can tell afterwards whether it was run at all.
- **The reason for the marker:** a bot account is the alternative and it costs a licensed seat per
  tracker, so a repository with one maintainer marks the writes instead. A copy that does run a bot
  account can drop this rule by override.

<!-- from .rules/local/quality-gates.md -->

# Quality gates

- **The required check on `develop` and `master` is `rules check`**, the job in
  `.github/workflows/rules.yml`.
- **Branch protection requires it on both branches (set 2026-12-05, SCRUM-594 and SCRUM-595).** Each
  branch requires the `rules check` status from the GitHub Actions app (`app_id 15368`); force pushes and
  branch deletion are blocked, and administrator enforcement is off so the single maintainer keeps the
  only bypass. There is no branches-up-to-date requirement, so a green run on an older base still counts.
- **A pull request is required before merging, on both branches (set 2026-12-05, SCRUM-596).** A direct
  push to `develop` or `master` is rejected, so the check cannot be bypassed by pushing past it. The
  requirement asks for 0 approving reviews: the repository has one maintainer and GitHub does not let an
  author approve their own pull request, so a higher count would block every merge. The rule against
  direct pushes is now enforced rather than remembered.
- **The product gates exist from SCRUM-602.** `.github/workflows/gates.yml` runs build, lint, types,
  tests with coverage and the dependency audit for both apps, in the exact form `.rules/stack.md`
  documents. They run on every pull request and on every push to `develop` and `master`.
- **The images build in CI from SCRUM-622.** `.github/workflows/images.yml` builds `apps/api` and
  `apps/web` with Buildx on every pull request and on every push to `develop` and `master`, with no
  registry credentials and a layer cache per app. It is advisory for the same reason as the gate jobs.
- **The stack is smoke-tested in CI from SCRUM-625.** The `stack smoke test` job in the same workflow
  boots the compose stack on the runner and asserts `/health` on 8000, `/health` through nginx on 8080
  and an HTML `/` on 8080, dumping `docker compose ps` and the logs when an assertion fails and always
  bringing the stack down. It proves the containers serve; it does not exercise the map or any path
  that needs a browser.
- **The smoke test creates and reads a boat through `/v1` from SCRUM-627.** After the health checks it
  POSTs a boat to 8000, asserts the 201, the echoed name and the default sail inventory, then lists
  boats through nginx on 8080 at `/api/v1/boats` and asserts the row is there. That covers the router,
  the SQLite write on the `api-data` volume and the `/api` proxy. The stack is torn down with `-v`, so
  the row never outlives the run.
- **The gates run locally from SCRUM-627.** `./dev verify` runs `rules check`, `ruff check`,
  `ruff format --check`, `mypy`, `pytest` with the coverage floor, ESLint, `tsc --noEmit` and `vitest`
  with coverage — the same strings as `gates.yml` and `.rules/stack.md`. It is a convenience, not an
  enforcement: branch protection still requires `rules check` alone.
- **The copied tools are pinned and tested from SCRUM-650.** `.github/workflows/tools.yml` runs
  `python3 scripts/tools.py check`, which refetches every file `tools.lock` names and compares its
  sha256 with the copy, and the copied tool's own suite. SCRUM-700 added `tools tests` to the same
  workflow — `python3 -m unittest discover -s scripts/tests` — which holds each copy against its pin
  without the network, and `./dev verify` runs it. All three are advisory, like the gate jobs.
- **Only `rules check` is required by branch protection.** The `api gates` and `web gates` jobs are
  advisory until the branch-protection rule lists them, so a red product gate does not block a merge
  on its own; the reviewer is currently the enforcement for those. Adding them to the required checks
  changes the repository's merge rules, so it waits for the owner's word.

<!-- from .rules/local/release.md -->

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

<!-- from .rules/local/trunk.md -->

# Trunk

- **Trunk is `develop`; the release branch is `master`.** Every change branches from `develop` and
  merges back into it through a pull request. `master` receives a release merge; work does not land
  there.
- **`develop` is the repository's default branch**, so a fresh clone with no arguments lands on the
  maintained tree.
- **The split exists from the start, on purpose.** The repository has no code yet; without the split the
  first feature would land on the release branch and every release would need a branch cut from it.
- **The history before this split is pre-convention:** one `Initial commit` with no ticket key and no
  pull request, then the onboarding merge. That is the shape the repository was created in, not drift.
  The convention starts at the onboarding epic in Jira; every change after it carries its ticket key.
- **Why:** one integration branch takes many small merges; the release branch takes only reviewed
  releases.

---

# Workflow inventory for Freebuff

Freebuff has no project hooks and does not discover a workflow on its own: this section is generated
from the paths `rules.json` names.
