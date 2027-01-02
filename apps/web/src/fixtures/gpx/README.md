# GPX course-import fixtures

The files the import has to read, kept as test data rather than as reference documents for
competitors. The decision they support is [docs/gpx-import.md](../../../../../docs/gpx-import.md)
(SCRUM-747); the import itself is SCRUM-736.

## Files

| File | Provenance | What it exercises |
| --- | --- | --- |
| `2026-RTC-NOR-SI-course-day1.gpx` | Built by this project on 2026-12-09 from a condensed NOR/SI reference table the owner supplied: start off Lydia Shoal, the landmarks to leave to starboard, the Iceberg Point short-course line, finish off Mosquito Pass. The positions are reference and charted points, not race-day buoy or committee-boat positions, and the file is not an organiser's published document. | A route of 12 `rtept` whose `<cmt>` names a rounding side in prose: nine marks say keep to starboard, and the start, the short-course line and the finish say neither. |
| `2026-RTC-NOR-SI-course-day2.gpx` | Built by this project on 2026-12-09 from a condensed day 2 NOR/SI reference table the owner supplied: start off Battleship Island, the two starboard groups, the Patos Lighthouse short-course line along 122 58.280 W, finish between the committee boat and the Lydia Shoal buoy. Reference and charted points, not race-day deployments, and not an organiser's published document. | A route of 14 `rtept` with the same prose notes: eleven marks say keep to starboard, the start and the line say nothing, and the finish says "the committee boat is left on the starboard side" — prose about the committee boat, not a side for the mark, so it stays plain. |
| `round-whidbey-2026-navionics-rte.gpx` | The crew's own export of the 2026 Round Whidbey course, made in the Navionics Boating App and attached to epic SCRUM-741 on 2026-12-07 (attachment 10110). Kept verbatim. | A route of 20 `rtept` with names only: no elevation, no timestamps, names whose numeric suffix is out of order, and a `<time>` inside `<rte>` that GPX 1.1 does not define. |
| `planner-export-sample-course.gpx` | Written by this repository's own exporter, `app.exports.gpx_document`, at commit `ab42a42`: the sample three-mark course off Tacoma, the generic J/120 seed polar, one vector of 205° / 12 kn wind and 14° / 0.58 kn current from 2026-11-07T16:00Z, a 2 % sail-change margin. Its `<desc>` had the old course provenance `(verified)` removed in SCRUM-1454. | Both `<wpt>` and `<trk>` in one file, and a label in `<name>` with the readable mark name in `<desc>`. |
| `plotter-track-multi-segment.gpx` | **Invented** for SCRUM-747. Not a recording of any race. | A `<trk>` with two `<trkseg>`s, elevation and timestamps on every point, a comment, a non-ASCII name, and one position written twice. |
| `marks-only-wpt.gpx` | **Invented** for SCRUM-747, modelled on the shape a NOR mark list takes when only the marks are exported. Not a recording of any race. | Waypoints and nothing else, with the rounding instructions in `<cmt>` and one in `<desc>`. |
| `empty-track.gpx` | **Invented** for SCRUM-747. Not a recording of any race. | A well-formed GPX with no course in it, which is what a device writes when the log never started. |
| `small-rounding-course.gpx` | **Invented** for SCRUM-916. Not a recording of any race. | Six marks over 4.79 nm in San Francisco Bay water the depth grid records, with the second leg drawn straight across Alcatraz and a charted shoal, so the straight chords and the routed line can be compared in one sitting. The file states no rounding side, because a GPX states none. |
| `small-clean-course.gpx` | **Invented** for SCRUM-926 from the water the 2026 Round Whidbey course is sailed on. Not a recording of any race. | Five marks over 3.4 nm west of the north end of Whidbey, with every chord clear of the shipped land grid and of water shallower than a 2 m draft needs. A course the route check passes, for testing in seconds. |
| `small-land-crossing-course.gpx` | **Invented** for SCRUM-926 from the same water. Not a recording of any race. The Start and West mark were moved west into open water in SCRUM-1163 so every mark is in water. | Five marks over 4.9 nm, with the leg from West mark to East mark drawn straight across an island, so the route check names land on leg 2 and the router has to go round. |
| `sample-gpx-course.gpx` | **Invented** for SCRUM-1201 from San Juan Islands water the shipped depth chart records. Not a recording of any race. | Five marks, each showing one rule of section 7: a plain comment sets no side, "leave the island to port" sets port, "keep to starboard" sets starboard, a comment naming both sides sets none and raises the warning for WP04, and a plain finish. Offered as the **Download sample GPX** file in the course card. |

The crew's own file and this repository's own output are real. The two Round the County courses are
built from tables the owner supplied, so they are neither exports nor an organiser's published
document. The four invented files exist because a second real track log was not available; they carry "NOT a
real recording" in their own descriptions so a reader of the file cannot mistake one. No licence
beyond that is claimed for any of them.

## Checksums

