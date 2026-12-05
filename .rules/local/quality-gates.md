# Quality gates

- **The required check on `master` is `rules check`**, the job in `.github/workflows/rules.yml`.
- **Branch protection requires it (set 2026-12-05, SCRUM-594).** `master` requires the `rules check`
  status from the GitHub Actions app (`app_id 15368`); force pushes and branch deletion are blocked, and
  administrator enforcement is off so the single maintainer keeps the only bypass. There is no
  branches-up-to-date requirement, so a green run on an older base still counts.
- **Direct pushes are still possible.** The protection requires the check for merges of pull requests;
  it does not require a pull request before merging, so a user with write access can still push a commit
  straight to `master`. The rule against direct pushes is therefore discipline, not enforcement, until a
  pull-request requirement is added.
- **No lint, test, coverage or dependency-audit gate exists yet.** The repository is documents only;
  `.rules/stack.md` says why each of the four gates has no command, and the first code change replaces
  it with the real ones.
