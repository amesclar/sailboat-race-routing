<!-- GENERATED FILE. Do not edit by hand: change the .rules/ layers at https://github.com/amesclar/ai-rules v0.2.16 for python-react, then run: python scripts/rules.py render -->

# Project rules for AI coding tools

You must follow every rule below for every task, without waiting to be asked. Every agent tool this
repository supports reads the same generated body.

<!-- .rules/core/01-git.md -->
<!-- rule: git -->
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

<!-- .rules/core/02-tests.md -->
<!-- rule: tests -->
# Tests and gates

The policy here is stack-blind. Which command runs is the stack profile's business: this file says "your
gates", the profile says which command they are, and a stack is named in one place only.

- **Tests ship with the change.** Create or update unit tests for every functional code change without
  waiting to be asked.
- **A task is complete only when the declared gates run and exit 0.** No gates, no completion: a
  repository whose gate commands are unknown is not finished.
- **Run the same checks CI runs before you push.** The commands come from the stack profile
  (`.rules/stack.md`), not from memory.
- **Branch protection is the enforcement:** `develop` and `master` require the checks to pass,
  and nothing is pushed through them.
- **Fix findings; do not hide them.** Never make a check pass by disabling it, lowering a coverage
  threshold or adding a blanket suppression. A suppression needs a one-line reason next to it.
- **Coverage thresholds ratchet up.** Each gate a profile declares in its `coverage-gates` line sits at
  that gate's measured baseline rounded down, so it fails on a drop instead of tolerating one. The
  threshold is that gate's parameter — `backend_coverage`, `frontend_coverage` — and a copy sets only the
  gates it has: no frontend gate, no `frontend_coverage`, and no sentence here claiming one. Raise it in
  the release where the baseline rises above it; lower one only with a linked ticket stating why, and
  record the numbers in that release's notes.
- **One source, generated files.** A value in more than one file is generated from one source, and a test
  fails when a generated file drifts. Do not edit a generated file by hand; change the source and
  regenerate.
- **A how-to is a skill, a what is a rule.** A reusable workflow (a skill, a runbook) explains how to do
  something; a rule says it must be done. Keep the two consistent, and never put the
  same command in both places with different flags.
- **A profile that names no gates cannot satisfy this rule,** and no profile can excuse it.

<!-- .rules/core/03-docs.md -->
<!-- rule: docs -->
# Documentation

- **Documentation moves with the code.** Update it in the same change, before or alongside the code, never
  afterwards.
- **The requirements record is live.** A capability that arrives, changes or leaves gets its requirement
  written in the project's requirements file, naming the ticket that did it. The repository's documentation
  rule fixes the section titles: a new capability joins the matching group rather than adding one.
- **Never complete a change of scope or of a technical dependency without its documentation.**
- **The front page stays a front page.** The README says what the project is, shows it, states its
  architecture decisions and links to the detail; longer material lives in `docs/`, whose index lists
  every page, and every relative link and image path resolves. The repository's documentation rule names
  the pages and the size limit.
- **Architecture is decisions, not files.** Five to eight bullets the tree cannot give — runtime and
  deployment shape, storage, the load-bearing boundaries and their invariants, external limits, the
  assumption with its error budget, exposure — each ending in the page that owns the detail. A layout map
  stays at the top level, one line per entry and role rather than inventory; a per-file inventory lives
  in `docs/` or the directory's own README, never on the front page.
- **A documentation test checks paths and links, not front-page coverage.** It may assert that a
  documented path exists and that every page in `docs/` is indexed; it may not require every module to be
  named in the README, which spends the size limit on file names.

<!-- .rules/core/04-review.md -->
<!-- rule: review -->
# Release review

What the periodic deep review is, when it runs and what it leaves behind. It is not a release gate: CI
gates the release; the review produces tickets.

- **Every release is reviewed automatically.** The gates already run the tests, linters, dependency
  audits and image scan; the review adds no blocking step.
- **The deep review runs on a cadence:** every minor release, and any patch that touches dependencies,
  authentication or the content security policy. A handful of times a year.
- **Never by version parity.** An even patch is not structurally different from an odd one,
  and parity would skip exactly the releases that change dependencies.
- **Between releases,** dependency updates and a periodic audit cover drift; the review is about
  structure, not advisories.
- **Documentation:** the documentation tests are green, the front page is inside its size limit and names
  only files that exist, every page is still true, and nothing points at a file, route or setting that has
  gone.
- **Dependencies:** every audit is clean or every finding has a ticket; the dependency queue has been read
  and anything stale merged or closed with a reason.
