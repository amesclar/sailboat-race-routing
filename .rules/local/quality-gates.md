# Quality gates

- **The required check on `master` is `rules check`**, the job in `.github/workflows/rules.yml`.
- **Branch protection is not configured yet.** `master` is unprotected as of this onboarding, so a red
  check does not block a merge; the rules forbid merging red and forbid an administrator bypass, so
  until SCRUM-594 lands the gate is discipline, not enforcement.
- **No lint, test, coverage or dependency-audit gate exists yet.** The repository is documents only;
  `.rules/stack.md` says why each of the four gates has no command, and the first code change replaces
  it with the real ones.
