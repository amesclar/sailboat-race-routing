<!-- GENERATED FILE. Do not edit by hand. -->
<!-- Source of truth: .rules/core/02-tests.md.
     Change a rule there, then run: python scripts/rules.py render -->

# Tests and gates

The policy here is stack-blind. Which command runs is the stack profile's business: this file says "your
gates", the profile says which command they are, and a stack is named in one place only.

- **Tests ship with the change.** Create or update unit tests for every functional code change without
  waiting to be asked.
- **A task is complete only when the declared gates run and exit 0.** No gates, no completion: a
  repository whose gate commands are unknown is not finished.
- **Run the same checks CI runs before you push.** The commands come from the stack profile
  (`.rules/stack.md`), not from memory.
- **Branch protection is the enforcement:** `develop` and `master` require the checks to pass,
  and nothing is pushed through them.
- **Fix findings; do not hide them.** Never make a check pass by disabling it, lowering a coverage
  threshold or adding a blanket suppression. A suppression needs a one-line reason next to it.
- **Coverage thresholds ratchet up.** Each gate a profile declares in its `coverage-gates` line sits at
  that gate's measured baseline rounded down, so it fails on a drop instead of tolerating one. The
  threshold is that gate's parameter — `backend_coverage`, `frontend_coverage` — and a copy sets only the
  gates it has: no frontend gate, no `frontend_coverage`, and no sentence here claiming one. Raise it in
  the release where the baseline rises above it; lower one only with a linked ticket stating why, and
  record the numbers in that release's notes.
- **One source, generated files.** A value in more than one file is generated from one source, and a test
  fails when a generated file drifts. Do not edit a generated file by hand; change the source and
  regenerate.
- **A how-to is a skill, a what is a rule.** A reusable workflow (a skill, a runbook) explains how to do
  something; a rule says it must be done. Keep the two consistent, and never put the
  same command in both places with different flags.
- **A profile that names no gates cannot satisfy this rule,** and no profile can excuse it.
