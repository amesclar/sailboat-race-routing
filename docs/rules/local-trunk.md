<!-- GENERATED FILE. Do not edit by hand. -->
<!-- Source of truth: .rules/local/trunk.md.
     Change a rule there, then run: python scripts/rules.py render -->

# Trunk

- **Trunk is `develop`; a round tests a `testing/<version>` branch; `master` is an old snapshot**
  (SCRUM-1413). Every feature branches from and merges back to `develop` through a pull request.
  `master` receives nothing until user-facing deployment is near. `develop` stays open for code in
  a round; the testing branch is cut from the frozen `develop` commit, and round fixes merge to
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