- **Maintainability on five axes.** *Size* — every source file under about 400 lines (list the
  largest); *duplication* — a helper used twice is shared, not copied; *coupling* — a module's imports stay
  inside its layer, and a service does not reach into the web layer; *coverage and tests* — the gates are
  at or above the measured baseline and no test just asserts a mock; *churn* — the files changed most
  often since the last minor are the ones to split next.
- **Security and configuration:** headers on every response, every exception justified in a comment, rate
  limits on the proxied endpoints, no secret in the repository or a client bundle, and the deployed service
  still reporting its configured keys.
- **Record the outcome in one line, in the release notes,** and open every ticket it names before the
  release is tagged:

  ```
  Review: YYYY-MM-DD — clean
  Review: YYYY-MM-DD — follow-ups SCRUM-123, SCRUM-124
  ```

  A clean review says so; it never leaves the line out.
- **Read the override list.** Once a quarter, read every override in `rules.json`; one nobody can explain
  is a rule to write upstream or drop.

<!-- .rules/core/05-release.md; overridden, approved at 2026-12-06 -->
<!-- overridden: release by Fred Ames (2026-12-06) -->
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

<!-- .rules/stack.md -->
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

<!-- .rules/local/agents.md -->
# Agent writes in the tracker

- **An agent marks its own tracker writes.** Every comment, attachment note and description change an
  agent posts begins with `[agent]` on line 1. The tracker names the account, not the tool; an
  integration signs in as a person, so the marker tells an agent's note from a person's.
- **The marker is not a signature.** Do not add a name, a model or a vendor; it says who wrote the
  text, not which tool ran.
- **Do not rewrite a past write to add it.** The marker starts at the next write; editing old notes
  to match makes the record less honest.
- **Number steps and Scope lists.** Number each step and Scope item (`1.`, `2.`) in every ticket
  description; refer to one as `SCRUM-XXXX step N`. Other lists may use bullets.
- **A round has a master test ticket and one key test ticket per key** (SCRUM-1348). The agent
  opens them at round open, or earlier so data work and pre-flight run in parallel. Both are Tasks,
  parented to `Iteration MVP`, labelled `manual-test`, `System` set, `Fix version` to the
  iteration, `Delivery phase` `MVP`; the master is unpointed, the key tickets pointed.
- **The master test ticket is the round's home.** It is linked `Relates` to the previous master.
  Its description holds the iteration goal, a Readiness check block (data and step pre-flight, data
  work and the build), the setup block and a summary table of the key test tickets; there is no
  separate list. The agent runs `./dev add-startup SCRUM-<master>` at round open; a second run
  replaces only the setup block. The agent updates the table as keys close. The tester closes the
  master ticket when every key is done; the agent never closes it and names an open previous round.
- **One key per shared test** (owner, 2026-12-26, SCRUM-1389). Group keys by the tester's sitting,
  not by dev ticket: steps that share one setup and one screen are one key ticket, linked to every
  dev ticket they cover. A step that repeats a check made at another key is trimmed to the new
  facts and names that key.
- **A key test ticket carries one key's steps in its description.** It is linked `Relates` to the
  master and to every dev ticket the key covers, and its summary is `<version> MT <covered dev keys
  as CSV>` (`0.2.7 MT SCRUM-1103, SCRUM-1104`, no `[agent]`). At creation the description holds one
  placeholder line: `Steps load when this key's test starts.` The agent estimates the key at
  creation from the net set of activities across the dev tickets it covers, with
  `Estimate: n points. <why>.`; the owner may change it; no 13: 1 simple validation, 2 short flow on
  one screen without special setup, 3 special setup or manual steps, 5 card or form validation, 8
  full page validation (expand/collapse and expanded form). At key start the agent runs
  `./dev steps SCRUM-<master> SCRUM-<key-section> SCRUM-<key-ticket>`: the description then starts
  with `[agent]`, the linked line `For environment setup see SCRUM-<master>.` and the steps from
  that heading of `docs/manual-checks.md`. The tester edits the description in place, may remove
  the `[agent]` line when starting, and closes the key ticket when complete. A later run keeps line 1 and the pointer line and replaces the steps. The agent
  assesses findings, updates the steps and keeps the tester's marks, opens follow-ups linked
  `Relates` to the key ticket, reads the closed key ticket and updates the master summary table.
