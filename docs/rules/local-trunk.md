<!-- GENERATED FILE. Do not edit by hand. -->
<!-- Source of truth: .rules/local/trunk.md.
     Change a rule there, then run: python scripts/rules.py render -->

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
