<!-- GENERATED FILE. Do not edit by hand. -->
<!-- Source of truth: .rules/local/quality-gates.md.
     Change a rule there, then run: python scripts/rules.py render -->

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