- **A carried key keeps its ticket.** A carried, pushed or waived key is not Done: it stays open,
  joins the next master's summary table, is linked `Relates` to the new master, and its `Fix
  version` adds the version it is pushed into while earlier values stay. A key dropped from the
  plan closes as Won't Do with a one-line reason, also not Done.
- **A screenshot attaches to the key test ticket** whose test it shows.
- **A development ticket for the next iteration.** At round close, when the master test ticket
  closes, the agent opens it beside the manual test ticket: labelled `dev-iteration`, parented to
  `Iteration MVP`, `System` set, left unpointed. Its description holds the goal, the screen priority
  list, the scope boundary and pointers to this file and the round rules in
  `.rules/local/release.md`; candidate tickets are linked with `Relates`, not listed in prose. At the
  next cut, the new manual test ticket copies its content.
- **Carry-over.** A carried key goes first and is tested by the next round's end; two deferrals put
  it at the top of the priority list; a new finding's clock starts when its fix enters the pool.
- **Fix version marks iteration scope.** Set the current iteration when work starts or the ticket
  joins; add the next on carry-over and when a completed ticket misses Sunday's merge; keep
  earlier values.
- **A regression ticket opens each round** (SCRUM-1065).
- **Pause rule.** If a step does not sound right, pause and ask before running it (SCRUM-1413).
- **The reason:** a plan in a reply carries no repository, cannot be Done and keeps no record of
  what a tester saw.
- **The reason for the marker:** a bot account costs a seat per tracker, so one maintainer marks
  the writes; a copy with a bot account drops this rule.

<!-- .rules/local/chat.md -->
# Timestamps in a chat reply

- **Open every chat reply with the local time.** The first line is `[YYYY-MM-DD HH:MM ZONE]`, read
  from the machine's clock when the reply starts, with the zone named and the offset it carries. The
  reply is that of its first line, so the stamp is not added at the end.
- **The stamp is for the reader, not product data.** It carries the reader's zone. The rule that
  product times are stored in UTC and shown in the event's local zone does not apply here.
- **Chat only.** A tracker write keeps `[agent]` on its first line and needs no stamp. A ticket, a page
  or a comment carries its own date where it needs one; a reply that becomes a page drops the stamp.

<!-- .rules/local/planning.md -->
# Planning, reports and the MVP epics

- **A change rides its owning ticket.** A ticket is the unit of work: its branch, commit, pull
  request and follow-ups stay on it until it is Done. Open a new ticket only for a new outcome;
  after Done, follow-ups go in one new ticket grouped by theme.
- **A test-step fix rides the round test ticket** (owner decision, 2026-12-25). A wrong step, setup
  or test-data line in `docs/manual-checks.md` is not a new outcome: it goes under the master test
  ticket of the round, or the key test ticket where key tickets hold the steps. No new ticket.
- **A dev ticket carries over at most two iterations** (2026-12-27): a ticket open past two
  iterations is closed Won't Do or re-scoped in a comment; test keys keep their rule.
- **Delivery phase** (owner decision, 2026-12-23): a required select field at create, with values
  `MVP`, `MVP +1` and `Not Applicable`. Set it on every new ticket; a ticket without a value goes
  on the next report for the owner.
- **The MVP epics.** `Iteration MVP` holds the round tickets. `UX MVP`, `Data MVP`, `Router MVP`,
  `Validation MVP`, `Tooling MVP` and `Platform MVP` hold the work of each area. A candidate ticket
  stays under its area epic; the `dev-iteration` ticket links to its candidates with `Relates`.
- **The ticket shuffle** (2026-12-23): re-parent open tickets under SCRUM-832 to their area epic
  with Delivery phase `MVP`; send the rest to the owner; re-parent round manual test tickets to
  `Iteration MVP`; set the new epics to `MVP`.
- **The Delivery phase review at each cut** (2026-12-23): before packaging, the agent scans the open
  `MVP +1` tickets. It closes finished or superseded ones as Done with the evidence in a comment and
  sets `Not Applicable`; it names the Won't Do candidates for the owner's word; it posts the rest,
  grouped by area epic with age and last update. The owner pulls a ticket back to MVP by changing
  its Delivery phase. The delivery-phase cut reviews `Not Applicable` tickets the same way.
- **`Not Applicable`** covers work in another repository and parking-lot ideas for this one. A
  parking-lot epic stays open until the delivery-phase review says otherwise.
- **The report goes to chat.** At the start of the owner's day, and when an outcome changes, the
  cut slips, or a slip moves another ticket out of the iteration window, post:
  - **List A:** tickets changed since the last report, except those that moved to Done.
  - **List B:** tickets that need the owner's guidance.
- **Changes the agent makes without asking.** The agent may change acceptance criteria and the
  estimate; note it on the ticket.
- **An unclear ticket.** Post one comment with the reading and options, then wait. It goes on List B.
- **Story points measure the iteration.** Development velocity is Done development points per
  iteration; key test points do not count. The manual test measure is Done key test points per
  iteration and its ratio to Done development points. Both compare with the prior iteration.
- **One refactor ticket per iteration at most.** It covers a code area the planned work does not
  touch. More needs the owner's word; if no area fits, the `dev-iteration` ticket says so.
- **Estimates at round close** (SCRUM-1413): before the retrospective, add missing story points to
  Done development tickets.
- **Agree the ticket breakdown first** (2026-12-26, SCRUM-1374): in a planning or review chat, do
  not create tickets while questions are open. Converge on a summary, then create the agreed tickets
  with estimates. A concrete defect or blocker is still a ticket.

<!-- .rules/local/quality-gates.md -->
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
- **Product gates (SCRUM-602).** `.github/workflows/gates.yml` runs build, lint, types, tests with
  coverage and the dependency audit for both apps, in the exact form `.rules/stack.md` documents,
  on every pull request and push to `develop` or `master`.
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
- **The gates run locally from SCRUM-627.** `./dev verify` runs the gates in `.rules/stack.md`, the
  same strings as `gates.yml`, plus `./dev data check`. It is a convenience, not an enforcement:
  branch protection still requires `rules check` alone.
- **The copied tools are pinned and tested from SCRUM-650.** `.github/workflows/tools.yml` runs
  `python3 scripts/tools.py check`, which refetches every file `tools.lock` names and compares its
  sha256 with the copy, and the copied tool's own suite. SCRUM-700 added `tools tests` to the same
  workflow — `python3 -m unittest discover -s scripts/tests` — which holds each copy against its pin
  without the network, and `./dev verify` runs it. All three are advisory, like the gate jobs.
- **The testing branch gets the same checks (SCRUM-1413).** Every pull request runs `rules check`
  and gates; the freeze guard blocks coding only into the testing branch named in
  `docs/freeze.json`, not `develop`.
- **Only `rules check` is required by branch protection.** The `api gates` and `web gates` jobs are
  advisory until branch protection lists them, so a red product gate does not block a merge; the
  reviewer enforces them. Adding them to required checks waits for the owner's word.

## Test data

- **A ticket brings its data.** A ticket that adds or changes a screen, a plan, a course or a step adds
  the set that state needs to `fixtures/data/manifest.json`, or names the set that gives it
  (SCRUM-1077). The test reads the same set, never a copy.
- **The check is a gate.** `./dev data check` runs in `./dev verify`: a listed file that went, or a
  data file the manifest does not name, fails.

<!-- .rules/local/release.md -->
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
- **Round names** (SCRUM-1413): **round open** cuts `testing/<version>` from `develop` and records
  round, `VERSION`, commit, branch, opened and `round_closed` in `docs/freeze.json`; **round close**
  is the owner closing the master test ticket; the **cut** is the release tag and merge. A round
  tests `testing/<version>`, not `develop`; `develop` stays open. One round at a time, one week max.
- **Doc, data, step and test fixes:** merge to `develop`, then the same change into the testing
  branch (pull request), merge, delete the feature branch. No agreement.
- **Blocker code fix:** feature branch to `develop`, merge, then cherry-pick to the testing branch
  after the owner agrees in chat. The pull request carries `freeze-exception`; record the commit in
  `docs/freeze.json` and the master test ticket; affected keys re-run.
- **The release is the tested build** (SCRUM-1404, option C): the cut pull request into the testing
  branch sets `VERSION`, keeps both manifests in step, writes that version's section with its
  `Review:` line and clears the record (`"round": null`); it changes no other code. `./dev release`
  tags it on the testing branch; merge the testing branch into `develop`; delete it, or keep it
  about a day for a re-test. `master` stays untouched until user-facing deployment is near.
- **A carried key is an owner decision at the cut:** its code is in the round build. The owner
  holds the release, or accepts it and names the carried keys in the notes as not checked by hand.
- **A blocker code fix needs the owner in chat** (2026-12-23): the owner names the ticket; it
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

<!-- .rules/local/trunk.md -->
# Trunk

- **Trunk is `develop`; a round tests a `testing/<version>` branch; `master` is an old snapshot**
  (SCRUM-1413). Every feature branches from and merges back to `develop` through a pull request.
  `master` receives nothing until user-facing deployment is near. `develop` stays open for code in
  a round; the testing branch is cut from the `develop` commit, and round fixes merge to
  `develop` then the testing branch (`.rules/local/release.md`).
- **`develop` is the repository's default branch**, so a fresh clone with no arguments lands on the
  maintained tree.
- **The split exists from the start.** Without it the first feature would land on the release branch
  and every release would need a branch cut from it.
- **History before the split is pre-convention:** one `Initial commit` with no ticket key and no pull
  request, then the onboarding merge. The convention starts at the onboarding epic in Jira; every
  change after it carries its ticket key.
- **Why:** `develop` takes many small merges; the testing branch is the round's stable build;
  `master` waits for deployment.

---

# Workflow inventory for Freebuff

Freebuff has no project hooks and does not discover a workflow on its own: this section is generated
from the paths `rules.json` names.
