<!-- profile: docs -->
<!-- coverage-gates: none -->
# Stack profile: docs (documents only, no toolchain yet)

For this repository at onboarding: it ships documents, not an artifact, so no gate has a command yet.
This is the `generic` starting point, filled in honestly rather than with invented tooling. Replace it
with the real gates in the change that adds the first code, and propose that profile upstream.

## Gates

1. **Build** — none: no artifact is built. The deliverable is the front page, the Markdown and the
   architecture documents in `docs/`.
2. **Test** — none: there is no suite. `python scripts/rules.py check` is the only automated check, and
   it is the rules gate, not a test gate; it does not pretend to cover anything.
3. **Lint and format-check** — none: no linter is configured. None is invented before the stack is
   chosen; the first code change adds the project's own linter and its exact command here.
4. **Audit** — none: there is no dependency manifest. `scripts/rules.py` is standard library only, so
   the repository has no ecosystem to audit.

## Tests

- Tests live beside the code they cover, in the runner the project already uses.
- Mock every external network call; a test never touches production state or a shared cache.
- A path only a real browser, database or device can reach belongs in an integration suite, run against
  a built artifact with the outside world stubbed.

## Dependencies

- One lockfile per ecosystem, committed, installed by the lockfile, never edited by hand.
- The audit runs over the whole tree, development tooling included.
