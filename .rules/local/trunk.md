# Trunk

- **Trunk is `master`.** It is also the release branch: there is one branch and one commit, and no
  integration/release split to create. `rules.json` records both `trunk` and `release_branch` as
  `master`; split the release branch out when the first tagged release needs it, not before.
- **The history before this onboarding is pre-convention.** One commit, `Initial commit`, with no
  ticket key and no pull request. That is the shape the repository was created in, not drift. The
  convention starts at the onboarding epic in Jira; every change after it carries its ticket key.
- **Why:** a fresh clone with no arguments lands on `master`, which holds the only maintained tree.
  Nothing else exists to be stale.
