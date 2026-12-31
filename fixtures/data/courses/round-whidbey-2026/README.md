# Round Whidbey 2026 — the 65 nm course, the sprint and the alternate

Three GPX files for the 2026 Round Whidbey Race, 30 May 2026, built from the Sailing Instructions and
the Notice of Race the owner supplied on 2026-12-12 (SCRUM-1079). Each file holds only the marks the
documents name: no bends, no invented turning points. It is planning data, not an organiser's published
document and not a race-day deployment.

## What the documents say

Quoted from the owner's SI, which takes precedence over the NOR where they differ:

> **4. THE COURSE** The committee boat will be anchored off West Beach at Deception Pass, within 0.5 nm
> south of Deception Island. The course then proceeds down the west side of Whidbey Island to its
> southern tip at Possession Point, then north up the east side of Whidbey Island to the entrance of Oak
> Harbor. The green buoys at Partridge Point, Double Bluff, Scatchet Head and Possession Point must all
> be kept to port. The course is 65 nautical miles.
>
> Alternate course: "Along Whidbey" In case the winds are too high to sail out Deception Pass as
> determined by the race committee, the start will be in the vicinity of the Committee Boat, around the
> northeast end of Whidbey Island (Hoypus Point) and race down the east side of Whidbey Island, to round
> Gedney Island in either direction and return to the posted finish line. The distance is approximately
> 54 nautical miles.
>
> **5. THE START** The start line will be between an orange flag on the Committee Boat and an orange or
> yellow inflatable mark within 200 yards of the Committee Boat. The starting area will be within 0.5 nm
> south of Deception Island. The start sequence shall be in accordance with RRS 26 with the warning
> signal at 9:00 a.m.
>
> **6. THE FINISH** The finish line is at Latitude 48° 15.44' N west of the Coast Guard buoy R-2 at the
> entrance to Oak Harbor. Each boat is required to record their GPS finish time when crossing Latitude
> 48° 15.44' N leaving R-2 to starboard.
>
> **7. HALFWAY POINT** After leaving Scatchet Head buoy to port, record your GPS time when crossing
> 122 26.00' W longitude. This time will be used for "Whidbey Sprint" results and will also be used to
> constitute a race in the event no boat in a class finishes the full course.
>
> **10. SCORING** Scoring will be by lowest corrected time in each class, using time on distance (65
> nautical miles for complete course). The shortened course scoring will be calculated using time on
> distance (36 nautical miles).

Quoted from the owner's NOR:

> **COURSE:** The race will start Saturday morning between a committee boat and an orange mark
> approximately 0.5 nm South of Deception Island. Competitors will sail counterclockwise, keeping
> Whidbey Island to port, finishing abeam the Oak Harbor Coast Guard Buoy R-2.

## The files

| File | Marks | Kept to port | Straight chords | SI distance |
| --- | --- | --- | --- | --- |
| `round-whidbey-2026.gpx` | 7 | 4 | 62.0 nm | 65 nm |
| `round-whidbey-2026-sprint.gpx` | 5 | 3 | 35.9 nm | 36 nm |
| `round-whidbey-2026-along-whidbey.gpx` | 3 | 0 | 45.4 nm | about 54 nm |

**The two numbers are different things.** The straight chords are the length of the lines between these
reference marks, which is what the planner draws before it routes. The SI distance is the figure
time-on-distance scoring uses. Score with the SI's number and plan with the chart's: a route that
follows the water is not the chord it replaces. The gap is widest on the alternate, where the SI's 54 nm
is a sailed line down the east side of Whidbey Island and the file's two chords cut the corners of
Saratoga Passage.

The sprint is the 65 nm course's own first four marks, then a finish on the 122 26.00' W line. It is
not a different course: the file is a convenience, so the shortened result and the Whidbey Sprint can be
planned without editing the finish by hand.

## Seven marks, not eighteen

