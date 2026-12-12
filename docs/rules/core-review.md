<!-- GENERATED FILE. Do not edit by hand. -->
<!-- Source of truth: .rules/core/04-review.md.
     Change a rule there, then run: python scripts/rules.py render -->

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
