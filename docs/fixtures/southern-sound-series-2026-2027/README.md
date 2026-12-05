# Southern Sound Series 2026–2027 — course fixtures

The first real race documents in the repository. The extraction spike (SCRUM-615)
measures what a rule-based parser recovers from them, and the importer (SCRUM-604)
reproduces a course from them. They are kept as test fixtures, not as reference
documentation for competitors.

They are the **series** documents, not Vashon-only: the NOR and the SIs cover all
four races of the 2026–2027 Southern Sound Series, and each course is one section
of the SIs.

## Files

| File | Pages | Extracted text | Size | SHA-256 |
| --- | --- | --- | --- | --- |
| `NOR-2026-2027.pdf` | 4 | 8,507 characters | 202,545 bytes | `f09feccfaa649d2cd0632750f4f2a929a33ee9690c3d889bf0513c7d8972169c` |
| `SI-2026-2027.pdf` | 15 | 24,187 characters | 754,872 bytes | `f48163e79ceb82bb7eef06181e0044e3a7a3c7672220fe7d7f465e5ae19d5f7f` |

- **Source:** https://www.regattanetwork.com/event/31954
- **Retrieved:** 2026-12-05
- **Text extracted with:** pypdf. Both are text PDFs, not scans.
- **Kept because:** they are the documents every course fixture in this repository
  is derived from, and a test must not depend on a network fetch or on one
  person's laptop.

## What they cover

| Race | Date | Host |
| --- | --- | --- |
| Winter Vashon | 5 December 2026 | Tacoma Yacht Club |
| Duwamish Head | 9 January 2027 | Three Tree Point Yacht Club |
| Toliva Shoal | 13 February 2027 | South Sound Sailing Society / Olympia Yacht Club |
| Islands Race | 20 March 2027 | Corinthian Yacht Club Tacoma |

Each course is in SIs section 7. Winter Vashon is 7.1: approximately 30.7 nm,
starting and finishing near Tacoma Yacht Club, racing clockwise around Vashon
Island, with the limiting mark on Allen Shoal left to starboard and the finish
between a blue flag on the TYC dock and an inflatable mark offshore.

## What the SIs settle for the planner

- **Starts are staggered by class, not per boat** (5.2): cruising classes warning
  0925, the first PHRF class 0955, slower PHRF classes first (reverse class
  number), ORC after the last PHRF class, and one class's start may be the next
  class's warning. The boat's own start therefore comes from the crew, confirmed
  against the document — the decision recorded on SCRUM-597.
- **Scoring:** PHRF time-on-distance (9.1); ORC time-on-time on APH ToT (9.2),
  with optional five-band wind ratings chosen by the race committee (9.2.1–9.2.4).
- **Time limit:** 13 hours from a boat's start (8).
- **One distance race each day** (5.1) — the per-leg plan, not a weekend plan.
- **No mark carries a coordinate.** Every position is a named object: Allen Shoal,
  the TYC dock, Dofflemyer Point, government mark #3 off the Nisqually Delta,
  Eagle Island, Blake Island, the TTPYC "C" mark. Positions come from a chart,
  and the crew confirms them (SCRUM-604, SCRUM-615).

## Licence

Neither document carries a copyright or redistribution statement. Both are
published by the organising clubs on Regatta Network for competitors. This
repository is private and holds documents only; the files are kept as test
fixtures and are not redistributed under any licence. If a terms statement
appears in a later edition, quote it here and revisit this note.

## Check that the right files went in

```sh
python3 - <<'PY'
from pypdf import PdfReader
si = "".join(p.extract_text() or "" for p in PdfReader("SI-2026-2027.pdf").pages)
nor = "".join(p.extract_text() or "" for p in PdfReader("NOR-2026-2027.pdf").pages)
for needle in ("7.1.1", "Time-On-Distance", "APH ToT", "Allen Shoal"):
    assert needle in si, needle
assert "Winter Vashon" in nor
print("fixtures OK")
PY
```

## Index

This directory is listed in [`docs/README.md`](../../README.md) (SCRUM-609), whose fixtures
row carries the retrieval date, the checksums and what the SIs settle for the planner.
