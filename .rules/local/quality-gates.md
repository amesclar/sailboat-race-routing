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
- **No lint, test, coverage or dependency-audit gate exists yet.** The repository is documents only;
  `.rules/stack.md` says why each of the four gates has no command, and the first code change replaces
  it with the real ones.
