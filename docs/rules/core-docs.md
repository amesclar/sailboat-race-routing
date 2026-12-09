<!-- GENERATED FILE. Do not edit by hand. -->
<!-- Source of truth: .rules/core/03-docs.md.
     Change a rule there, then run: python scripts/rules.py render -->

# Documentation

- **Documentation moves with the code.** Update it in the same change, before or alongside the code, never
  afterwards.
- **The requirements record is live.** A capability that arrives, changes or leaves gets its requirement
  written in the project's requirements file, naming the ticket that did it. The repository's documentation
  rule fixes the section titles: a new capability joins the matching group rather than adding one.
- **Never complete a change of scope or of a technical dependency without its documentation.**
- **The front page stays a front page.** The README says what the project is, shows it, states its
  architecture decisions and links to the detail; longer material lives in `docs/`, whose index lists
  every page, and every relative link and image path resolves. The repository's documentation rule names
  the pages and the size limit.
- **Architecture is decisions, not files.** Five to eight bullets the tree cannot give — runtime and
  deployment shape, storage, the load-bearing boundaries and their invariants, external limits, the
  assumption with its error budget, exposure — each ending in the page that owns the detail. A layout map
  stays at the top level, one line per entry and role rather than inventory; a per-file inventory lives
  in `docs/` or the directory's own README, never on the front page.
- **A documentation test checks paths and links, not front-page coverage.** It may assert that a
  documented path exists and that every page in `docs/` is indexed; it may not require every module to be
  named in the README, which spends the size limit on file names.