An earlier draft of this set held 18 points copied from the crew's export, including six bends that
steered the leg round a drying shoal. This set is minimal: the start, the four green buoys the SI names,
the two lines to log, and on the alternate one place to turn. A bend in the file adds nothing a plan
cannot find for itself, and each extra point is one more thing that can be wrong.

## Rounding sides

The four port roundings of the 65 nm course are the green buoys the SI names. Those notes say "keep to
port" because the import reads a side into the mark's rounding constraint, and the SI gives that side.
The sprint keeps the three it passes.

The halfway line and the finish line carry no rounding side: each is a time to log, so its note says
what to log and nothing about a side. The SI leaves buoy R-2 on the starboard side at the finish, and
the note says that as prose about the buoy. Gedney Island has no side either, because SI 4 allows either
direction; a plan can try both.

No note says "to starboard", so no mark takes a starboard constraint.

## Where the positions come from

Most marks are points of the crew's own export of this course,
`apps/web/src/fixtures/gpx/round-whidbey-2026-navionics-rte.gpx`, which the repository has held since
2026-12-07. Four are that export moved off the shore, and two are new, because the documents give the
alternate course no position at all:

| Mark | Crew export | In the file | Why |
| --- | --- | --- | --- |
| Start - Deception Pass | 48.400198 N, 122.672493 W | 48.400198 N, 122.675199 W | 0.2 km west, out of a cell the grid calls shore |
| Double Bluff buoy | 47.964271 N, 122.555870 W | 47.964271 N, 122.558553 W | 0.2 km west, out of a shore cell |
| Possession Point buoy | 47.894040 N, 122.386166 W | 47.891345 N, 122.386166 W | 0.3 km south, out of a shore cell |
| Scatchet Head line | 47.904331 N, 122.433333 W | 47.899839 N, 122.433333 W | 0.5 km south along the SI meridian, out of a shore cell; the longitude is unchanged |
| Start - off Hoypus Point | none | 48.370000 N, 122.564000 W | nearest water the grid reads as water, 2.3 nm south-south-east of 48 24.0 N, 122 36.0 W on the Hoypus Point shore; 9.1 m deep on the recorded chart |
| Gedney Island mark | none | 47.990000 N, 122.316000 W | 1.6 km south of the island's southern shore on the grid, clear of the shore cells; 91.4 m deep |

Every mark's own 1 km cell and the eight cells round it are water on the GLOBE grid, so the grid does
not call any mark shore. The check below proves that, and names the grid file it read.

Two consequences to keep in mind:

- **A mark is a place, not a buoy.** The four green buoys move on their moorings, and the committee
  boat moves on the day. The file puts a boat at the right corner of the island; the race committee
  puts the mark.
- **The start of the alternate is an approximation.** The SI puts the line "in the vicinity of the
  Committee Boat" and publishes no position. The narrow water at Hoypus Point is inside the 1 km grid's
  shore cells, so a mark there would be refused by a plan. The file starts in the nearest water the
  grid reads as water instead, and the note says so.

## Load one, and plan it

The page parses a GPX in the browser, so a course is imported by hand and not posted by the loader
([test-data.md](../../../../docs/test-data.md) says why).

```sh
./dev data list                                              # the three sets
./dev data paths round-whidbey-2026                          # the files behind one
./dev data load round-whidbey-2026                           # prints the full path to choose
./dev data load round-whidbey-2026-sprint
./dev data load round-whidbey-2026-along-whidbey
```

Then, on the run page, press **Upload GPX**, then **Marks for course**, choose the path the command printed, and answer
**Replace them with the file** when the chart already holds marks. A course read from the route says
how many marks it read and how many took their rounding side from their note: 7 and 4, 5 and 3, or 3
and 0.

The water is Admiralty Inlet and Puget Sound, which the shipped depth grid records, so a route check
runs. The recorded conditions are for the San Juan Islands in November 2026, so a plan on 30 May 2026
asks the forecast service for that weekend and needs the network; `./dev up --recorded` does not answer
for it.

## Check the files

