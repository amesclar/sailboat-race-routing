<!-- GENERATED FILE. Do not edit by hand. -->
<!-- Source of truth: .rules/local/trunk.md.
     Change a rule there, then run: python scripts/rules.py render -->

# Trunk

- **Trunk is `develop`; a round tests a `testing/<version>` branch; `master` is an old snapshot**
  (SCRUM-1413). Every feature branches from and merges back to `develop` through a pull request.
  `master` receives nothing until user-facing deployment is near. `develop` stays open for code in
  a round; the testing branch is cut from `develop`, and round fixes merge to `develop` then the
  testing branch (`.rules/local/release.md`).
- **`develop` is the repository's default branch**, so a fresh clone lands on the maintained tree.
- **History before the split is pre-convention:** one `Initial commit`, then the onboarding merge.
  After it every change carries its ticket key and a pull request.