| File | SHA-256 |
| --- | --- |
| `2026-RTC-NOR-SI-course-day1.gpx` | `8a7faf6715d3ef6456e63bb57f297d1879a78455862a21e1c44b4318e3f3273b` |
| `2026-RTC-NOR-SI-course-day2.gpx` | `b31c796d4dca7e9e98befe575b9c0b40b41c87178f84c23ff9098d8edf47ef0e` |
| `round-whidbey-2026-navionics-rte.gpx` | `c5b7b169421ebb27e07560d4c76324487c4969b3f2455ec8a70879ee425f95b8` |
| `planner-export-sample-course.gpx` | `b28d9dab6549418e8eeef4d0e0aadd7aa3a2a18939189148d65523b159b1a353` |
| `plotter-track-multi-segment.gpx` | `ff36872c299a3a098cde7017fa52691b86fa999bbc5981219e5c4f927b387b95` |
| `marks-only-wpt.gpx` | `46145aced0caebeebb35ffc4c2d8af184e2070ef81ca1139c101b59130c3093c` |
| `empty-track.gpx` | `da9a8bc6b9804afbe35937867cbc60c9c65d03abca7861f0e0db6bda551ec5cb` |
| `small-rounding-course.gpx` | `2fdc0af9b580a0a63020f1ee18d659b52315e7d58f52b6b1620f0b31fbe32bb2` |
| `small-clean-course.gpx` | `d1c955ea8ae3d58440d9f712a75b6e44ec49babbe66f27424e3a59b57acf7cb7` |
| `small-land-crossing-course.gpx` | `97a0000a396d8f09277b86ed9c0b8bfce6b6cf6175a6bd3cf0e975edf09b8c4e` |
| `sample-gpx-course.gpx` | `53f581221f43122142a773d4a105d0d5147915c308bee0c4d0a145cd03dc7130` |

Check them from the repository root with:

```sh
cd apps/web/src/fixtures/gpx && sha256sum --check <<'SUMS'
8a7faf6715d3ef6456e63bb57f297d1879a78455862a21e1c44b4318e3f3273b  2026-RTC-NOR-SI-course-day1.gpx
b31c796d4dca7e9e98befe575b9c0b40b41c87178f84c23ff9098d8edf47ef0e  2026-RTC-NOR-SI-course-day2.gpx
c5b7b169421ebb27e07560d4c76324487c4969b3f2455ec8a70879ee425f95b8  round-whidbey-2026-navionics-rte.gpx
b28d9dab6549418e8eeef4d0e0aadd7aa3a2a18939189148d65523b159b1a353  planner-export-sample-course.gpx
ff36872c299a3a098cde7017fa52691b86fa999bbc5981219e5c4f927b387b95  plotter-track-multi-segment.gpx
46145aced0caebeebb35ffc4c2d8af184e2070ef81ca1139c101b59130c3093c  marks-only-wpt.gpx
da9a8bc6b9804afbe35937867cbc60c9c65d03abca7861f0e0db6bda551ec5cb  empty-track.gpx
2fdc0af9b580a0a63020f1ee18d659b52315e7d58f52b6b1620f0b31fbe32bb2  small-rounding-course.gpx
d1c955ea8ae3d58440d9f712a75b6e44ec49babbe66f27424e3a59b57acf7cb7  small-clean-course.gpx
97a0000a396d8f09277b86ed9c0b8bfce6b6cf6175a6bd3cf0e975edf09b8c4e  small-land-crossing-course.gpx
53f581221f43122142a773d4a105d0d5147915c308bee0c4d0a145cd03dc7130  sample-gpx-course.gpx
SUMS
```

## What each was measured to be

These are the numbers the decision is written from, as the import rule would read them (route, then
waypoints, then track; consecutive points within 3 m collapsed).

| File | Shape read | Points | Points kept | Notes kept |
| --- | --- | --- | --- | --- |
| `2026-RTC-NOR-SI-course-day1.gpx` | `<rte>` | 12 | 12 | 12 |
| `2026-RTC-NOR-SI-course-day2.gpx` | `<rte>` | 14 | 14 | 14 |
| `round-whidbey-2026-navionics-rte.gpx` | `<rte>` | 20 | 20 | 0 |
| `planner-export-sample-course.gpx` | `<wpt>` | 3 | 3 | 0 |
| `plotter-track-multi-segment.gpx` | `<trk>`, 2 segments | 12 | 11 | 2 |
| `marks-only-wpt.gpx` | `<wpt>` | 5 | 5 | 3 |
| `empty-track.gpx` | none | 0 | 0 | 0 |
| `small-rounding-course.gpx` | `<rte>` | 6 | 6 | 4 |
| `small-clean-course.gpx` | `<rte>` | 5 | 5 | 0 |
| `small-land-crossing-course.gpx` | `<rte>` | 5 | 5 | 1 |
| `sample-gpx-course.gpx` | `<rte>` | 5 | 5 | 5 |