```sh
cd fixtures/data/courses/round-whidbey-2026 && python3 - <<'PY'
import math
import re
import xml.etree.ElementTree as ET
import zlib

NS = {"g": "http://www.topografix.com/GPX/1/1"}
FILES = {  # file: (marks, notes that keep a mark to port)
    "round-whidbey-2026.gpx": (7, 4),
    "round-whidbey-2026-sprint.gpx": (5, 3),
    "round-whidbey-2026-along-whidbey.gpx": (3, 0),
}
LINE = 122 + 26.00 / 60
FINISH = 48 + 15.44 / 60
CELL = 180.0 / 21_600
ROWS, COLS = 21_600, 43_200
bits = zlib.decompress(open("../../../../apps/api/app/data/land_mask_1km.bin.z", "rb").read())


def land(lat, lon):
    """Whether the 1 km GLOBE cell holding a position is land."""
    row = min(ROWS - 1, max(0, math.floor((90.0 - lat) / CELL)))
    col = min(COLS - 1, max(0, math.floor((lon + 180.0) / CELL)))
    index = row * COLS + col
    return bool((bits[index >> 3] >> (index & 7)) & 1)


def load(name):
    """One route: each point as (name, lat, lon, note)."""
    route = ET.parse(name).getroot().findall(".//g:rtept", NS)
    assert route, f"{name}: no route"
    return [(pt.findtext("g:name", "", NS), float(pt.get("lat")), float(pt.get("lon")),
             pt.findtext("g:cmt", "", NS)) for pt in route]


def nm(a, b):
    """Great-circle distance between two points, in nautical miles."""
    r = 3440.065
    la1, lo1, la2, lo2 = map(math.radians, (a[1], a[2], b[1], b[2]))
    h = math.sin((la2 - la1) / 2) ** 2 + math.cos(la1) * math.cos(la2) * math.sin((lo2 - lo1) / 2) ** 2
    return 2 * r * math.asin(math.sqrt(h))


for name, (marks, port) in FILES.items():
    points = load(name)
    sides = sum(1 for point in points if re.search(r"to port|port rounding", point[3], re.I))
    assert len(points) == marks, f"{name}: {len(points)} marks, expected {marks}"
    assert sides == port, f"{name}: {sides} port notes, expected {port}"
    assert not re.search(r"to starboard", " ".join(point[3] for point in points), re.I)

    for point in points:
        for dlat in (-CELL, 0.0, CELL):
            for dlon in (-CELL, 0.0, CELL):
                assert not land(point[1] + dlat, point[2] + dlon), (
                    f"{name}: {point[0]} sits in a cell the 1 km grid calls land"
                )

    length = sum(nm(points[i], points[i + 1]) for i in range(len(points) - 1))
    print(f"{name}: {len(points)} marks, {sides} to port, {length:.1f} nm of chords, no mark on shore")

    if name != "round-whidbey-2026-along-whidbey.gpx":
        line = next(point for point in points if "Scatchet Head line" in point[0])
        assert abs(-line[2] - LINE) < 1e-6, f"{name}: the line is on {-line[2]:.6f} W"
        assert "not a side" in line[3], f"{name}: the line's note does not say it is a time to log"

    if name != "round-whidbey-2026-sprint.gpx":
        finish = points[-1]
        assert finish[0].startswith("Finish"), f"{name}: the course does not end on the finish"
        assert abs(finish[1] - FINISH) < 1e-5, f"{name}: the finish is at {finish[1]:.5f} N"
        assert "not a side" in finish[3], f"{name}: the finish note does not say it is a time to log"

line = next(point for point in load("round-whidbey-2026.gpx") if "Scatchet Head line" in point[0])
assert "not a side" in load("round-whidbey-2026-sprint.gpx")[-1][3], "the sprint finish is not a line"
print(f"the lines are on {-line[2]:.5f} W and 48 15.44 N; the sprint ends on the first")
PY
```

## Licence

The SI and the NOR were supplied by the owner for this planning use. Neither is published by the
organising club here, and no licence beyond that use is claimed. The positions come from the crew's own
export, kept in this repository beside the other GPX fixtures.
