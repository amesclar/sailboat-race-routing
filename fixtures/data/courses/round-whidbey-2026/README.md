# Round Whidbey 2026 — the 65 nm course

The GPX course for the 2026 Round Whidbey Race, built from the Sailing Instructions and the Notice of
Race the owner supplied on 2026-12-12 (SCRUM-1079) and the crew's own export of the course, which the
repository already held. It is planning data, not an organiser's published document and not a race-day
deployment.

## What the documents say

Quoted from the owner's NOR:

> **COURSE:** The race will start Saturday morning between a committee boat and an orange mark
> approximately 0.5 nm South of Deception Island. Competitors will sail counterclockwise, keeping
> Whidbey Island to port, finishing abeam the Oak Harbor Coast Guard Buoy R-2. Times will also be
> recorded near Scatchet Head to constitute a race in the event that no yacht in a class reaches the
> finish. This time will also be used to determine the winners of the "Whidbey Island Sprint".

Quoted from the owner's SI, which takes precedence over the NOR where they differ:

> **4. THE COURSE** The committee boat will be anchored off West Beach at Deception Pass, within 0.5 nm
> south of Deception Island. The course then proceeds down the west side of Whidbey Island to its
> southern tip at Possession Point, then north up the east side of Whidbey Island to the entrance of Oak
> Harbor. The green buoys at Partridge Point, Double Bluff, Scatchet Head and Possession Point must all
> be kept to port. The course is 65 nautical miles.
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
> 122 26.00' W longitude.
>
> **10. SCORING** Scoring will be by lowest corrected time in each class, using time on distance (65
> nautical miles for complete course). The shortened course scoring will be calculated using time on
> distance (36 nautical miles).

The SI also states an alternate course, "Along Whidbey", of about 54 nm. It is not in this change: the
documents do not pin its finish line or its rounding direction, so it waits on the owner.

## The file

| File | Marks | Kept to port | Straight chords | SI scored distance |
| --- | --- | --- | --- | --- |
| `round-whidbey-2026.gpx` | 18 | 4 | 63.7 nm | 65 nm |

**The two numbers are different things.** The straight chords are the length of the lines between
these reference marks, which is what the planner draws before it routes. The SI distance is the figure
time-on-distance scoring uses. Score with the SI's number and plan with the chart's: a route that
follows the water is not the chord it replaces.

The four port roundings are the green buoys the SI names. Those notes say "keep to port" because the
import reads a side into the mark's rounding constraint, and the SI gives that side. The halfway line
and the finish line carry no rounding side: each is a time to log, so its note says what to log and
nothing about a side. The SI leaves buoy R-2 on the starboard side at the finish, and the note says
that as prose about the buoy.

## Where the positions come from

Every position but two is a point of the crew's own export of this course,
`apps/web/src/fixtures/gpx/round-whidbey-2026-navionics-rte.gpx`, which the repository has held since
2026-12-07. The two that are derived:

- **The halfway line** sits on the crew's leg from Scatchet Head to Possession Point, where that leg
  crosses the SI's 122° 26.00' W.
- **The finish** is the crew's last point moved 0.15 nm north, onto the SI's latitude 48° 15.44' N,
  at the same longitude. The export stops just short of the line.

Two consequences to keep in mind:

- **A mark is a place, not a buoy.** The four green buoys move on their moorings, and the committee
  boat moves on the day. The file puts a crew at the right corner of the island; the race committee
  puts the mark.
- **The export reached no closer than about 1.8 m of depth on the east side.** Its six points between
  Glendale and Sandy Point hold the leg off a drying shoal, so the file keeps them. Let the route check
  do its work at a 2 m draft; the crew's own line is not a clearance for a deeper boat.
- **The 1 km land grid counts a shore cell as land.** Several marks sit within a kilometre of the
  shore, as the real course does, so a route check names land on the legs that hug it. No mark was
  moved for that: the depth chart records every chord as water, and each finding names the grid it
  used.

## Load it, and plan it

The page parses a GPX in the browser, so a course is imported by hand and not posted by the loader
([test-data.md](../../../../docs/test-data.md) says why).

```sh
./dev data list                                   # the set beside every other one
./dev data paths round-whidbey-2026               # the file the course is made of
./dev data load round-whidbey-2026                # prints the path to choose
```

Then, on the run page, press **Import a GPX course**, choose the path the command printed, and answer
**Replace them with the file** when the chart already holds marks. A course read from the route says
how many marks it read and how many took their rounding side from their note: 18 and 4.

The water is Admiralty Inlet and Puget Sound, which the shipped depth grid records, so a route check
runs. The recorded conditions are for the San Juan Islands in November 2026, so a plan on 30 May 2026
asks the forecast service for that weekend and needs the network; `./dev up --recorded` does not answer
for it.

## Check the file

```sh
cd fixtures/data/courses/round-whidbey-2026 && python3 - <<'PY'
import math
import re
import xml.etree.ElementTree as ET

NS = {"g": "http://www.topografix.com/GPX/1/1"}
MARKS, PORT = 18, 4
LINE = (122 + 26.00 / 60, "less than")
FINISH = 48 + 15.44 / 60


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


points = load("round-whidbey-2026.gpx")
sides = sum(1 for point in points if re.search(r"to port|port rounding", point[3], re.I))
assert len(points) == MARKS, f"{len(points)} marks, expected {MARKS}"
assert sides == PORT, f"{sides} port notes, expected {PORT}"
length = sum(nm(points[i], points[i + 1]) for i in range(len(points) - 1))
print(f"{len(points)} marks, {sides} to port, {length:.1f} nm of chords")

line = next(point for point in points if point[0] == "Scatchet Head line")
lat, lon = line[1], -line[2]
assert abs(lon - LINE[0]) < 1e-6, f"the line is on {lon:.6f} W, not 122 26.00 W"
assert "not a side" in line[3], "the line's note does not say it is a time to log"
print(f"line on {lon:.5f} W at {lat:.5f} N, {nm(points[5], line) * 1852:.0f} m past Scatchet Head")

finish = points[-1]
assert finish[0].startswith("Finish"), "the course does not end on the finish"
assert abs(finish[1] - FINISH) < 1e-5, f"the finish is at {finish[1]:.5f} N, not 48 15.44 N"
assert "not a side" in finish[3], "the finish note does not say it is a time to log"
print(f"finish on {finish[1]:.5f} N, {abs(finish[1] - FINISH) * 60 * 1852:.0f} m from the SI latitude")
PY
```

## Licence

The SI and the NOR were supplied by the owner for this planning use. Neither is published by the
organising club here, and no licence beyond that use is claimed. The positions come from the crew's own
export, kept in this repository beside the other GPX fixtures.
