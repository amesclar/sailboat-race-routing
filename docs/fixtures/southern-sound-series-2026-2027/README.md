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

## What the crew must place (SCRUM-619)

SI 7.1 names seven route points and prints a coordinate for none of them. This is the inventory the
place library is built for: every one of them is either placed by a person from a chart or written
down as unplaceable with a reason, and the confirmation gate refuses a course that leaves one
unaccounted for.

| Named in SI 7.1 | What it is | Rounding | Position in the text | Can be placed in advance? |
| --- | --- | --- | --- | --- |
| RC Signal Boat | Start line, west end (7.1.1.2) | leave to port | none | yes — the boat is on station at a known dock |
| Inflatable mark north of the signal boat | Start line, east end (7.1.1.2) | — | none | yes |
| Blue flag, north-east end of the TYC dock | Finish line (7.1.1.3) | — | none | yes |
| Inflatable mark offshore | Finish line (7.1.1.3) | — | none | yes, as an approximate position |
| Inflatable mark on Allen Shoal | Limiting mark, about ½ nm north of the ferry dock at the north end of Vashon (7.1.1.4) | leave to starboard | none | yes — the shoal is charted |
| North End RC boat | About 200 yd north of the limiting mark (7.1.1.5) | — | none | **no** — it is anchored on the day, and the SI makes it conditional |
| Southern tip of Blake Island | Shortened-course finish (7.1.2) | — | none | yes — the headland is charted |

**The finding:** six of the seven can be turned into coordinates from a chart, and the seventh —
the North End committee boat — exists only on the day, so it is the case the workspace's
"cannot be placed from the chart" path is for. The importer carries one of these points as a course
leg (the Allen Shoal limiting mark, fixture `fixtures/intake/winter-vashon-2026.json`); the start and
finish ends live in `start_line` and `finish_line`, and the crew adds them to the course as marks so
the route has a beginning and an end.

**What was and was not done.** The seven points above were read from the SI's text and classified
here. None was clicked onto a map in this change: the workspace was built and tested under jsdom,
which has no WebGL, so the map is never instantiated there. Placing these seven points through the
run page is the first thing a person should do with it, and the resulting places are what the
router (SCRUM-601) consumes.

## Licence

Neither document carries a copyright or redistribution statement. Both are
published by the organising clubs on Regatta Network for competitors, and no
licence grants redistribution.

**The repository is public**, so both PDFs are publicly readable here and are
carried by every clone, even though nothing licenses that. Keeping the files is a
deliberate trade — a test must not depend on a network fetch or on one person's
laptop — and the alternative has not been taken: commit the extracted text a test
needs and leave the PDFs out. Until the owner settles which of the two it is,
the files stay with this caveat and no licence. If a terms statement appears in a
later edition, quote it here and revisit this note.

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
