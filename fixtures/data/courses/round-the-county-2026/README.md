# Round the County 2026 — the two courses, long and short

The four GPX courses for the 2026 Round the County, built from the SI excerpt the owner supplied on
2026-12-12 (SCRUM-1078) and the reference positions this repository already held. They are planning
data, not an organiser's published document and not a race-day deployment.

## What the SI says

Quoted from the owner's excerpt, with the paragraph breaks the excerpt had:

> **Saturday course (Race 1)**
>
> Start: off Lydia Shoal, between the Lydia Shoal buoy and the race committee boat.
> Leave to STARBOARD: Blakely Island, James Island, Kellett Ledge Buoy, Kellett Ledge, Davidson
> Rock, Colville Island, Lopez Island.
> Short-course (halfway) line: a bearing line pointing true south from Iceberg Point, Lopez Island,
> on longitude 122° 53.656' W (122° 53' 39" W). Record your time to the second when your GPS
> longitude becomes greater than 122° 53.656' W.
> Then leave to STARBOARD: Long Island, San Juan Island.
> Finish: off the south end of Mosquito Pass, between the race committee boat and a temporary
> orange pyramid buoy.
> Distance for time-on-distance scoring: 31.4 nm full course, 15.03 nm short course.
>
> **Sunday course (Race 2)**
>
> Start: off the east side of Battleship Island, between the race committee boat and a temporary
> orange pyramid buoy.
> Leave to STARBOARD: Danger Shoal buoy, Stuart Island, Waldron Island, Skipjack Island, Patos
> Island.
> Short-course (halfway) line: a bearing line pointing true north from Patos Lighthouse, on
> longitude 122° 58.280' W (122° 58' 17" W). Record your time to the second when your GPS
> longitude becomes less than 122° 58.280' W.
> Then leave to STARBOARD: Clements Reef Buoy, Clements Reef, Matia Island, Clark Island, Sisters
> Islands, Orcas Island.
> Finish: between the race committee boat and the Lydia Shoal buoy. Leave the race committee boat
> to STARBOARD.
> Distance for time-on-distance scoring: 34.3 nm full course, 17.14 nm short course.

## The files

| File | Day | Marks | Kept to starboard | Straight chords | SI scored distance |
| --- | --- | --- | --- | --- | --- |
| `day-1-long.gpx` | Saturday | 12 | 9 | 35.3 nm | 31.4 nm |
| `day-1-short.gpx` | Saturday | 9 | 7 | 20.7 nm | 15.03 nm |
| `day-2-long.gpx` | Sunday | 14 | 11 | 39.2 nm | 34.3 nm |
| `day-2-short.gpx` | Sunday | 7 | 5 | 17.8 nm | 17.14 nm |

**The two numbers are different things.** The straight chords are the length of the lines between
these reference marks, which is what the planner draws before it routes. The SI distance is the
figure time-on-distance scoring uses. Score with the SI's number and plan with the chart's: a route
that follows the water is not the chord it replaces.

## The short course is a course on its own

The committee sets one course for the day. When the conditions call for it, Saturday is the short
course and not the long one, and Sunday works the same way. So each short file is a complete course
with its own finish, and not a measurement taken during the long one:

- `day-1-short.gpx` sails the Saturday marks and finishes on the line that runs true south from
  Iceberg Point along 122° 53.656' W.
- `day-2-short.gpx` sails the Sunday marks and finishes on the line that runs true north from Patos
  Lighthouse along 122° 58.280' W.

A short file and its long file share their marks, in the same order, at the same positions. Only the
last mark differs: it is the finish on the line, and its name says so.

The line marks carry no rounding side. A note that says "to starboard" sets a routing constraint on
that mark, and a line is a time to log, not a mark to round, so those notes say what to log and
nothing about a side. The mark before the line carries the cornering side.

## Where the positions come from

The SI prints a coordinate for the two lines and for nothing else. Every other position is a
reference or charted point this repository already held, in
`apps/web/src/fixtures/gpx/2026-RTC-NOR-SI-course-day1.gpx` and `…-day2.gpx`, which were built from
an earlier condensed table the owner supplied. No new position was invented for this change.

Those two older files stay. `apps/web/src/gpx.test.ts` imports them, and `docs/gpx-import.md` and
`docs/manual-checks.md` use them, so they are the import tests' fixtures. The four files here are the
planning copies beside them: the same positions, split into the long and the short course of each
day, with notes that say what to log rather than what to round.

## Marks on land (SCRUM-1395)

Nine island marks sat on land cells of the shipped GLOBE v1.0 1 km land/sea grid, because they were
reference points in the middle of each island and not water points off it. SCRUM-1395 moved each
one to the nearest cell centre the grid calls water in that cell and in all 8 neighbour cells, so
the mark does not sit on the shoreline. No position was invented: every new point is a cell centre
of the same shipped grid (`apps/api/app/data/land_mask_1km.bin.z`).

