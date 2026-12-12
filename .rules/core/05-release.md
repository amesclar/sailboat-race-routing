<!-- rule: release -->
# Releases and versions

- **One source for the version.** A `VERSION` file holds plain semver `MAJOR.MINOR.PATCH`, no `v`. Nothing
  else is the version, and it starts at `0.0.0`: the version of record, not the version a running build
  reports.
- **A build reports its commit.** The version an app reports is `VERSION`, a hyphen, then the short hash of
  the commit it was built from — `0.0.0-<hash>` before the first release, `1.2.3-<hash>` after it. The hash
  is the build's `GIT_SHA` when it sets one, otherwise `git rev-parse --short HEAD`; with neither, the
  version is plain `VERSION` and no hash is invented. Health endpoints and the interface report the
  composed value; nothing writes it back into `VERSION`.
- **Keep the manifests in sync with it** using the mechanism the stack profile names, with a test that
  fails when they disagree. The version is never hardcoded in code or markup: the build reads the file.
- **Release notes for every release,** one file per version, covering features, fixes, performance and
  rules, committed with the version bump. A release whose notes are missing is not a release.
- **Tag from the release branch,** `v` plus the contents of `VERSION`, with the notes as the tag message.
- **Dependency updates ride the next release:** they merge into `{trunk}` like any other change.
- **A security fix may go straight to production:** cherry-pick the bump onto a
  `fix/{project_key}-123-<description>` branch from `{release_branch}`, open the pull request against
  `{release_branch}`, and cut a patch release so the image tag and the health endpoint stay traceable.
- **Dependency updates are scheduled, grouped and reviewed:** a weekly bot opens pull requests against
  `{trunk}`, minor and patch bumps grouped per ecosystem, a major version on its own, and the queue is read
  at review time rather than left to age.
- **Deploys are deliberate.** Nothing deploys `{trunk}` automatically; a release is the only routine way
  production changes. Anything else is asked for by name, where the deployment rule allows it.