| Mark | Files | Old position | New position | Moved |
| --- | --- | --- | --- | --- |
| Blakely Island | day 1 long, day 1 short | 48.5603, -122.8024 | 48.5542, -122.8375 | 2.7 km |
| Lopez Island | day 1 long, day 1 short | 48.4789, -122.8919 | 48.4458, -122.9375 | 5.0 km |
| Long Island | day 1 long | 48.4413, -122.9227 | 48.4375, -122.9375 | 1.2 km |
| San Juan Island | day 1 long | 48.5333, -123.0833 | 48.5792, -123.0292 | 6.5 km |
| Stuart Island | day 2 long, day 2 short | 48.6815, -123.2044 | 48.6958, -123.1792 | 2.4 km |
| Waldron Island | day 2 long, day 2 short | 48.7029, -123.0257 | 48.6875, -123.0542 | 2.7 km |
| Patos Island | day 2 long, day 2 short | 48.7844, -122.9566 | 48.8042, -122.9542 | 2.2 km |
| Matia Island | day 2 long | 48.7478, -122.8385 | 48.7458, -122.8542 | 1.2 km |
| Orcas Island | day 2 long | 48.6542, -122.8781 | 48.6042, -122.8458 | 6.0 km |

A test in `apps/api/tests/test_course_fixtures.py` checks every mark in the four files against the
shipped land grid, so a mark on land fails the suite.

Two consequences to keep in mind:

- **A mark is a place, not a buoy.** The start, the finish and the rounding marks move on the day.
  The file puts a crew at the right corner of the right island; the race committee puts the mark.
- **The line's foot sits about 3 m from its own meridian.** The reference position for Iceberg
  Point is 2.5 m west of 122° 53.656' W and the one for Patos Lighthouse is 2.4 m east of
  122° 58.280' W. At 6 kn that is under half a second of elapsed time, so the mark is left where
  the chart put it rather than moved to a precision the position does not have.

## Load one, and plan it

The page parses a GPX in the browser, so a course is imported by hand and not posted by the loader
([test-data.md](../../../../docs/test-data.md) says why).

```sh
./dev data list                                   # the four ids beside every other set
.dev data paths day-1-long                        # the file the course is made of
.dev data load day-1-long                         # prints the full path to choose
```

Then, on the run page, press **Upload GPX**, then **Marks for course**, choose the path the command printed, and answer
**Replace them with the file** when the chart already holds marks. A course read from the route says
how many marks it read and how many took their rounding side from their note: 12 and 9 for day 1
long, 14 and 11 for day 2 long.

For a plan, the water is the San Juan Islands, so the recorded weekend of 7–8 November 2026 answers
the conditions request with no network: `./dev up --recorded`, and the set
`san-juan-conditions-2026-11-07` names the files.

## Check the files

```sh
cd fixtures/data/courses/round-the-county-2026 && python3 - <<'PY'
import math
import re
import xml.etree.ElementTree as ET

NS = {"g": "http://www.topografix.com/GPX/1/1"}
SIDES = {"day-1-long.gpx": (12, 9), "day-1-short.gpx": (9, 7),
         "day-2-long.gpx": (14, 11), "day-2-short.gpx": (7, 5)}
LINES = {"day-1-short.gpx": ("day-1-long.gpx", 122 + 53.656 / 60),
         "day-2-short.gpx": ("day-2-long.gpx", 122 + 58.280 / 60)}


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


for name, (marks, starboard) in SIDES.items():
    points = load(name)
    sides = sum(1 for point in points if re.search(r"to starboard|starboard rounding", point[3], re.I))
    assert len(points) == marks, f"{name}: {len(points)} marks, expected {marks}"
    assert sides == starboard, f"{name}: {sides} starboard notes, expected {starboard}"
    length = sum(nm(points[i], points[i + 1]) for i in range(len(points) - 1))
    print(f"{name:16} {marks:2} marks, {starboard:2} to starboard, {length:5.1f} nm of chords")

for short, (long_name, meridian) in LINES.items():
    short_points, long_points = load(short), load(long_name)
    assert short_points[-1][0].startswith("Finish"), f"{short}: does not finish on its line"
    assert short_points[:-1] == long_points[:len(short_points) - 1], f"{short}: its marks differ from the long course's"
    lat, lon = short_points[-1][1], -short_points[-1][2]
    metres = abs(lon - meridian) * 111_320 * math.cos(math.radians(lat))
    assert metres < 5, f"{short}: its last mark is {metres:.1f} m from the SI meridian"
    print(f"{short:16} ends on {meridian:.6f} W, {metres:.1f} m from its mark")
PY
```

## Licence

The SI excerpt was supplied by the owner for this planning use. Neither the excerpt nor the courses
are published by the organising clubs here, and no licence beyond that use is claimed.
